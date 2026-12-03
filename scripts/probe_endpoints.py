#!/usr/bin/env python3
"""Probe read-only GRIC endpoints discovered from public sources.

Only read-only routes are listed here on purpose: no set/create/delete/
control/save/enable routes, so running this cannot change vehicle state.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from zeekr_client import GricClient, load_dotenv  # noqa: E402

# (method, path) - every entry is a read-only query.
CANDIDATES: list[tuple[str, str]] = [
    ("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/powerMode"),
    ("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/qrvs"),
    ("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/vtm"),
    ("GET", "/ms-vehicle-status/api/v1.0/vehicle/status/carFridge"),
    ("GET", "/ms-vehicle-status/api/v2.0/vehicle/status/widget"),
    ("GET", "/ms-charge-manage/api/v1.0/charge/getChargingPlanNew"),
    ("GET", "/ms-charge-manage/api/v1.0/charge/getLatestDischargeSoc"),
    ("GET", "/ms-charge-manage/api/v1.0/charge/getLatestTravelPlanNew"),
    ("GET", "/ms-charge-manage/api/v1.0/charge/getBookingVtm"),
    ("GET", "/ms-charge-manage/api/v2.0/charge/getTravelPlan"),
    ("GET", "/ms-remote-control/api/v1.0/remoteControl/queryAiClimate"),
    ("GET", "/ms-remote-control/api/v1.0/remoteControl/getOxygenSupply"),
    ("GET", "/ms-remote-control/api/v1.0/remoteControl/temperature/get/pattern"),
    ("GET", "/ms-app-bff/api/v1.0/climate/getScheduleList"),
    ("GET", "/ms-app-bff/api/1.0/permissions"),
    ("GET", "/ms-app-bff/api/v1.0/remoteControl/getSmartTemp"),
    ("GET", "/ms-app-bff/api/v1.0/remoteControl/queryFridgeData"),
    ("GET", "/ms-app-bff/api/v1.0/remoteControl/queryFreezerData"),
    ("GET", "/ms-app-bff/api/v1.0/certificate-center/getVehicleCertificate"),
    ("GET", "/ms-vehicle-defence/api/v1.0/fence/page"),
    ("GET", "/ms-vehicle-guard/api/v1.0/sentinel/queryPhotoList"),
    ("POST", "/sentinel-monitoring-service/api/v2.0/alarm/event/query"),
    ("POST", "/ms-vehicle-trail/api/v1.0/journalLog/trip/listForPage"),
    ("GET", "/ms-user-manager/api/v1.0/user/get/user/info"),
    ("GET", "/ms-vehicle-core/api/v1.0/vehicle/enterprise-vehicles"),
    ("GET", "/ms-app-message-center/api/v1.0/car/message/messageCount"),
    ("GET", "/ms-ai-cloud/api/v1.0/material/query"),
    ("GET", "/ms-vehicle-account/api/v2.0/model/series/getAllModelYearStyle"),
    ("GET", "/ms-iot-device/api/v1.0/iot/product/modelProductList"),
    ("GET", "/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/get-remaining-slot-quantity"),
    ("GET", "/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/key-status"),
    ("GET", "/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/loop-key-status"),
    ("GET", "/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/get-calibration-gears"),
]


def preview(value: object, limit: int = 160) -> str:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text if len(text) <= limit else text[:limit] + "..."


def main() -> int:
    load_dotenv(ROOT / ".env")
    client = GricClient.from_env()
    results = []
    for method, path in CANDIDATES:
        payload = {} if method == "POST" else None
        try:
            code, body = client.request(method, path, payload=payload)
        except Exception as exc:  # network/config errors should not stop the sweep
            results.append({"method": method, "path": path, "http": None, "error": str(exc)[:200]})
            print(f"{method:4} {path:70} ERR  {str(exc)[:80]}")
            continue
        api_code = str(body.get("code")) if isinstance(body, dict) else ""
        ok = code == 200 and api_code in ("0", "200", "")
        results.append({
            "method": method,
            "path": path,
            "http": code,
            "code": api_code,
            "msg": body.get("msg") if isinstance(body, dict) else "",
            "data_preview": preview(body.get("data") if isinstance(body, dict) else body),
        })
        flag = "OK  " if ok else "FAIL"
        print(f"{method:4} {path:70} {flag} http={code} code={api_code} {preview(body.get('msg') if isinstance(body, dict) else '', 40)}")

    out = ROOT / "work" / "probe_results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    ok_count = sum(1 for r in results if r.get("http") == 200 and str(r.get("code")) in ("0", "200", ""))
    print(f"\n{ok_count}/{len(results)} readable -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
