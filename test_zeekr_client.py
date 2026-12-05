#!/usr/bin/env python3
"""Offline unit tests for GRIC v2.1, ToC SHA-1, Aliyun Mall signing, formatters, and MCP server."""

import base64
import hashlib
import hmac
import json
import subprocess
import sys
import unittest
from pathlib import Path

from zeekr_client import (
    _is_auth_expired,
    aliyun_apigw_sign,
    format_charging_stations,
    format_control_state,
    format_vehicle_summary,
    gric_build_string_to_sign,
    gric_encode_body,
    gric_sign,
    persist_tokens,
    toc_sign,
)
from zeekr_mcp import TOOLS


class AuthRefreshTests(unittest.TestCase):
    def test_auth_expired_detection(self) -> None:
        self.assertTrue(_is_auth_expired(401, {"code": "00A03"}))
        self.assertTrue(_is_auth_expired(200, {"code": "1000P002"}))
        self.assertTrue(_is_auth_expired(401, {}))
        # Endpoint-level authorization failures must not trigger a token refresh.
        self.assertFalse(_is_auth_expired(401, {"code": "079001"}))
        self.assertFalse(_is_auth_expired(200, {"code": "0"}))

    def test_persist_tokens_roundtrip(self) -> None:
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text("ZEEKR_GRIC_SIGN_KEY=abc\nZEEKR_GRIC_ACCESS_TOKEN=old\n", encoding="utf-8")
            os.environ["ZEEKR_ENV_FILE"] = str(env)
            try:
                self.assertTrue(persist_tokens("new-access", "new-refresh"))
            finally:
                os.environ.pop("ZEEKR_ENV_FILE", None)
            text = env.read_text(encoding="utf-8")
            self.assertIn("ZEEKR_GRIC_ACCESS_TOKEN=new-access", text)
            self.assertIn("ZEEKR_GRIC_REFRESH_TOKEN=new-refresh", text)
            self.assertIn("ZEEKR_GRIC_SIGN_KEY=abc", text)
            self.assertNotIn("ZEEKR_GRIC_ACCESS_TOKEN=old", text)


