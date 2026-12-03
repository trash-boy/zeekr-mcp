#!/usr/bin/env python3
"""Offline unit tests for GRIC v2.1 and ToC SHA-1 request signing & response parsing."""

import base64
import hashlib
import hmac
import unittest

from zeekr_client import (
    format_vehicle_summary,
    gric_build_string_to_sign,
    gric_encode_body,
    gric_sign,
    toc_sign,
)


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
            # Excluded headers should NOT affect signature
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

    def test_format_vehicle_summary(self) -> None:
        sample = {
            "code": "0",
            "data": {
                "updateTime": 1796267934000,
                "electricVehicleStatus": {
                    "chargeLevel": "84",
                    "distanceToEmptyOnBatteryOnly": "437",
                    "chargeSts": "0",
                    "statusOfChargerConnection": "0",
                },
                "climateStatus": {"interiorTemp": "19.5"},
                "pollutionStatus": {"interiorPM25": "1"},
                "drivingSafetyStatus": {"centralLockingStatus": "1"},
                "additionalMaintenanceStatus": {"odometer": "12345", "stateOfHealth": "100"},
            },
        }
        summary = format_vehicle_summary(sample)
        self.assertEqual(summary["soc_pct"], "84")
        self.assertEqual(summary["range_km"], "437")
        self.assertEqual(summary["interior_temp_c"], "19.5")

    def test_mcp_stdio_initialize_and_list_tools(self) -> None:
        import json
        import subprocess
        import sys
        from pathlib import Path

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
        self.assertEqual(len(tool_names), 52)
        self.assertIn("zeekr_get_soc", tool_names)
        self.assertIn("zeekr_search_charging_stations", tool_names)
        self.assertIn("zeekr_get_station_connectors", tool_names)
        self.assertIn("zeekr_search_service_shops", tool_names)
        self.assertIn("zeekr_remote_control", tool_names)
        self.assertIn("zeekr_publish_post", tool_names)
        self.assertIn("zeekr_raw_request", tool_names)


if __name__ == "__main__":
    unittest.main()
