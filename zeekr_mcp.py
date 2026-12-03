#!/usr/bin/env python3
"""Zeekr China Full-Coverage MCP Server (stdio JSON-RPC 2.0, zero third-party dependencies).

Exposes 35 typed tools + 1 universal signed passthrough tool (`zeekr_raw_request`) covering ALL 4 verified
HTTP planes in zeekr_ios_api_spec.md (and any of the 302 static GRIRemoteIOVService endpoints):
  - Plane 1 (GRIC v2.1): SOC, status, vehicles, detail, capabilities, settings, heartbeat, booking charge,
    fragrance, digital keys (BLE/CCC), sentry pics, shares, anti-theft, remote control, token refresh.
  - Plane 2 (ToC SHA-1): car models, car clubs, activities, app version, KBS Q&A, search shading, public dict,
    user home/points, profile, online devices, integral/tasks, welfare, coupons, owner auth, message box,
    vehicle menu, IM address book/butler, FOTA + night install, community publish/delete post.
  - Plane 3 (SNC H5 v2.0): trip mileage/energy stats & monthly charge logs.
  - Plane 4 (Haohan Energy): charging app config & charging params.
  - Universal (`zeekr_raw_request`): invoke any arbitrary path on gric/toc/snc/haohan with automatic signing.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from zeekr_client import (
    GricClient,
    HaohanClient,
    TocClient,
    format_vehicle_summary,
    load_dotenv,
)

SERVER_INFO = {"name": "zeekr-mcp", "version": "2.0.0"}
PROTOCOL_VERSION = "2024-11-05"

_EMPTY_SCHEMA = {"type": "object", "properties": {}, "additionalProperties": False}

TOOLS: list[dict[str, Any]] = [
    # --- Plane 1: GRIC v2.1 (14 tools) ---
    {"name": "zeekr_get_soc", "description": "[GRIC v2.1] Query target charging SOC limit (in tenths, e.g. 1000 = 100.0%). For actual live battery SOC %, use zeekr_get_vehicle_status.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_vehicle_status",
        "description": "[GRIC v2.1] Query full vehicle status (125+ fields across 10 sections). Set raw=true for full payload.",
        "inputSchema": {"type": "object", "properties": {"raw": {"type": "boolean", "default": False}}, "additionalProperties": False},
    },
    {"name": "zeekr_get_vehicles", "description": "[GRIC v2.1] List bound vehicles (vin, plateNo, seriesCode, tspHost, tspPlatform, ownerFlag).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_vehicle_detail", "description": "[GRIC v2.1] Query vehicle T-Box, ICCID, MSISDN, displayVersion.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_capabilities", "description": "[GRIC v2.1] Query 72 vehicle capability flags (C_ZAF_*, V_RPA_*, T_DKB_*, S_RSM_*).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_vehicle_settings", "description": "[GRIC v2.1] Query user vehicle shortcut settings.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_app_heartbeat", "description": "[GRIC v2.1] Poll app online heartbeat (IoT status + async remote control messages).", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_booking_charge",
        "description": "[GRIC v2.1] Query scheduled/booking charging settings.",
        "inputSchema": {"type": "object", "properties": {"group_number": {"type": "integer", "default": 1}}, "additionalProperties": False},
    },
    {"name": "zeekr_get_fragrance", "description": "[GRIC v2.1] Query in-cabin fragrance status and cartridges.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_sentry_pics", "description": "[GRIC v2.1] Query CN-exclusive sentry/parking surround pictures.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_share_list",
        "description": "[GRIC v2.1] Query owner vehicle share records.",
        "inputSchema": {"type": "object", "properties": {"page_size": {"type": "integer", "default": 20}}, "additionalProperties": False},
    },
    {"name": "zeekr_get_antitheft_status", "description": "[GRIC v2.1] Query overseas anti-theft unlock status.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_digital_keys",
        "description": "[GRIC v2.1] Query digital keys (mode='ccc' for Apple CarKey/CCC list, mode='ble' for BLE/NFC/Fob list).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["ccc", "ble"], "default": "ccc"},
                "signature": {"type": "string", "default": ""},
                "dk_type": {"type": "integer", "default": 1},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_remote_control",
        "description": "[GRIC v2.1 - WRITE] Execute a vehicle remote control command (e.g. service_id='ZAF'/'RDL'/'RDU'/'RHL'/'RCS'/'RSM', command='start'|'stop'). ONLY call with explicit user confirmation!",
        "inputSchema": {
            "type": "object",
            "properties": {
                "service_id": {"type": "string", "description": "Service ID e.g. ZAF, RDL, RDU, RHL, RCS, RWS, RSM"},
                "command": {"type": "string", "enum": ["start", "stop"]},
                "service_parameters": {
                    "type": "array",
                    "items": {"type": "object", "properties": {"key": {"type": "string"}, "value": {"type": "string"}}, "required": ["key", "value"]},
                    "default": [],
                },
            },
            "required": ["service_id", "command"],
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_refresh_gric_token",
        "description": "[GRIC v2.1 - WRITE] Rotate GRIC access/refresh token pair. Warning: invalidates current phone session for the same account!",
        "inputSchema": {"type": "object", "properties": {"refresh_token": {"type": "string"}}, "additionalProperties": False},
    },

    # --- Plane 3: SNC H5 Microservices (2 tools) ---
    {
        "name": "zeekr_get_trip_mileage",
        "description": "[SNC v2.0] Query monthly trip mileage and energy consumption stats.",
        "inputSchema": {
            "type": "object",
            "properties": {"vin": {"type": "string"}, "account_id": {"type": "string"}},
            "required": ["vin", "account_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_charge_log_monthly",
        "description": "[SNC v2.0] Query monthly grouped charging history records.",
        "inputSchema": {"type": "object", "properties": {"payload": {"type": "object", "default": {}}}, "additionalProperties": False},
    },

    # --- Plane 2: ToC / mPaaS Public (7 tools) ---
    {"name": "zeekr_list_car_models", "description": "[ToC Public] List Zeekr community car models.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_list_car_clubs",
        "description": "[ToC Public] List Zeekr owner car clubs by city.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city_code": {"type": "string", "default": "310100"},
                "city_name": {"type": "string", "default": "上海市"},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 10},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_list_activities",
        "description": "[ToC Public] List community square activity sessions.",
        "inputSchema": {"type": "object", "properties": {"page_no": {"type": "integer", "default": 1}, "page_size": {"type": "integer", "default": 20}}, "additionalProperties": False},
    },
    {
        "name": "zeekr_get_app_version",
        "description": "[ToC Public] Check latest Zeekr iOS app release metadata.",
        "inputSchema": {"type": "object", "properties": {"current_version": {"type": "string", "default": "5.1.1"}}, "additionalProperties": False},
    },
    {
        "name": "zeekr_kbs_qa",
        "description": "[ToC Public] Query Zeekr knowledge base (mode='guess' for guess-you-ask, mode='list' for paginated Q&A).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["guess", "list"], "default": "guess"},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {"name": "zeekr_get_search_shading", "description": "[ToC Public] Query top search box hot keywords.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_public_dict", "description": "[ToC Public] Query global public dictionary (77 entries).", "inputSchema": _EMPTY_SCHEMA},

    # --- Plane 2: ToC / mPaaS Authenticated (10 tools) ---
    {"name": "zeekr_get_user_home", "description": "[ToC Auth] Query points (极分), Zeekr value (极值), medals, check-in streak.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_user_profile", "description": "[ToC Auth] Query user profile and verified owner roles.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_online_devices", "description": "[ToC Auth] Query currently logged-in devices.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_integral_page", "description": "[ToC Auth] Query points details and daily integral tasks.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_welfare_and_coupons", "description": "[ToC Auth] Query owner welfare records and coupon unread badge.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_owner_auth_status", "description": "[ToC Auth] Query first-owner verification status.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_message_box", "description": "[ToC Auth] Query message center boxes (6 categories).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_vehicle_menu", "description": "[ToC Auth] Query dynamic Vehicle tab menu configuration.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_im_contacts", "description": "[ToC Auth] Query IM address book (owner groups/friends) and butler cards.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_fota_status",
        "description": "[ToC Auth] Query vehicle FOTA software version, update status, and night auto-install config.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "encrypted_vin": {"type": "string"},
                "model_code": {"type": "string"},
                "include_night_config": {"type": "boolean", "default": True},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_publish_post",
        "description": "[ToC Auth - WRITE] Publish a short community post (动态, max 800 chars). Only call when explicitly requested.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "topic_ids": {"type": "array", "items": {"type": "string"}, "default": []},
            },
            "required": ["content"],
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_delete_post",
        "description": "[ToC Auth - WRITE] Delete a community post by invitation_id.",
        "inputSchema": {"type": "object", "properties": {"invitation_id": {"type": "string"}}, "required": ["invitation_id"], "additionalProperties": False},
    },

    # --- Plane 4: Haohan Energy (1 tool) ---
    {
        "name": "zeekr_haohan_config",
        "description": "[Haohan Energy] Query charging map app config and charging parameters.",
        "inputSchema": _EMPTY_SCHEMA,
    },

    # --- Universal Signed Passthrough (1 tool covering ALL remaining 96+ & 302 static endpoints) ---
    {
        "name": "zeekr_raw_request",
        "description": "[Universal] Send an automatically signed request to ANY endpoint across gric (v2.1), gric-core, snc (v2.0), toc-app (SHA-1), toc-h5 (SHA-1), or haohan.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "plane": {"type": "string", "enum": ["gric", "gric-core", "snc", "toc-app", "toc-h5", "haohan"]},
                "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE"], "default": "GET"},
                "path": {"type": "string", "description": "Path starting with /, e.g. /ms-vehicle-status/api/v2.0/vehicle/status/latest"},
                "query": {"type": "object", "default": {}},
                "body": {"type": "object"},
                "with_identifier": {"type": "boolean", "default": True},
                "require_auth": {"type": "boolean", "default": True},
            },
            "required": ["plane", "path"],
            "additionalProperties": False,
        },
    },
]


def dispatch_tool(name: str, args: dict[str, Any]) -> tuple[bool, Any]:
    try:
        # Plane 1: GRIC
        if name == "zeekr_get_soc":
            code, data = GricClient.from_env().latest_soc()
        elif name == "zeekr_get_vehicle_status":
            code, raw = GricClient.from_env().vehicle_status()
            data = format_vehicle_summary(raw) if (not args.get("raw") and code == 200 and str(raw.get("code")) == "0") else raw
        elif name == "zeekr_get_vehicles":
            code, data = GricClient.from_env().favorite_vehicles()
        elif name == "zeekr_get_vehicle_detail":
            code, data = GricClient.from_env().vehicle_detail()
        elif name == "zeekr_get_capabilities":
            code, data = GricClient.from_env().capabilities()
        elif name == "zeekr_get_vehicle_settings":
            code, data = GricClient.from_env().user_vehicle_settings()
        elif name == "zeekr_app_heartbeat":
            code, data = GricClient.from_env().app_heartbeat()
        elif name == "zeekr_get_booking_charge":
            code, data = GricClient.from_env().booking_charge(int(args.get("group_number", 1)))
        elif name == "zeekr_get_fragrance":
            code, data = GricClient.from_env().fragrance()
        elif name == "zeekr_get_sentry_pics":
            code, data = GricClient.from_env().sentry_pics()
        elif name == "zeekr_get_share_list":
            code, data = GricClient.from_env().share_list(int(args.get("page_size", 20)))
        elif name == "zeekr_get_antitheft_status":
            code, data = GricClient.from_env().overseas_antitheft_status()
        elif name == "zeekr_get_digital_keys":
            c = GricClient.from_env()
            if args.get("mode", "ccc") == "ccc":
                code, data = c.ccc_key_list(signature=str(args.get("signature", "")))
            else:
                code, data = c.digital_key_list(dk_type=int(args.get("dk_type", 1)), signature=str(args.get("signature", "")))
        elif name == "zeekr_remote_control":
            code, data = GricClient.from_env().remote_control(
                service_id=str(args["service_id"]),
                command=str(args["command"]),
                service_parameters=args.get("service_parameters") or [],
            )
        elif name == "zeekr_refresh_gric_token":
            code, data = GricClient.from_env().refresh_tokens(args.get("refresh_token"))

        # Plane 3: SNC H5
        elif name == "zeekr_get_trip_mileage":
            code, data = GricClient.from_env().trip_mileage_base(str(args["vin"]), str(args["account_id"]))
        elif name == "zeekr_get_charge_log_monthly":
            code, data = GricClient.from_env().charge_log_monthly(args.get("payload") or {})

        # Plane 2: ToC Public
        elif name == "zeekr_list_car_models":
            code, data = TocClient.from_env().car_models()
        elif name == "zeekr_list_car_clubs":
            code, data = TocClient.from_env().car_clubs(
                city_code=str(args.get("city_code", "310100")),
                city_name=str(args.get("city_name", "上海市")),
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 10)),
            )
        elif name == "zeekr_list_activities":
            code, data = TocClient.from_env().activity_sessions(
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 20)),
            )
        elif name == "zeekr_get_app_version":
            code, data = TocClient.from_env().app_latest_version(str(args.get("current_version", "5.1.1")))
        elif name == "zeekr_kbs_qa":
            tc = TocClient.from_env()
            if args.get("mode", "guess") == "list":
                code, data = tc.kbs_list(int(args.get("page_no", 1)), int(args.get("page_size", 20)))
            else:
                code, data = tc.kbs_guess_ask(int(args.get("page_size", 20)))
        elif name == "zeekr_get_search_shading":
            code, data = TocClient.from_env().search_shading()
        elif name == "zeekr_get_public_dict":
            code, data = TocClient.from_env().public_dict()

        # Plane 2: ToC Authenticated
        elif name == "zeekr_get_user_home":
            code, data = TocClient.from_env().user_home()
        elif name == "zeekr_get_user_profile":
            code, data = TocClient.from_env().user_profile()
        elif name == "zeekr_get_online_devices":
            code, data = TocClient.from_env().online_devices()
        elif name == "zeekr_get_integral_page":
            code, data = TocClient.from_env().integral_user_page()
        elif name == "zeekr_get_welfare_and_coupons":
            tc = TocClient.from_env()
            c1, r1 = tc.car_welfare_records()
            c2, r2 = tc.coupon_unread()
            code, data = max(c1, c2), {"welfare": r1, "coupon_unread": r2}
        elif name == "zeekr_get_owner_auth_status":
            code, data = TocClient.from_env().owner_auth_status()
        elif name == "zeekr_get_message_box":
            code, data = TocClient.from_env().message_box_list()
        elif name == "zeekr_get_vehicle_menu":
            code, data = TocClient.from_env().vehicle_menu()
        elif name == "zeekr_get_im_contacts":
            tc = TocClient.from_env()
            c1, r1 = tc.im_address_book()
            c2, r2 = tc.im_butler_cards()
            code, data = max(c1, c2), {"address_book": r1, "butler_cards": r2}
        elif name == "zeekr_get_fota_status":
            enc_vin = args.get("encrypted_vin") or os.environ.get("ZEEKR_VEHICLE_IDENTIFIER", "")
            model_code = args.get("model_code") or os.environ.get("ZEEKR_MODEL_CODE", "")
            if not enc_vin or not model_code:
                return True, {"error": "encrypted_vin and model_code are required (or set ZEEKR_VEHICLE_IDENTIFIER / ZEEKR_MODEL_CODE in .env)"}
            tc = TocClient.from_env()
            code, data = tc.fota_query(enc_vin, model_code)
            if args.get("include_night_config", True):
                _, night = tc.fota_night_install(enc_vin)
                data = {"fota": data, "night_install": night}
        elif name == "zeekr_publish_post":
            content = str(args.get("content", "")).strip()
            if not content:
                return True, {"error": "content cannot be empty"}
            code, data = TocClient.from_env().publish_post(content, topic_ids=args.get("topic_ids"))
        elif name == "zeekr_delete_post":
            inv_id = str(args.get("invitation_id", "")).strip()
            if not inv_id:
                return True, {"error": "invitation_id is required"}
            code, data = TocClient.from_env().delete_post(inv_id)

        # Plane 4: Haohan Energy
        elif name == "zeekr_haohan_config":
            hc = HaohanClient.from_env()
            c1, r1 = hc.app_config()
            c2, r2 = hc.charge_params()
            code, data = max(c1, c2), {"app_config": r1, "charge_params": r2}

        # Universal passthrough
        elif name == "zeekr_raw_request":
            plane = args["plane"]
            method = str(args.get("method", "GET")).upper()
            path = str(args["path"])
            query = args.get("query") or None
            body = args.get("body")
            if plane == "gric":
                code, data = GricClient.from_env().request(
                    method, path, query=query, payload=body,
                    with_identifier=bool(args.get("with_identifier", True)),
                    with_auth=bool(args.get("require_auth", True)),
                )
            elif plane == "gric-core":
                gc = GricClient.from_env()
                code, data = gc.request(
                    method, path, host=gc.core_host, query=query, payload=body,
                    with_identifier=bool(args.get("with_identifier", False)),
                    with_auth=bool(args.get("require_auth", True)),
                )
            elif plane == "snc":
                gc = GricClient.from_env()
                code, data = gc.request(
                    method, path, host=gc.SNC_HOST, query=query, payload=body,
                    with_identifier=bool(args.get("with_identifier", True)),
                    with_auth=bool(args.get("require_auth", True)),
                    sig_version="2.0",
                )
            elif plane in ("toc-app", "toc-h5"):
                code, data = TocClient.from_env().request(
                    method, path, query=query, payload=body,
                    mode="h5" if plane == "toc-h5" else "app",
                    require_auth=bool(args.get("require_auth", True)),
                )
            elif plane == "haohan":
                code, data = HaohanClient.from_env().request(method, path, payload=body)
            else:
                return True, {"error": f"Unknown plane: {plane}"}
        else:
            return True, {"error": f"Unknown tool: {name}"}

        return code >= 400, {"http_status": code, "result": data}
    except Exception as exc:
        return True, {"error": str(exc)}


def _send(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle_message(msg: dict[str, Any]) -> None:
    req_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if method == "initialize":
        _send({"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO}})
    elif method in ("notifications/initialized", "notifications/cancelled"):
        return
    elif method == "ping":
        _send({"jsonrpc": "2.0", "id": req_id, "result": {}})
    elif method == "tools/list":
        _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        is_err, payload = dispatch_tool(params.get("name", ""), params.get("arguments") or {})
        _send({"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}], "isError": is_err}})
    elif req_id is not None:
        _send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def main() -> int:
    load_dotenv(Path(__file__).resolve().parent / ".env")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            _send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}})
            continue
        handle_message(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
