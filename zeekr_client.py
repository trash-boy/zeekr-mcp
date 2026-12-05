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


def _dotenv_path() -> Path:
    override = os.environ.get("ZEEKR_ENV_FILE", "").strip()
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent / ".env"


def persist_tokens(access_token: str, refresh_token: str) -> bool:
    """Write refreshed tokens back into .env so the next process start reuses them."""
    path = _dotenv_path()
    if not access_token and not refresh_token:
        return False
    try:
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        updates = {}
        if access_token:
            updates["ZEEKR_GRIC_ACCESS_TOKEN"] = access_token
        if refresh_token:
            updates["ZEEKR_GRIC_REFRESH_TOKEN"] = refresh_token
        lines = text.splitlines()
        seen = set()
        for i, line in enumerate(lines):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                lines[i] = f"{key}={updates[key]}"
                seen.add(key)
        for key, value in updates.items():
            if key not in seen:
                lines.append(f"{key}={value}")
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        tmp.chmod(0o600)
        tmp.replace(path)
        return True
    except OSError:
        return False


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


# GRIC error codes that mean "the access token is gone/expired" rather than
# "this endpoint is not authorized for your account".
AUTH_EXPIRED_CODES = {"00A03", "00A04", "1000P002", "1000P003", "000004", "010001"}
ENDPOINT_DENIED_CODES = {"079001", "079002", "00A06"}


