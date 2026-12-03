#!/usr/bin/env python3
"""Domestic Zeekr (China) full-coverage 4-plane API client & CLI (BYOK - zero hardcoded secrets).

Covers all 4 verified HTTP planes from zeekr_ios_api_spec.md:
  1. GRIC v2.1 (gric-z-api.geely.com / gric-api.geely.com) — vehicle status, SOC, charging, capabilities,
     fragrance, sentry pics, shares, digital keys (BLE/CCC), heartbeat, remote control, token refresh.
  2. ToC / mPaaS (api-gw-toc.zeekrlife.com) — community posts/delete/recommend/activities/clubs/models,
     user profile/home/points/welfare/coupons/tasks/online-devices, FOTA + night install, message box,
     IM address book/butler, knowledge base, search shading, vehicle menu, public dict.
  3. SNC H5 Microservices (snc-static.zeekrlife.com/svc/*, GRIC v2.0) — trip mileage/energy stats & charge logs.
  4. Haohan Energy (gateway-prod.haohanpower.tech) — charging network config & charging parameters.

All secrets/tokens are supplied via environment variables or a local `.env` file (see `.env.example`).
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import hmac
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _decode_response(resp: Any) -> dict[str, Any]:
    raw = resp.read()
    enc = (resp.headers.get("Content-Encoding") or "").lower()
    if enc == "gzip":
        raw = gzip.decompress(raw)
    text = raw.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"_status": resp.status, "_raw": text[:500]}


def _http_json(
    method: str,
    url: str,
    headers: dict[str, str],
    body: bytes | None = None,
    timeout: int = 15,
) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(url, data=body, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, _decode_response(resp)
    except urllib.error.HTTPError as e:
        return e.code, _decode_response(e)


# ---------------- Plane 1 & 3: GRIC v2.1 / SNC v2.0 ----------------

GRIC_SIGNED_HEADERS: tuple[str, ...] = (
    "accept-language",
    "authorization",
    "x-api-signature-nonce",
    "x-api-signature-version",
    "x-app-id",
    "x-app-version",
    "x-device-brand",
    "x-device-id",
    "x-device-model",
    "x-device-os-version",
    "x-platform",
    "x-sales-platform",
    "x-tenant-id",
    "x-timestamp",
    "x-tsp-platform",
    "x-vehicle-brand",
    "x-vehicle-identifier",
    "x-vehicle-series",
)


def gric_canonical_query(query: dict[str, Any] | None) -> str:
    if not query:
        return ""
    return "&".join(f"{k}={'' if query[k] is None else query[k]}" for k in sorted(query))


def gric_encode_body(payload: Any) -> bytes:
    if payload is None:
        return b""
    if isinstance(payload, bytes):
        return payload
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def gric_build_string_to_sign(
    method: str,
    path: str,
    headers: dict[str, str],
    query: dict[str, Any] | None = None,
    body: bytes = b"",
) -> str:
    lower_hdrs = {k.lower(): v for k, v in headers.items()}
    sts = "".join(
        f"{name}:{lower_hdrs[name]}\n"
        for name in sorted(GRIC_SIGNED_HEADERS)
        if lower_hdrs.get(name)
    )
    cq = gric_canonical_query(query)
    if cq:
        sts += cq + "\n"
    if body:
        sts += base64.b64encode(hashlib.md5(body).digest()).decode("ascii") + "\n"
    sts += f"{method.upper()}\n{path}"
    return sts


def gric_sign(
    method: str,
    path: str,
    headers: dict[str, str],
    sign_key: bytes,
    query: dict[str, Any] | None = None,
    body: bytes = b"",
) -> tuple[str, str]:
    sts = gric_build_string_to_sign(method, path, headers, query, body)
    sig = base64.b64encode(hmac.new(sign_key, sts.encode("utf-8"), hashlib.sha256).digest()).decode("ascii")
    return sts, sig


class GricClient:
    """Client for gric-z-api.geely.com / gric-api.geely.com (v2.1) & snc-static.zeekrlife.com/svc (v2.0)."""

    SNC_HOST = "snc-static.zeekrlife.com"

    def __init__(
        self,
        sign_key: str,
        access_token: str = "",
        refresh_token: str = "",
        vehicle_identifier: str = "",
        tsp_host: str = "gric-z-api.geely.com",
        core_host: str = "gric-api.geely.com",
        tsp_platform: str = "5",
        vehicle_series_b64: str = "REMxRS1BMw==",
        device_id: str | None = None,
    ) -> None:
        self.sign_key = sign_key.encode("utf-8")
        self.access_token = access_token.strip()
        self.refresh_token_val = refresh_token.strip()
        self.vehicle_identifier = vehicle_identifier.strip()
        self.tsp_host = tsp_host
        self.core_host = core_host
        self.tsp_platform = str(tsp_platform)
        self.vehicle_series_b64 = vehicle_series_b64
        self.device_id = (device_id or str(uuid.uuid4())).upper()

    @classmethod
    def from_env(cls) -> "GricClient":
        key = os.environ.get("ZEEKR_GRIC_SIGN_KEY", "").strip()
        if not key:
            raise RuntimeError("Missing ZEEKR_GRIC_SIGN_KEY in environment / .env")
        return cls(
            sign_key=key,
            access_token=os.environ.get("ZEEKR_GRIC_ACCESS_TOKEN", ""),
            refresh_token=os.environ.get("ZEEKR_GRIC_REFRESH_TOKEN", ""),
            vehicle_identifier=os.environ.get("ZEEKR_VEHICLE_IDENTIFIER", ""),
            tsp_host=os.environ.get("ZEEKR_GRIC_TSP_HOST", "gric-z-api.geely.com"),
            core_host=os.environ.get("ZEEKR_GRIC_CORE_HOST", "gric-api.geely.com"),
            tsp_platform=os.environ.get("ZEEKR_TSP_PLATFORM", "5"),
            vehicle_series_b64=os.environ.get("ZEEKR_VEHICLE_SERIES", "REMxRS1BMw=="),
            device_id=os.environ.get("ZEEKR_DEVICE_ID") or None,
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        host: str | None = None,
        query: dict[str, Any] | None = None,
        payload: Any = None,
        with_identifier: bool = True,
        with_auth: bool = True,
        sig_version: str = "2.1",
    ) -> tuple[int, dict[str, Any]]:
        headers: dict[str, str] = {
            "accept-language": "zh_CN",
            "x-api-signature-nonce": str(uuid.uuid4()).upper(),
            "x-api-signature-version": sig_version,
            "x-app-id": "GEELYCNCH001M0001",
            "x-app-version": "5.1.1",
            "x-device-brand": "iPhone",
            "x-device-id": self.device_id,
            "x-device-model": "iPhone18,3",
            "x-device-os-version": "27.2.1",
            "x-platform": "iOS",
            "x-sales-platform": "ZEEKR",
            "x-tenant-id": "ZEEKR",
            "x-timestamp": str(int(time.time() * 1000)),
            "x-vehicle-brand": "ZEEKR",
            "x-vehicle-series": self.vehicle_series_b64,
        }
        if sig_version == "2.1":
            headers["x-tsp-platform"] = self.tsp_platform
        if with_auth:
            if not self.access_token:
                raise RuntimeError("Missing ZEEKR_GRIC_ACCESS_TOKEN for authenticated GRIC call")
            headers["authorization"] = self.access_token
        if with_identifier:
            if not self.vehicle_identifier:
                raise RuntimeError("Missing ZEEKR_VEHICLE_IDENTIFIER for per-vehicle GRIC call")
            headers["x-vehicle-identifier"] = self.vehicle_identifier

        body = gric_encode_body(payload)
        _, sig = gric_sign(method, path, headers, self.sign_key, query=query, body=body)
        sent = {
            **headers,
            "x-signature": sig,
            "accept": "application/json",
            "content-type": "application/json",
            "accept-encoding": "gzip",
            "user-agent": "ZeekrLife/5.1.1 (com.zeekrlife.mobile; build:50101001; iOS 27.2.1) Alamofire/5.12.2",
        }
        target_host = host or self.tsp_host
        cq = gric_canonical_query(query)
        url = f"https://{target_host}{path}" + (f"?{cq}" if cq else "")
        return _http_json(method, url, sent, body=body if body else None)

    # --- Core & Account ---
    def refresh_tokens(self, refresh_token: str | None = None) -> tuple[int, dict[str, Any]]:
        rt = (refresh_token or self.refresh_token_val).strip()
        if not rt:
            raise RuntimeError("Missing refresh_token (or ZEEKR_GRIC_REFRESH_TOKEN)")
        return self.request(
            "POST",
            "/ms-midground-user/api/v1.0/user/auth/refresh/token",
            host=self.core_host,
            payload={"refreshToken": rt},
            with_identifier=False,
            with_auth=False,
        )

    def favorite_vehicles(self) -> tuple[int, dict[str, Any]]:
        return self.request(
            "GET",
            "/ms-vehicle-core/api/v1.0/vehicle/favorite-vehicles",
            host=self.core_host,
            query={"tspPlatform": self.tsp_platform},
            with_identifier=False,
        )

    def vehicle_detail(self, os_type: str = "2") -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-vehicle-account/api/v1.0/vehicle-detail", query={"os": os_type})

    def capabilities(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-vehicle-capability-set/api/app/v1/vehicle/capability/available")

    def user_vehicle_settings(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/ms-tsp-user-setting/api/v1.0/userVeh/setting/query", payload={})

    def app_heartbeat(self, hb_type: int = 1, device_type: str = "2") -> tuple[int, dict[str, Any]]:
        ts = int(time.time() * 1000)
        return self.request(
            "POST",
            "/ms-app-online-center/api/v2.0/app/hb",
            payload={"hbType": hb_type, "deviceType": device_type, "hbTimestamp": ts, "timestamp": ts},
        )

    # --- Status & Charging ---
    def latest_soc(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-charge-manage/api/v1.0/charge/getLatestSoc")

    def vehicle_status(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-vehicle-status/api/v2.0/vehicle/status/latest")

    def booking_charge(self, group_number: int = 1) -> tuple[int, dict[str, Any]]:
        return self.request(
            "GET",
            "/ms-charge-manage/api/v2.0/charge/getBookingCharge",
            query={"groupNumber": group_number},
        )

    # --- Remote Control & Fragrance ---
    def fragrance(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-app-bff/api/v1.0/remoteControl/queryVehicleFragrance")

    def remote_control(
        self,
        service_id: str,
        command: str,
        service_parameters: list[dict[str, str]] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/ms-remote-control/api/v1.0/remoteControl/control",
            payload={
                "command": command,
                "serviceId": service_id,
                "setting": {"serviceParameters": service_parameters or []},
            },
        )

    # --- Digital Keys, Sentry, Shares, Anti-theft ---
    def ccc_key_list(self, signature: str = "", dk_status_list: list[str] | None = None) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/get-ccc-key-list",
            payload={"deviceId": self.device_id, "dkStatusList": dk_status_list or ["1", "2", "3"], "signature": signature},
        )

    def digital_key_list(
        self,
        dk_type: int = 1,
        key_type: int = 1,
        signature: str = "",
        tem_id: str = "",
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/key-list",
            payload={"deviceId": self.device_id, "dkType": dk_type, "signature": signature, "temId": tem_id, "type": key_type},
        )

    def sentry_pics(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/sentinel-monitoring-service/api/v2.0/pic/list")

    def share_list(self, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request(
            "GET",
            "/ms-tsp-user-vehicle/api/v1.0/vehicle-shares/owner/share-list",
            query={"pageSize": page_size},
        )

    def overseas_antitheft_status(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/snc-remote-config/api/v1.0/remote/config/getUnlockStatus")

    # --- Plane 3: Trip Mileage & Charge Logs (routed directly via GRIC v2.1) ---
    def trip_mileage_base(self, vin: str, account_id: str) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/journey-statistics-service/api/v2.0/h5/mileageBaseInfo",
            payload={"vin": vin, "accountId": account_id},
        )

    def charge_log_monthly(self, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/ms-charge-manage/api/v2.0/charge/log/queryGroupMouth",
            payload=payload or {},
        )


# ---------------- Plane 2: ToC / mPaaS (api-gw-toc.zeekrlife.com) ----------------


def toc_sign(secret: str, nonce: str, timestamp: str) -> str:
    """Verified SHA-1 signature for api-gw-toc.zeekrlife.com."""
    return hashlib.sha1("".join(sorted([secret, nonce, timestamp])).encode("utf-8")).hexdigest()


class TocClient:
    """Client for api-gw-toc.zeekrlife.com (ToC / Community / User / FOTA / Messages / KBS)."""

    HOST = "api-gw-toc.zeekrlife.com"

    def __init__(
        self,
        app_secret: str = "",
        h5_secret: str = "",
        bearer_token: str = "",
        device_id: str = "",
    ) -> None:
        self.app_secret = app_secret.strip()
        self.h5_secret = h5_secret.strip()
        self.bearer_token = bearer_token.strip()
        self.device_id = device_id.strip() or uuid.uuid4().hex

    @classmethod
    def from_env(cls) -> "TocClient":
        return cls(
            app_secret=os.environ.get("ZEEKR_TOC_APP_SECRET", ""),
            h5_secret=os.environ.get("ZEEKR_TOC_H5_SECRET", ""),
            bearer_token=os.environ.get("ZEEKR_TOC_TOKEN", ""),
            device_id=os.environ.get("ZEEKR_TOC_DEVICE_ID", ""),
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        payload: Any = None,
        mode: str = "app",
        require_auth: bool = True,
    ) -> tuple[int, dict[str, Any]]:
        secret = self.h5_secret if mode == "h5" else self.app_secret
        key_name = "H5-SIGN-SECRET-KEY" if mode == "h5" else "APP-SIGN-SECRET-KEY"
        app_code = "toc_h5_web_zeekrapp" if mode == "h5" else "toc_ios_zeekrapp"

        ts = str(int(time.time() * 1000))
        nonce = str(random.randint(10000000, 99999999))
        headers: dict[str, str] = {
            "accept": "*/*",
            "accept-language": "zh-Hans-CN;q=1",
            "accept-encoding": "gzip",
            "content-type": "application/json",
            "app_code": app_code,
            "app_type": "h5" if mode == "h5" else "IOS",
            "app_version": "5.1.1",
            "phone_model": "iPhone18,3",
            "phone_version": "27.2.1",
            "device_id": self.device_id,
            "request-original": "zeekr-app",
            "workspaceid": "prod",
            "version": "2",
            "riskversion": "1",
            "user-agent": f"ZeekrLife/5.1.1 (iPhone; iOS 27.2.1; Scale/3.00){self.device_id}",
        }
        if secret:
            headers.update({
                "x_ca_key": key_name,
                "x_ca_secret": secret,
                "x_ca_nonce": nonce,
                "x_ca_timestamp": ts,
                "x_ca_sign": toc_sign(secret, nonce, ts),
            })
        if require_auth:
            if not self.bearer_token:
                raise RuntimeError("Missing ZEEKR_TOC_TOKEN for authenticated ToC call")
            headers["authorization"] = f"Bearer {self.bearer_token}"
        elif self.bearer_token:
            headers["authorization"] = f"Bearer {self.bearer_token}"

        body = (
            json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            if payload is not None
            else (b"{}" if method.upper() == "POST" else None)
        )
        qs = urllib.parse.urlencode(query) if query else ""
        url = f"https://{self.HOST}{path}" + (f"?{qs}" if qs else "")
        return _http_json(method, url, headers, body=body)

    # --- Public (No User JWT required) ---
    def car_models(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-bbs-theme/pub/dict/carModels", payload={}, mode="h5", require_auth=False)

    def car_clubs(
        self,
        city_code: str = "310100",
        city_name: str = "上海市",
        page_no: int = 1,
        page_size: int = 10,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/toc/v1/carClub/pub/listWithCache",
            payload={"cityCode": city_code, "cityName": city_name, "pageNo": page_no, "pageSize": page_size},
            mode="h5",
            require_auth=False,
        )

    def activity_sessions(
        self,
        city_code: str = "310100",
        city_name: str = "上海市",
        longitude: str = "121.4737",
        latitude: str = "31.2304",
        page_no: int = 1,
        page_size: int = 20,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/discovery/pub/list/activitySessionListWithRecommendationsV2",
            payload={
                "cityCode": city_code,
                "cityName": city_name,
                "city": city_name,
                "longitude": longitude,
                "latitude": latitude,
                "pageNo": page_no,
                "pageSize": page_size,
            },
            mode="h5",
            require_auth=False,
        )

    def app_latest_version(self, current_version: str = "5.1.1") -> tuple[int, dict[str, Any]]:
        return self.request(
            "GET",
            "/zeekrlife-app-user/v2/pub/appLatestVersion",
            query={"appSource": 1, "appType": 2, "appVersion": current_version},
            mode="app",
            require_auth=False,
        )

    def kbs_guess_ask(self, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-dod-kbs/open/kbs/guess/ask", query={"pageSize": page_size}, require_auth=False)

    def kbs_list(self, page_no: int = 1, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-dod-kbs/open/kbs/list", payload={"pageNo": page_no, "pageSize": page_size}, require_auth=False)

    def search_shading(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-dod-search/v2/open/search/shading", require_auth=False)

    def public_dict(self, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekr-configboss/toc/configboss/dict/public/list", payload=payload or {}, require_auth=False)

    # --- User, Points, Welfare, Messages, IM ---
    def user_home(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-sconfig/toc/v1/userInfo/home", payload={})

    def user_profile(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-app-user/v1/user/info/query")

    def home_page_user_info(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-app-user/v2/user/info/homePageUserInfo")

    def online_devices(self, device_type: str = "IOS") -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-account/v1/account/toc/queryOnLineDevice", payload={"deviceType": device_type})

    def integral_user_page(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-mp-integral/v3/integral/userPage", mode="h5")

    def car_welfare_records(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-integral/toc/v1/carWelfare/getRecordMsg", payload={}, mode="h5")

    def coupon_unread(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-integral/v1/couponRecord/isUnRead", payload={})

    def owner_auth_status(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-car/toc/v1/auth1st/getStatus", payload={}, mode="h5")

    def task_show_list(self, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-mkt/toc/v1/taskTemplate/taskShowList", payload=payload or {}, mode="h5")

    def message_box_list(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-mps/v4/user/msg/upgrade/boxList", payload={})

    def vehicle_menu(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-bnr/open/toc/v2/menu/get/vehicle", payload={})

    def im_address_book(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-bbs-theme/v1/im/addressBook/listNoGrouping", payload={})

    def im_butler_cards(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-bbs-theme/v1/im/zeekrButler/pub/queryCardList", payload={})

    # --- FOTA ---
    def fota_query(self, encrypted_vin: str, model_code: str, language: int = 0) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekr-ud-ota/toc/v1/fota/query",
            payload={"language": language, "encryptedVin": encrypted_vin, "modelCode": model_code},
        )

    def fota_night_install(self, encrypted_vin: str) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekr-ud-ota/v1/fota/config/nightInstall/get",
            payload={"encryptedVin": encrypted_vin},
        )

    # --- Community Write ---
    def publish_post(
        self,
        content: str,
        topic_ids: list[str] | None = None,
        img_items: list[dict[str, Any]] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/invitation/submitInvitationReturnData",
            payload={
                "content": content,
                "invitationType": 1,
                "backgroundUrl": "",
                "localLongitude": "",
                "localLatitude": "",
                "imgItemList": img_items or [],
                "topicIds": topic_ids or [],
            },
        )

    def delete_post(self, invitation_id: str) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/invitation/deleteInvitation",
            payload={"invitationId": invitation_id},
        )


# ---------------- Plane 4: Haohan Energy (gateway-prod.haohanpower.tech) ----------------


class HaohanClient:
    """Client for Haohan Energy charging network (no request signing; Bearer JWT)."""

    HOST = "gateway-prod.haohanpower.tech"

    def __init__(self, bearer_token: str = "", device_code: str = "") -> None:
        self.bearer_token = bearer_token.strip()
        self.device_code = device_code.strip() or uuid.uuid4().hex

    @classmethod
    def from_env(cls) -> "HaohanClient":
        return cls(
            bearer_token=os.environ.get("ZEEKR_HAOHAN_TOKEN", os.environ.get("ZEEKR_TOC_TOKEN", "")),
            device_code=os.environ.get("ZEEKR_TOC_DEVICE_ID", ""),
        )

    def request(self, method: str, path: str, payload: Any = None) -> tuple[int, dict[str, Any]]:
        headers = {
            "accept": "application/json",
            "content-type": "application/json",
            "accept-encoding": "gzip",
            "devicecode": self.device_code,
            "devicetype": "iOS",
            "request-original": "zeekr-app",
            "requestid": uuid.uuid4().hex,
        }
        if self.bearer_token:
            headers["authorization"] = f"Bearer {self.bearer_token}"
        body = json.dumps(payload if payload is not None else {}, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return _http_json(method, f"https://{self.HOST}{path}", headers, body=body)

    def app_config(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/haohan-base-front/app/config", {})

    def charge_params(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/haohan-charge/common/param/query", {})


def format_vehicle_summary(resp: dict[str, Any]) -> dict[str, Any]:
    d = resp.get("data") or {}
    ev = d.get("electricVehicleStatus") or {}
    cl = d.get("climateStatus") or {}
    sa = d.get("drivingSafetyStatus") or {}
    ma = d.get("additionalMaintenanceStatus") or {}
    po = d.get("pollutionStatus") or {}
    return {
        "soc_pct": ev.get("chargeLevel"),
        "range_km": ev.get("distanceToEmptyOnBatteryOnly"),
        "charge_status": ev.get("chargeSts"),
        "charger_connected": ev.get("statusOfChargerConnection"),
        "charge_v": ev.get("chargeUAct"),
        "charge_a": ev.get("chargeIAct"),
        "interior_temp_c": cl.get("interiorTemp"),
        "pm25": po.get("interiorPM25"),
        "central_locked": sa.get("centralLockingStatus"),
        "odometer_km": ma.get("odometer"),
        "battery_soh": ma.get("stateOfHealth"),
        "update_time": d.get("updateTime"),
    }


def main() -> int:
    load_dotenv(Path(__file__).resolve().parent / ".env")
    parser = argparse.ArgumentParser(description="Domestic Zeekr 4-plane CLI (GRIC v2.1 + ToC SHA-1 + SNC v2.0 + Haohan)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in (
        "pub-models", "pub-clubs", "pub-version", "pub-kbs", "pub-activities", "pub-dict",
        "soc", "status", "status-raw", "vehicles", "vehicle-detail", "capabilities",
        "fragrance", "booking-charge", "sentry-pics", "share-list", "antitheft",
        "home", "profile", "messages", "integral", "online-devices", "vehicle-menu",
    ):
        sub.add_parser(name)
    p_post = sub.add_parser("post")
    p_post.add_argument("content")
    p_del = sub.add_parser("delete-post")
    p_del.add_argument("invitation_id")

    args = parser.parse_args()
    try:
        dispatch = {
            "pub-models": lambda: TocClient.from_env().car_models(),
            "pub-clubs": lambda: TocClient.from_env().car_clubs(),
            "pub-version": lambda: TocClient.from_env().app_latest_version(),
            "pub-kbs": lambda: TocClient.from_env().kbs_guess_ask(),
            "pub-activities": lambda: TocClient.from_env().activity_sessions(),
            "pub-dict": lambda: TocClient.from_env().public_dict(),
            "soc": lambda: GricClient.from_env().latest_soc(),
            "status-raw": lambda: GricClient.from_env().vehicle_status(),
            "vehicles": lambda: GricClient.from_env().favorite_vehicles(),
            "vehicle-detail": lambda: GricClient.from_env().vehicle_detail(),
            "capabilities": lambda: GricClient.from_env().capabilities(),
            "fragrance": lambda: GricClient.from_env().fragrance(),
            "booking-charge": lambda: GricClient.from_env().booking_charge(),
            "sentry-pics": lambda: GricClient.from_env().sentry_pics(),
            "share-list": lambda: GricClient.from_env().share_list(),
            "antitheft": lambda: GricClient.from_env().overseas_antitheft_status(),
            "home": lambda: TocClient.from_env().user_home(),
            "profile": lambda: TocClient.from_env().user_profile(),
            "messages": lambda: TocClient.from_env().message_box_list(),
            "integral": lambda: TocClient.from_env().integral_user_page(),
            "online-devices": lambda: TocClient.from_env().online_devices(),
            "vehicle-menu": lambda: TocClient.from_env().vehicle_menu(),
            "post": lambda: TocClient.from_env().publish_post(args.content),
            "delete-post": lambda: TocClient.from_env().delete_post(args.invitation_id),
        }
        if args.cmd == "status":
            code, raw = GricClient.from_env().vehicle_status()
            data = format_vehicle_summary(raw) if str(raw.get("code")) == "0" else raw
        else:
            code, data = dispatch[args.cmd]()
    except RuntimeError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        return 1

    print(f"HTTP {code}")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0 if code == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