class ZeekrSigningTests(unittest.TestCase):
    def test_gric_v21_get_without_query_or_body(self) -> None:
        headers = {
            "x-timestamp": "1796267934753",
            "x-app-id": "GEELYCNCH001M0001",
            "accept-language": "zh_CN",
            "authorization": "jwt.payload.sig",
            "x-api-signature-version": "2.1",
            "x-api-signature-nonce": "NONCE-1",
            "x-tsp-platform": "5",
            "x-vehicle-identifier": "ENC_VIN==",
            "accept": "application/json",
            "content-type": "application/json",
            "user-agent": "ZeekrLife/5.1.1",
        }
        key = b"test-secret-key"
        sts, sig = gric_sign("GET", "/ms-vehicle-status/api/v2.0/vehicle/status/latest", headers, key)
        expected_sts = (
            "accept-language:zh_CN\n"
            "authorization:jwt.payload.sig\n"
            "x-api-signature-nonce:NONCE-1\n"
            "x-api-signature-version:2.1\n"
            "x-app-id:GEELYCNCH001M0001\n"
            "x-timestamp:1796267934753\n"
            "x-tsp-platform:5\n"
            "x-vehicle-identifier:ENC_VIN==\n"
            "GET\n"
            "/ms-vehicle-status/api/v2.0/vehicle/status/latest"
        )
        self.assertEqual(sts, expected_sts)
        expected_sig = base64.b64encode(hmac.new(key, expected_sts.encode(), hashlib.sha256).digest()).decode()
        self.assertEqual(sig, expected_sig)

    def test_gric_v21_post_with_query_and_body(self) -> None:
        headers = {
            "x-app-id": "GEELYCNCH001M0001",
            "x-api-signature-version": "2.1",
            "x-timestamp": "1700000000000",
        }
        body = gric_encode_body({"command": "start", "serviceId": "ZAF"})
        sts = gric_build_string_to_sign(
            "POST",
            "/ms-remote-control/api/v1.0/remoteControl/control",
            headers,
            query={"b": "2", "a": "1"},
            body=body,
        )
        md5_b64 = base64.b64encode(hashlib.md5(body).digest()).decode()
        self.assertIn("a=1&b=2\n", sts)
        self.assertIn(md5_b64 + "\n", sts)
        self.assertTrue(sts.endswith("POST\n/ms-remote-control/api/v1.0/remoteControl/control"))

    def test_toc_sha1_sorting(self) -> None:
        sig = toc_sign("SECRET_VAL", "60869479", "1796269715493")
        expected = hashlib.sha1(b"179626971549360869479SECRET_VAL").hexdigest()
        self.assertEqual(sig, expected)
        self.assertEqual(len(sig), 40)

    def test_aliyun_apigw_sign(self) -> None:
        hdrs = {"x-ca-key": "KEY1", "x-ca-nonce": "N1", "x-ca-timestamp": "1700000000000"}
        sig = aliyun_apigw_sign("POST", "/pub/v2/index/getWaterFallPagingInfo", hdrs, ["x-ca-key", "x-ca-nonce", "x-ca-timestamp"], "SEC1", content_md5="MD5VAL")
        self.assertEqual(len(base64.b64decode(sig)), 32)

    def test_format_vehicle_summary(self) -> None:
        sample = {
            "code": "0",
            "data": {
                "updateTime": 1796267934000,
                "basic": {"vstdModeStatus": "2", "position": {"latitude": "31.3", "longitude": "121.5"}},
                "electricVehicleStatus": {"chargeLevel": "84", "distanceToEmptyOnBatteryOnly": "437", "chargeSts": "0", "statusOfChargerConnection": "0"},
                "climateStatus": {"interiorTemp": "19.5"},
                "pollutionStatus": {"interiorPM25": "1"},
                "drivingSafetyStatus": {"centralLockingStatus": "1", "trunkOpenStatus": "0"},
                "additionalMaintenanceStatus": {"odometer": "8111", "stateOfHealth": "100", "tyreStatusDriver": "250"},
            },
        }
        summary = format_vehicle_summary(sample)
        self.assertEqual(summary["soc_pct"], "84")
        self.assertEqual(summary["range_km"], "437")
        self.assertTrue(summary["sentry_mode_on"])
        self.assertEqual(summary["sentry_mode_status"], "2")
        self.assertIn("+08:00", summary["update_time_cst"])
        self.assertEqual(summary["doors_open"]["trunk"], "0")
        self.assertEqual(summary["tire_pressure"]["fl"], "250")

    def test_format_control_state(self) -> None:
        sample = {
            "code": "0",
            "data": {
                "vstdModeState": "1",
                "vstdModeStatusEventId": "1796364099241",
                "parkingComfortState": "1",
                "campingModeState": "0",
                "washCarModeState": "0",
                "visitorModeState": "0",
                "repairModeState": "0",
                "overheatState": "0",
                "gpsstate": "1",
                "storageBoxStatus": [{"boxId": "3", "status": "1"}],
            },
        }
        state = format_control_state(sample)
        self.assertTrue(state["sentry_mode_on"])
        self.assertEqual(state["vstd_mode_state"], "1")
        self.assertIn("+08:00", state["sentry_event_time_cst"])
        self.assertTrue(state["parking_comfort_on"])
        self.assertFalse(state["camping_mode_on"])
        self.assertTrue(state["glovebox_locked"])

    def test_format_charging_stations(self) -> None:
        sample = {
            "code": "000000",
            "data": {
                "records": [
                    {"stationId": "123", "stationName": "极充站", "operatorName": "浩瀚能源", "distance": 494, "totalPrice": 1.05, "ableDcCount": 3, "dcCount": 4}
                ]
            },
        }
        rows = format_charging_stations(sample)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["station_id"], "123")
        self.assertEqual(rows[0]["dc_free"], 3)

    def test_all_mcp_tool_schemas_valid(self) -> None:
        names = [t["name"] for t in TOOLS]
        self.assertEqual(len(names), len(set(names)), "Duplicate MCP tool names detected")
        self.assertEqual(len(names), 91)
        for t in TOOLS:
            self.assertTrue(t["name"].startswith("zeekr_"))
            self.assertTrue(t["description"])
            self.assertEqual(t["inputSchema"]["type"], "object")
        pub = next(t for t in TOOLS if t["name"] == "zeekr_publish_post")
        self.assertIn("img_items", pub["inputSchema"]["properties"])

    def test_search_api_catalog_tool(self) -> None:
        from zeekr_mcp import dispatch_tool

        is_err, payload = dispatch_tool("zeekr_search_api_catalog", {"query": "hotword", "only_verified": True, "limit": 5})
        self.assertFalse(is_err)
        matches = payload["result"]["matches"]
        self.assertTrue(any("hotword" in m["path"] for m in matches))

    def test_deep_status_tools_present(self) -> None:
        names = {t["name"] for t in TOOLS}
        for tool in (
            "zeekr_get_control_state",
            "zeekr_get_qrvs",
            "zeekr_get_charging_plan",
            "zeekr_get_travel_plan_list",
            "zeekr_list_fences",
            "zeekr_get_sentinel_photos",
            "zeekr_get_digital_key_slots",
            "zeekr_get_signin_status",
            "zeekr_get_messages",
            "zeekr_get_orders",
            "zeekr_global_search",
            "zeekr_search_api_catalog",
            "zeekr_get_integral_history",
            "zeekr_get_earn_integral_rules",
            "zeekr_get_uncollected_balls",
            "zeekr_daily_signin",
            "zeekr_daily_signin_lucky",
            "zeekr_signin_omission",
            "zeekr_collect_energy_balls",
            "zeekr_get_user_posts",
            "zeekr_get_topic_detail",
            "zeekr_scan_points_campaigns",
        ):
            self.assertIn(tool, names)

    def test_mcp_stdio_initialize_and_list_tools(self) -> None:
        server = Path(__file__).resolve().parent / "zeekr_mcp.py"
        p = subprocess.Popen(
            [sys.executable, str(server)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert p.stdin and p.stdout
        p.stdin.write(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
        }) + "\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n")
        p.stdin.flush()
        r1 = json.loads(p.stdout.readline())
        r2 = json.loads(p.stdout.readline())
        p.stdin.close()
        p.stdout.close()
        if p.stderr:
            p.stderr.close()
        p.terminate()
        p.wait(timeout=3)

        self.assertEqual(r1["result"]["serverInfo"]["name"], "zeekr-mcp")
        tool_names = [t["name"] for t in r2["result"]["tools"]]
        self.assertEqual(len(tool_names), 91)
        for must_have in ("zeekr_get_soc", "zeekr_get_control_state", "zeekr_search_charging_stations", "zeekr_get_station_connectors", "zeekr_search_service_shops", "zeekr_remote_control", "zeekr_publish_post", "zeekr_scan_points_campaigns", "zeekr_daily_signin", "zeekr_collect_energy_balls", "zeekr_raw_request"):
            self.assertIn(must_have, tool_names)


if __name__ == "__main__":
    unittest.main()