def _is_auth_expired(code: int, body: Any) -> bool:
    api_code = str(body.get("code", "")) if isinstance(body, dict) else ""
    if api_code in ENDPOINT_DENIED_CODES:
        return False
    return code == 401 or api_code in AUTH_EXPIRED_CODES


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
        auto_refresh: bool = True,
    ) -> tuple[int, dict[str, Any]]:
        code, body = self._send(
            method,
            path,
            host=host,
            query=query,
            payload=payload,
            with_identifier=with_identifier,
            with_auth=with_auth,
            sig_version=sig_version,
        )
        if auto_refresh and with_auth and _is_auth_expired(code, body) and self.refresh_token_val:
            if self._try_refresh():
                code, body = self._send(
                    method,
                    path,
                    host=host,
                    query=query,
                    payload=payload,
                    with_identifier=with_identifier,
                    with_auth=with_auth,
                    sig_version=sig_version,
                )
        return code, body

    def _try_refresh(self) -> bool:
        """Refresh the access token once and persist it. Returns True on success."""
        try:
            code, body = self.refresh_tokens()
        except (RuntimeError, OSError):
            return False
        if code != 200 or not isinstance(body, dict) or str(body.get("code")) != "0":
            return False
        data = body.get("data") or {}
        access = str(data.get("accessToken") or "").strip()
        refresh = str(data.get("refreshToken") or "").strip()
        if not access:
            return False
        self.access_token = access
        os.environ["ZEEKR_GRIC_ACCESS_TOKEN"] = access
        if refresh:
            self.refresh_token_val = refresh
            os.environ["ZEEKR_GRIC_REFRESH_TOKEN"] = refresh
        persist_tokens(access, refresh)
        return True

    def _send(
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
            auto_refresh=False,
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

    def app_heartbeat(self, hb_type: int = 2, device_type: int = 2, enable_wakeup: bool = True) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/ms-app-online-center/api/v2.0/app/hb",
            payload={"deviceType": device_type, "enableWakeUp": enable_wakeup, "hbType": hb_type, "ts": int(time.time() * 1000)},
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
    def control_state(self) -> tuple[int, dict[str, Any]]:
        """Query live vehicle control-mode switches (Sentry Mode vstdModeState, parking comfort, camping, visitor, etc.)."""
        return self.request("GET", "/ms-app-bff/api/v1.0/remoteControl/getVehicleState")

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

    # --- Deep status sub-resources (verified live 2026-12-03) ---
    def power_mode(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/powerMode")

    def qrvs_status(self) -> tuple[int, dict[str, Any]]:
        """Quick-refresh vehicle status: charger state, voltage/current/power."""
        return self.request("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/qrvs")

    def vtm_status(self) -> tuple[int, dict[str, Any]]:
        """VTM (vehicle thermal management / pre-climate) state."""
        return self.request("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/vtm")

    def fridge_status(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/carFridge")

    def widget_status(self) -> tuple[int, dict[str, Any]]:
        """Compact status payload used by the home-screen widget."""
        return self.request("GET", "/ms-vehicle-status/api/v2.0/vehicle/status/widget")

    def charging_plan(self) -> tuple[int, dict[str, Any]]:
        """Scheduled charging plan (start/end time, target SOC)."""
        return self.request("GET", "/ms-charge-manage/api/v1.0/charge/getChargingPlanNew")

    def latest_discharge_soc(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-charge-manage/api/v1.0/charge/getLatestDischargeSoc")

    def latest_travel_plan(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-charge-manage/api/v1.0/charge/getLatestTravelPlanNew")

    def booking_vtm(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-charge-manage/api/v1.0/charge/getBookingVtm")

    def travel_plan(self) -> tuple[int, dict[str, Any]]:
        """Departure/booking travel plan list (v2, POST with empty body)."""
        return self.request("POST", "/ms-charge-manage/api/v2.0/charge/getTravelPlan", payload={})

    def ai_climate_status(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-remote-control/api/v1.0/remoteControl/queryAiClimate")

    def smart_temp(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-app-bff/api/v1.0/remoteControl/getSmartTemp")

    def fridge_data(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-app-bff/api/v1.0/remoteControl/queryFridgeData")

    def trip_journal(self, page_no: int = 1, page_size: int = 10) -> tuple[int, dict[str, Any]]:
        """Trip journal (行车日志) paged list."""
        return self.request(
            "POST",
            "/ms-vehicle-trail/api/v1.0/journalLog/trip/listForPage",
            payload={"current": page_no, "pageSize": page_size},
        )

    def car_message_count(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/ms-app-message-center/api/v1.0/car/message/messageCount")

    def iot_products(self) -> tuple[int, dict[str, Any]]:
        """IoT accessory catalog (灵动贴/安全舱/机械臂/...)."""
        return self.request("GET", "/ms-iot-device/api/v1.0/iot/product/modelProductList")

    def fence_page(self, page_no: int = 1, page_size: int = 10) -> tuple[int, dict[str, Any]]:
        """Geofence (电子围栏) list."""
        return self.request(
            "POST",
            "/ms-vehicle-defence/api/v1.0/fence/page",
            payload={"pageNo": page_no, "pageSize": page_size},
        )

    def sentinel_photo_list(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/ms-vehicle-guard/api/v1.0/sentinel/queryPhotoList", payload={})

    def digital_key_slots(self) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/get-remaining-slot-quantity",
            payload={"deviceId": self.device_id},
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
        city_name: str = "上海市",
        longitude: float = 121.4737,
        latitude: float = 31.2304,
        page_no: int = 1,
        page_size: int = 20,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/discovery/pub/list/activitySessionListWithRecommendationsV2",
            payload={
                "carType": "",
                "themeIp": "",
                "pageNo": page_no,
                "pageSize": page_size,
                "startTime": "",
                "endTime": "",
                "activityStatusList": [],
                "activityOnlineType": "",
                "organizeType": "",
                "activityIpList": [],
                "cityNameFilter": city_name,
                "cityNamePosition": city_name,
                "latitude": float(latitude),
                "longitude": float(longitude),
                "recommend": 1,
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

    def public_dict(self, type_id: str = "zkapp_domain") -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekr-configboss/toc/configboss/dict/public/list", payload={"typeId": type_id}, require_auth=False)

    # --- Charging Map (ToC side) ---
    def search_charging_stations(
        self,
        latitude: float = 31.2304,
        longitude: float = 121.4737,
        delta: float = 0.02,
        sort_type: int = 2,
        scope_option: int = 1,
        search_conditions: list[dict[str, Any]] | None = None,
        current: int = 1,
        size: int = 20,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/discovery/pub/chargeMap/V4/station/list",
            payload={
                "condition": {
                    "sortType": sort_type,
                    "currentLat": latitude,
                    "currentLng": longitude,
                    "centerLat": latitude,
                    "centerLng": longitude,
                    "topRightLat": latitude + delta,
                    "topRightLng": longitude + delta,
                    "bottomLeftLat": latitude - delta,
                    "bottomLeftLng": longitude - delta,
                    "scopeOption": scope_option,
                    "searchConditionList": search_conditions or [],
                },
                "current": current,
                "size": size,
            },
        )

    def charging_bubbles(
        self,
        latitude: float = 31.2304,
        longitude: float = 121.4737,
        delta: float = 0.02,
        zoom: int = 500,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/discovery/pub/bubble/charge/getListV2",
            payload={
                "currentLat": latitude,
                "currentLng": longitude,
                "centerLat": latitude,
                "centerLng": longitude,
                "upperRightCornerLat": latitude + delta,
                "upperRightCornerLng": longitude + delta,
                "bizType": 3,
                "mapZoomRatio": zoom,
            },
        )

    def charging_map_config(self, province_code: str = "310000", city_code: str = "310100") -> tuple[int, dict[str, Any]]:
        c1, r1 = self.request("POST", "/zeekrlife-bbs-theme/v1/discovery/v2/pub/chargeMap/functionSetting", payload={})
        c2, r2 = self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/discovery/pub/chargeMap/V4/user/features",
            payload={"type": 1, "provinceCode": province_code, "cityCode": city_code},
        )
        return max(c1, c2), {"function_setting": r1, "user_features": r2}

    def active_charge_order(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-bbs-theme/v1/discovery/order/charge/orderDetail", payload={})

    # --- Service Shops (极氪家门店) ---
    def search_service_shops(
        self,
        city: str = "上海市",
        latitude: str = "31.2304",
        longitude: str = "121.4737",
        sort_type: int = 1,
        page_no: int = 1,
        page_size: int = 20,
    ) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-mp-integral/v1/shops/pub/queryShops",
            payload={
                "city": city,
                "latitude": str(latitude),
                "longitude": str(longitude),
                "sortType": sort_type,
                "pageNo": page_no,
                "pageSize": page_size,
            },
        )

    # --- Community Deep Read ---
    def post_detail(self, invitation_id: str) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-bbs-theme/v1/invitation/pub/detail", query={"id": invitation_id})

    def post_comments(self, module_id: str, module_type: int = 1, page_no: int = 1, page_size: int = 15) -> tuple[int, dict[str, Any]]:
        return self.request(
            "GET",
            "/zeekrlife-bbs-theme/v1/comment/pub/list",
            query={"moduleId": module_id, "moduleType": module_type, "pageNo": page_no, "pageSize": page_size},
        )

    def list_topics(self, page_no: int = 1, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-bbs-theme/v1/topic/pub/list", query={"pageNo": page_no, "pageSize": page_size})

    def topic_detail(self, topic_id: str) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-bbs-theme/v1/topic/pub/detail", query={"id": str(topic_id)})

    def user_posts(self, account_id: str | None = None, page_no: int = 1, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        aid = self.resolve_account_id(account_id)
        return self.request(
            "GET",
            "/zeekrlife-bbs-theme/v1/invitation/pub/list",
            query={"accountId": aid, "pageNo": page_no, "pageSize": page_size},
        )

    def resolve_account_id(self, explicit: str | None = None) -> str:
        """Resolve the 19-digit ToC accountId from explicit arg, env, or user_profile()."""
        if explicit and explicit.strip():
            return explicit.strip()
        env_id = os.environ.get("ZEEKR_TOC_ACCOUNT_ID", "").strip()
        if env_id:
            return env_id
        code, resp = self.user_profile()
        if code == 200:
            dto = (resp.get("data") or {}).get("userInfoDTO") or {}
            aid = dto.get("accountId") or dto.get("id")
            if aid:
                return str(aid)
        return os.environ.get("ZEEKR_ACCOUNT_ID", "").strip()

    def bbs_user(self, account_id: str | None = None) -> tuple[int, dict[str, Any]]:
        aid = self.resolve_account_id(account_id)
        return self.request("GET", "/zeekrlife-bbs-theme/v1/bbsUser/pub/user", query={"accountId": aid})

    # --- Mine Deep Read & Points / Sign-in / Z-Green ---
    def zgreen_center(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-val/toc/v1/zgreen/center", payload={}, mode="h5")

    def uncollected_energy_balls(
        self,
        account_id: str | None = None,
        page_no: int = 1,
        page_size: int = 20,
    ) -> tuple[int, dict[str, Any]]:
        payload: dict[str, Any] = {"pageNo": page_no, "pageSize": page_size}
        aid = self.resolve_account_id(account_id)
        if aid:
            payload["accountId"] = aid
        return self.request("POST", "/zeekrlife-mp-val/v1/carEnergy/getUncollectedBallsPageNew", payload=payload)

    def collect_energy_balls(
        self,
        ball_ids: list[str] | None = None,
        collect_all: bool = False,
        payload: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        if collect_all:
            return self.request("POST", "/zeekrlife-mp-val/v1/carEnergy/collectedAllEnergy", payload=payload or {})
        body = dict(payload or {})
        if ball_ids is not None and "ids" not in body and "idList" not in body:
            body["ids"] = [str(x) for x in ball_ids]
        return self.request("POST", "/zeekrlife-mp-val/v1/carEnergy/collectIntegralZeekrBalls", payload=body)

    def zlevel_welfare(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-integral/toc/v1/zlevelWelfare/listDefMsg", payload={}, mode="h5")

    def zeekr_value_tasks(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-integral/v1/zeekr/zeekrTaskList", payload={}, mode="h5")

    def integral_history(self, page_no: int = 1, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-mp-integral/v2/integral/detail",
            payload={"pageNo": page_no, "pageSize": page_size},
        )

    def earn_integral_rules(self) -> tuple[int, dict[str, Any]]:
        return self.request("GET", "/zeekrlife-mp-integral/v2/integral/open/earnIntegral")

    def daily_signin(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-app-user/v1/sign", payload={})

    def daily_signin_lucky(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-app-user/v1/sign/lucky", payload={})

    def signin_omission(self, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-app-user/v3/sign/omission", payload=payload or {})

    def scan_points_campaigns(
        self,
        page_no: int = 1,
        page_size: int = 15,
        user_post_limit: int = 50,
    ) -> tuple[int, dict[str, Any]]:
        """List trending community topics, inspect topic details for points/prize rules, and check user participation."""
        c1, t_resp = self.list_topics(page_no=page_no, page_size=min(max(page_size, 1), 30))
        c2, p_resp = self.user_posts(page_no=1, page_size=user_post_limit)
        posts = ((p_resp.get("data") or {}).get("list") or []) if isinstance(p_resp, dict) else []
        joined_topics: dict[str, list[str]] = {}
        for post in posts:
            pid = str(post.get("id") or "")
            for tp in post.get("topicInfos") or []:
                tid = str(tp.get("topicId") or tp.get("id") or "")
                if tid:
                    joined_topics.setdefault(tid, []).append(pid)

        topics = ((t_resp.get("data") or {}).get("list") or []) if isinstance(t_resp, dict) else []
        keywords = ("极分", "瓜分", "积分", "有礼", "好礼", "奖", "福利", "礼盒", "周边")
        campaigns: list[dict[str, Any]] = []
        for tp in topics:
            tid = str(tp.get("topicId") or tp.get("id") or "")
            title = str(tp.get("topicTitle") or tp.get("title") or "")
            content = str(tp.get("content") or "")
            if tid and not content:
                dc, d_resp = self.topic_detail(tid)
                if dc == 200 and isinstance(d_resp, dict):
                    detail_data = d_resp.get("data") or {}
                    if isinstance(detail_data, dict):
                        content = str(detail_data.get("content") or "")
            blob = f"{title} {content}"
            is_points_campaign = any(k in blob for k in keywords)
            campaigns.append(
                {
                    "topic_id": tid,
                    "title": title,
                    "is_points_campaign": is_points_campaign,
                    "participated": tid in joined_topics,
                    "user_post_ids": joined_topics.get(tid, []),
                    "content_num": tp.get("contentNum"),
                    "interact_num": tp.get("interactNum"),
                    "summary": content.replace("\n", " ")[:180],
                }
            )
        return max(c1, c2), {
            "total_topics_scanned": len(topics),
            "user_posts_scanned": len(posts),
            "points_campaigns": [c for c in campaigns if c["is_points_campaign"]],
            "all_topics": campaigns,
        }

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

    def message_page(self, box_id: int | str, page_no: int = 1, page_size: int = 10) -> tuple[int, dict[str, Any]]:
        aid = self.resolve_account_id()
        return self.request(
            "POST",
            "/zeekrlife-mp-mps/v1/user/msg/page",
            payload={"userId": aid, "accountId": aid, "boxId": box_id, "msgBoxId": box_id, "pageNo": page_no, "pageSize": page_size},
        )

    def signin_status(self) -> tuple[int, dict[str, Any]]:
        c1, r1 = self.request("GET", "/zeekrlife-app-user/v1/sign/status")
        c2, r2 = self.request("POST", "/zeekrlife-app-user/v4/sign/centre", payload={})
        return max(c1, c2), {"signed_today": r1, "sign_centre": r2}

    def medals(self, page_no: int = 1, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-mkt/v1/medalTemplate/page", payload={"pageNo": page_no, "pageSize": page_size})

    def collections(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-achieve/v1/collection/list", payload={})

    def track_rank(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-bbs-theme/v1/zeekr/track/rank", payload={})

    def fmall_functions(self) -> tuple[int, dict[str, Any]]:
        c1, r1 = self.request("POST", "/zeekrlife-mp-fmall/v1/func/taskFuncTree", payload={})
        c2, r2 = self.request("POST", "/zeekrlife-mp-fmall/v1/order/price/query", payload={})
        return max(c1, c2), {"func_tree": r1, "order_price": r2}

    def orders_summary(self, page_no: int = 1, page_size: int = 10) -> tuple[int, dict[str, Any]]:
        c1, r1 = self.request("POST", "/zeekrlife-mp-order/v1/retail/order/list", payload={"pageNo": page_no, "pageSize": page_size})
        c2, r2 = self.request("GET", "/zeekrlife-mp-order/v1/vehicle/sublistV2")
        c3, r3 = self.request("POST", "/zeekrlife-mp-cmall/v1/app/order/orderList", payload={"pageNo": page_no, "pageSize": page_size})
        return max(c1, c2, c3), {"retail_orders": r1, "vehicle_sublist": r2, "mall_orders": r3}

    def global_search(self, keyword: str = "", page_no: int = 1, page_size: int = 10) -> tuple[int, dict[str, Any]]:
        if not keyword.strip():
            return self.request("GET", "/zeekrlife-dod-search/v1/open/search/hotword", require_auth=False)
        return self.request(
            "GET",
            "/zeekrlife-search-api/search/open/api/new/commonSearch",
            query={"keyword": keyword, "pageNo": page_no, "pageSize": page_size},
        )

    def vehicle_menu(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-mp-bnr/open/toc/v2/menu/get/vehicle", payload={})

    def im_address_book(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/zeekrlife-bbs-theme/v1/im/addressBook/listNoGrouping", payload={})

    def im_butler_cards(self, butler_position: str = "5", query_team_id: str = "1") -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/zeekrlife-bbs-theme/v1/im/zeekrButler/pub/queryCardList",
            payload={"butlerPosition": butler_position, "queryTeamId": query_team_id},
        )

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
    """Client for Haohan Energy charging network (no request signing; Bearer JWT + SDK headers)."""

    HOST = "gateway-prod.haohanpower.tech"

    def __init__(self, bearer_token: str = "", app_user: str = "", device_code: str = "") -> None:
        self.bearer_token = bearer_token.strip()
        self.app_user = app_user.strip()
        self.device_code = device_code.strip() or uuid.uuid4().hex

    @classmethod
    def from_env(cls) -> "HaohanClient":
        return cls(
            bearer_token=os.environ.get("ZEEKR_HAOHAN_TOKEN", os.environ.get("ZEEKR_TOC_TOKEN", "")),
            app_user=os.environ.get("ZEEKR_HAOHAN_APPUSER", os.environ.get("ZEEKR_ACCOUNT_ID", "")),
            device_code=os.environ.get("ZEEKR_TOC_DEVICE_ID", ""),
        )

    def request(self, method: str, path: str, payload: Any = None) -> tuple[int, dict[str, Any]]:
        headers = {
            "accept": "application/json",
            "content-type": "application/json",
            "accept-encoding": "gzip",
            "appid": "11001",
            "channelid": "100000001",
            "sourcecode": "1",
            "sdkversion": "2.0.8.9",
            "devicetype": "IOS",
            "system": "iOS 27.2.1",
            "version": "5.1.1",
            "language": "zh_CN",
            "datatheme": "light",
            "xpatternsize": "63",
            "devicecode": self.device_code,
            "request-original": "zeekr-app",
            "requestid": uuid.uuid4().hex,
        }
        if self.app_user:
            headers["appuser"] = self.app_user
        if self.bearer_token:
            headers["authorization"] = f"Bearer {self.bearer_token}"
        body = json.dumps(payload if payload is not None else {}, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return _http_json(method, f"https://{self.HOST}{path}", headers, body=body)

    def app_config(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/haohan-base-front/app/config", {})

    def charge_params(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/haohan-charge/common/param/query", {})

    def global_config(self) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/haohan-base-front/user/global/config", {})

    def station_detail(self, station_id: str) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/haohan-charge/find/station/detail", {"stationId": str(station_id)})

    def station_dynamic(self, station_id: str) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/haohan-charge/find/station/dynamic", {"stationId": str(station_id)})

    def station_connectors(self, station_id: str, current: int = 1, size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request(
            "POST",
            "/haohan-charge/find/station/connector/page/V2",
            {"condition": {"stationId": str(station_id)}, "current": current, "size": size},
        )


# ---------------- Plane 5: Zeekr Mall (zkmall-apigw.halvie.com, Aliyun API Gateway) ----------------


def aliyun_apigw_sign(
    method: str,
    path_and_query: str,
    headers: dict[str, str],
    sign_header_names: list[str],
    app_secret: str,
    accept: str = "application/json",
    content_md5: str = "",
    content_type: str = "application/json",
    date: str = "",
) -> str:
    """Standard Aliyun API Gateway HMAC-SHA256 signature (`x-ca-signature`)."""
    lower = {k.lower(): v for k, v in headers.items()}
    signed_block = "".join(f"{name}:{lower.get(name, '')}\n" for name in sorted(sign_header_names))
    sts = f"{method.upper()}\n{accept}\n{content_md5}\n{content_type}\n{date}\n{signed_block}{path_and_query}"
    return base64.b64encode(hmac.new(app_secret.encode("utf-8"), sts.encode("utf-8"), hashlib.sha256).digest()).decode("ascii")


class ZeekrMallClient:
    """Client for zkmall-apigw.halvie.com (BYOK Aliyun API Gateway key/secret)."""

    HOST = "zkmall-apigw.halvie.com"

    def __init__(self, app_key: str = "", app_secret: str = "", bearer_token: str = "", device_id: str = "") -> None:
        self.app_key = app_key.strip()
        self.app_secret = app_secret.strip()
        self.bearer_token = bearer_token.strip()
        self.device_id = device_id.strip() or uuid.uuid4().hex

    @classmethod
    def from_env(cls) -> "ZeekrMallClient":
        return cls(
            app_key=os.environ.get("ZEEKR_MALL_APP_KEY", ""),
            app_secret=os.environ.get("ZEEKR_MALL_APP_SECRET", ""),
            bearer_token=os.environ.get("ZEEKR_TOC_TOKEN", ""),
            device_id=os.environ.get("ZEEKR_TOC_DEVICE_ID", ""),
        )

    def request(self, method: str, path: str, query: dict[str, Any] | None = None, payload: Any = None) -> tuple[int, dict[str, Any]]:
        if not self.app_key or not self.app_secret:
            raise RuntimeError("Missing ZEEKR_MALL_APP_KEY / ZEEKR_MALL_APP_SECRET in .env")
        ts = str(int(time.time() * 1000))
        nonce = str(uuid.uuid4())
        sign_names = ["x-ca-key", "x-ca-nonce", "x-ca-timestamp"]
        qs = urllib.parse.urlencode(sorted(query.items())) if query else ""
        pq = f"{path}?{qs}" if qs else path
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8") if payload is not None else None
        content_md5 = base64.b64encode(hashlib.md5(body).digest()).decode("ascii") if body else ""
        headers: dict[str, str] = {
            "accept": "application/json",
            "content-type": "application/json",
            "accept-encoding": "gzip",
            "app_type": "IOS",
            "app_version": "5.1.1",
            "device_id": self.device_id,
            "x-ca-key": self.app_key,
            "x-ca-nonce": nonce,
            "x-ca-timestamp": ts,
            "x-ca-signature-headers": ",".join(sign_names),
        }
        if content_md5:
            headers["content-md5"] = content_md5
        if self.bearer_token:
            headers["authorization"] = f"Bearer {self.bearer_token}"
        headers["x-ca-signature"] = aliyun_apigw_sign(
            method, pq, headers, sign_names, self.app_secret, content_md5=content_md5
        )
        return _http_json(method, f"https://{self.HOST}{pq}", headers, body=body)

    def waterfall_items(self, posi: str = "home_waterfallList_0", page_no: int = 1, page_size: int = 20) -> tuple[int, dict[str, Any]]:
        return self.request("POST", "/pub/v2/index/getWaterFallPagingInfo", payload={"pageNo": page_no, "pageSize": page_size, "query": {"posi": posi}})


# ---------------- Formatters ----------------


def _fmt_ts_cst(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s.isdigit():
        return None
    try:
        import datetime as _dt

        ts = int(s) / 1000 if int(s) > 10**12 else int(s)
        tz = _dt.timezone(_dt.timedelta(hours=8))
        return _dt.datetime.fromtimestamp(ts, tz=tz).strftime("%Y-%m-%d %H:%M:%S +08:00")
    except (ValueError, OSError, OverflowError):
        return None


def format_control_state(resp: dict[str, Any]) -> dict[str, Any]:
    d = resp.get("data") or {}
    vstd = str(d.get("vstdModeState")) if d.get("vstdModeState") is not None else None
    boxes = d.get("storageBoxStatus") if isinstance(d.get("storageBoxStatus"), list) else []
    glovebox = next((b for b in boxes if isinstance(b, dict) and str(b.get("boxId")) == "3"), None)
    return {
        "sentry_mode_on": (vstd == "1") if vstd is not None else None,
        "vstd_mode_state": vstd,
        "sentry_event_time_cst": _fmt_ts_cst(d.get("vstdModeStatusEventId")),
        "parking_comfort_on": str(d.get("parkingComfortState")) == "1" if d.get("parkingComfortState") is not None else None,
        "camping_mode_on": str(d.get("campingModeState")) == "1" if d.get("campingModeState") is not None else None,
        "wash_car_mode_on": str(d.get("washCarModeState")) == "1" if d.get("washCarModeState") is not None else None,
        "visitor_mode_on": str(d.get("visitorModeState")) == "1" if d.get("visitorModeState") is not None else None,
        "repair_mode_on": str(d.get("repairModeState")) == "1" if d.get("repairModeState") is not None else None,
        "overheat_protection_on": str(d.get("overheatState")) == "1" if d.get("overheatState") is not None else None,
        "gps_enabled": str(d.get("gpsstate")) == "1" if d.get("gpsstate") is not None else None,
        "fridge": d.get("fridgeState"),
        "glovebox_locked": str(glovebox.get("status")) == "1" if isinstance(glovebox, dict) and glovebox.get("status") is not None else None,
    }


def format_vehicle_summary(resp: dict[str, Any]) -> dict[str, Any]:
    d = resp.get("data") or {}
    ev = d.get("electricVehicleStatus") or {}
    cl = d.get("climateStatus") or {}
    sa = d.get("drivingSafetyStatus") or {}
    ma = d.get("additionalMaintenanceStatus") or {}
    po = d.get("pollutionStatus") or {}
    ba = d.get("basic") or {}
    vstd_status = str(ba.get("vstdModeStatus")) if ba.get("vstdModeStatus") is not None else None
    pos = ba.get("position") if isinstance(ba.get("position"), dict) else {}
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
        "sentry_mode_on": (vstd_status in ("1", "2")) if vstd_status is not None else None,
        "sentry_mode_status": vstd_status,
        "doors_open": {
            "fl": sa.get("doorOpenStatusDriver"),
            "fr": sa.get("doorOpenStatusPassenger"),
            "rl": sa.get("doorOpenStatusDriverRear"),
            "rr": sa.get("doorOpenStatusPassengerRear"),
            "trunk": sa.get("trunkOpenStatus"),
            "hood": sa.get("engineHoodOpenStatus"),
        },
        "tire_pressure": {
            "fl": ma.get("tyreStatusDriver"),
            "fr": ma.get("tyreStatusPassenger"),
            "rl": ma.get("tyreStatusDriverRear"),
            "rr": ma.get("tyreStatusPassengerRear"),
        },
        "odometer_km": ma.get("odometer"),
        "battery_soh": ma.get("stateOfHealth"),
        "position": {"latitude": pos.get("latitude"), "longitude": pos.get("longitude")} if pos else None,
        "update_time": d.get("updateTime"),
        "update_time_cst": _fmt_ts_cst(d.get("updateTime")),
    }


def format_charging_stations(resp: dict[str, Any]) -> list[dict[str, Any]]:
    records = (resp.get("data") or {}).get("records") or []
    out = []
    for s in records:
        out.append({
            "station_id": s.get("stationId"),
            "name": s.get("stationName"),
            "operator": s.get("operatorName") or s.get("brandName"),
            "distance_m": s.get("distance"),
            "price": s.get("totalPrice") or s.get("price"),
            "dc_free": s.get("ableDcCount"),
            "dc_total": s.get("dcCount"),
            "ac_free": s.get("ableAcCount"),
            "ac_total": s.get("acCount"),
        })
    return out


def main() -> int:
    load_dotenv(Path(__file__).resolve().parent / ".env")
    parser = argparse.ArgumentParser(description="Domestic Zeekr full CLI (GRIC v2.1 + ToC SHA-1 + Haohan + Mall)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in (
        "pub-models", "pub-clubs", "pub-version", "pub-kbs", "pub-activities", "pub-dict",
        "soc", "status", "status-raw", "vehicles", "vehicle-detail", "capabilities",
        "fragrance", "booking-charge", "sentry-pics", "share-list", "antitheft", "heartbeat",
        "trip", "charge-log",
        "home", "profile", "messages", "integral", "online-devices", "vehicle-menu",
        "im-contacts", "zgreen", "zeekr-value", "fota", "topics", "haohan-config",
        "charging-map-config", "active-charge-order",
        "power-mode", "qrvs", "vtm", "fridge", "widget", "charging-plan", "discharge-soc",
        "travel-plan-latest", "booking-vtm", "travel-plan", "ai-climate", "smart-temp",
        "fridge-data", "car-msg-count", "iot-products", "sentinel-photos", "key-slots",
    ):
        sub.add_parser(name)

    p_tj = sub.add_parser("trip-journal", help="Paged trip journal (行车日志)")
    p_tj.add_argument("--page", type=int, default=1)
    p_tj.add_argument("--size", type=int, default=10)

    p_fn = sub.add_parser("fences", help="List geofences (电子围栏)")
    p_fn.add_argument("--page", type=int, default=1)
    p_fn.add_argument("--size", type=int, default=10)

    p_cs = sub.add_parser("charging-stations", help="Search nearby charging stations")
    p_cs.add_argument("--lat", type=float, default=31.2304)
    p_cs.add_argument("--lng", type=float, default=121.4737)
    p_cs.add_argument("--size", type=int, default=10)
    p_cs.add_argument("--raw", action="store_true")

    p_cb = sub.add_parser("charging-bubbles", help="Fetch map charging station bubbles")
    p_cb.add_argument("--lat", type=float, default=31.2304)
    p_cb.add_argument("--lng", type=float, default=121.4737)

    for sname in ("station-detail", "station-dynamic", "station-connectors"):
        ps = sub.add_parser(sname)
        ps.add_argument("station_id")

    p_shops = sub.add_parser("service-shops", help="Search Zeekr service centers")
    p_shops.add_argument("--city", default="上海市")
    p_shops.add_argument("--lat", default="31.2304")
    p_shops.add_argument("--lng", default="121.4737")

    p_pd = sub.add_parser("post-detail")
    p_pd.add_argument("invitation_id")
    p_pc = sub.add_parser("post-comments")
    p_pc.add_argument("invitation_id")
    p_bu = sub.add_parser("bbs-user")
    p_bu.add_argument("--account-id", default=None)

    p_post = sub.add_parser("post")
    p_post.add_argument("content")
    p_del = sub.add_parser("delete-post")
    p_del.add_argument("invitation_id")

    p_raw = sub.add_parser("raw", help="Send signed raw request to any plane")
    p_raw.add_argument("plane", choices=["gric", "gric-core", "toc-app", "toc-h5", "haohan"])
    p_raw.add_argument("method", choices=["GET", "POST", "PUT", "DELETE"])
    p_raw.add_argument("path")
    p_raw.add_argument("--query", default=None, help="JSON object")
    p_raw.add_argument("--body", default=None, help="JSON object")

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
            "heartbeat": lambda: GricClient.from_env().app_heartbeat(),
            "trip": lambda: GricClient.from_env().trip_mileage_base(os.environ.get("ZEEKR_VIN", ""), os.environ.get("ZEEKR_ACCOUNT_ID", "")),
            "charge-log": lambda: GricClient.from_env().charge_log_monthly(),
            "home": lambda: TocClient.from_env().user_home(),
            "profile": lambda: TocClient.from_env().user_profile(),
            "messages": lambda: TocClient.from_env().message_box_list(),
            "integral": lambda: TocClient.from_env().integral_user_page(),
            "online-devices": lambda: TocClient.from_env().online_devices(),
            "vehicle-menu": lambda: TocClient.from_env().vehicle_menu(),
            "im-contacts": lambda: TocClient.from_env().im_address_book(),
            "zgreen": lambda: TocClient.from_env().zgreen_center(),
            "zeekr-value": lambda: TocClient.from_env().zeekr_value_tasks(),
            "fota": lambda: TocClient.from_env().fota_query(
                os.environ.get("ZEEKR_FOTA_ENCRYPTED_VIN") or os.environ.get("ZEEKR_VEHICLE_IDENTIFIER", ""),
                os.environ.get("ZEEKR_MODEL_CODE", ""),
            ),
            "topics": lambda: TocClient.from_env().list_topics(),
            "haohan-config": lambda: HaohanClient.from_env().app_config(),
            "charging-map-config": lambda: TocClient.from_env().charging_map_config(),
            "active-charge-order": lambda: TocClient.from_env().active_charge_order(),
            "power-mode": lambda: GricClient.from_env().power_mode(),
            "qrvs": lambda: GricClient.from_env().qrvs_status(),
            "vtm": lambda: GricClient.from_env().vtm_status(),
            "fridge": lambda: GricClient.from_env().fridge_status(),
            "widget": lambda: GricClient.from_env().widget_status(),
            "charging-plan": lambda: GricClient.from_env().charging_plan(),
            "discharge-soc": lambda: GricClient.from_env().latest_discharge_soc(),
            "travel-plan-latest": lambda: GricClient.from_env().latest_travel_plan(),
            "booking-vtm": lambda: GricClient.from_env().booking_vtm(),
            "travel-plan": lambda: GricClient.from_env().travel_plan(),
            "ai-climate": lambda: GricClient.from_env().ai_climate_status(),
            "smart-temp": lambda: GricClient.from_env().smart_temp(),
            "fridge-data": lambda: GricClient.from_env().fridge_data(),
            "trip-journal": lambda: GricClient.from_env().trip_journal(args.page, args.size),
            "car-msg-count": lambda: GricClient.from_env().car_message_count(),
            "iot-products": lambda: GricClient.from_env().iot_products(),
            "fences": lambda: GricClient.from_env().fence_page(args.page, args.size),
            "sentinel-photos": lambda: GricClient.from_env().sentinel_photo_list(),
            "key-slots": lambda: GricClient.from_env().digital_key_slots(),
            "charging-bubbles": lambda: TocClient.from_env().charging_bubbles(latitude=args.lat, longitude=args.lng),
            "station-detail": lambda: HaohanClient.from_env().station_detail(args.station_id),
            "station-dynamic": lambda: HaohanClient.from_env().station_dynamic(args.station_id),
            "station-connectors": lambda: HaohanClient.from_env().station_connectors(args.station_id),
            "service-shops": lambda: TocClient.from_env().search_service_shops(city=args.city, latitude=args.lat, longitude=args.lng),
            "post-detail": lambda: TocClient.from_env().post_detail(args.invitation_id),
            "post-comments": lambda: TocClient.from_env().post_comments(args.invitation_id),
            "bbs-user": lambda: TocClient.from_env().bbs_user(args.account_id),
            "post": lambda: TocClient.from_env().publish_post(args.content),
            "delete-post": lambda: TocClient.from_env().delete_post(args.invitation_id),
        }
        if args.cmd == "status":
            code, raw = GricClient.from_env().vehicle_status()
            data = format_vehicle_summary(raw) if str(raw.get("code")) == "0" else raw
        elif args.cmd == "charging-stations":
            code, raw = TocClient.from_env().search_charging_stations(latitude=args.lat, longitude=args.lng, size=args.size)
            data = raw if args.raw else format_charging_stations(raw)
        elif args.cmd == "raw":
            q = json.loads(args.query) if args.query else None
            b = json.loads(args.body) if args.body else None
            if args.plane == "gric":
                code, data = GricClient.from_env().request(args.method, args.path, query=q, payload=b)
            elif args.plane == "gric-core":
                gc = GricClient.from_env()
                code, data = gc.request(args.method, args.path, host=gc.core_host, query=q, payload=b, with_identifier=False)
            elif args.plane in ("toc-app", "toc-h5"):
                code, data = TocClient.from_env().request(args.method, args.path, query=q, payload=b, mode="h5" if args.plane == "toc-h5" else "app")
            else:
                code, data = HaohanClient.from_env().request(args.method, args.path, payload=b)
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
