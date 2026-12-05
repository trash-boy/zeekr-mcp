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
    format_control_state,
    format_vehicle_summary,
    load_dotenv,
)

SERVER_INFO = {"name": "zeekr-mcp", "version": "4.2.0"}
PROTOCOL_VERSION = "2024-11-05"

_EMPTY_SCHEMA = {"type": "object", "properties": {}, "additionalProperties": False}

TOOLS: list[dict[str, Any]] = [
    # --- Plane 1: GRIC v2.1 (14 tools) ---
    {"name": "zeekr_get_soc", "description": "[GRIC v2.1] Query target charging SOC limit (in tenths, e.g. 1000 = 100.0%). For actual live battery SOC %, use zeekr_get_vehicle_status.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_vehicle_status",
        "description": "[GRIC v2.1] Query full vehicle status (125+ fields across 10 sections; summary includes soc_pct, range_km, sentry_mode_on/vstdModeStatus, doors, tires, position, update_time_cst). Set raw=true for full payload.",
        "inputSchema": {"type": "object", "properties": {"raw": {"type": "boolean", "default": False}}, "additionalProperties": False},
    },
    {
        "name": "zeekr_get_control_state",
        "description": "[GRIC v2.1] Query live vehicle control-mode switches (Sentry Mode / 哨兵模式 sentry_mode_on via vstdModeState, parking comfort, camping, wash-car, visitor, repair, fridge, glovebox). Set raw=true for full payload.",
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
        "description": "[ToC Public] List community square activity sessions by city & coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city_name": {"type": "string", "default": "上海市"},
                "latitude": {"type": "number", "default": 31.2304},
                "longitude": {"type": "number", "default": 121.4737},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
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
    {
        "name": "zeekr_get_public_dict",
        "description": "[ToC Public] Query global public dictionary by type_id (default 'zkapp_domain').",
        "inputSchema": {"type": "object", "properties": {"type_id": {"type": "string", "default": "zkapp_domain"}}, "additionalProperties": False},
    },

    # --- Charging Map (ToC + Haohan Energy, 7 tools) ---
    {
        "name": "zeekr_search_charging_stations",
        "description": "[Charging Map V4] Search nearby charging stations around (latitude, longitude) with distance, brand, power, price, and free guns.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number", "default": 31.2304},
                "longitude": {"type": "number", "default": 121.4737},
                "delta": {"type": "number", "description": "Bounding box half-size in degrees (~0.02 = ~2km)", "default": 0.02},
                "sort_type": {"type": "integer", "description": "1=recommended, 2=distance", "default": 2},
                "current": {"type": "integer", "default": 1},
                "size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_charging_bubbles",
        "description": "[Charging Map] Fetch map cluster/station bubbles with live free/total gun badges around (latitude, longitude).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number", "default": 31.2304},
                "longitude": {"type": "number", "default": 121.4737},
                "delta": {"type": "number", "default": 0.02},
                "zoom": {"type": "integer", "default": 500},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_charging_map_config",
        "description": "[Charging Map] Query charging map filter definitions and user charging features.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "province_code": {"type": "string", "default": "310000"},
                "city_code": {"type": "string", "default": "310100"},
            },
            "additionalProperties": False,
        },
    },
    {"name": "zeekr_get_active_charge_order", "description": "[Charging Map] Query currently active charging order details.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_station_detail",
        "description": "[Haohan Energy] Get full charging station detail (address, opening hours, time-of-use electricity/service prices, parking fee, score).",
        "inputSchema": {
            "type": "object",
            "properties": {"station_id": {"type": "string", "description": "Station ID from zeekr_search_charging_stations"}},
            "required": ["station_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_station_dynamic",
        "description": "[Haohan Energy] Get live charging station availability (ableDcCount/dcCount, ableAcCount/acCount, powerRangeStr, review tags).",
        "inputSchema": {
            "type": "object",
            "properties": {"station_id": {"type": "string"}},
            "required": ["station_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_station_connectors",
        "description": "[Haohan Energy] List individual charging connectors/guns at a station (status, kW power, connector ID, ground lock).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "station_id": {"type": "string"},
                "current": {"type": "integer", "default": 1},
                "size": {"type": "integer", "default": 20},
            },
            "required": ["station_id"],
            "additionalProperties": False,
        },
    },

    # --- Service Stores & Community Deep Read & Mine Deep Read (7 tools) ---
    {
        "name": "zeekr_search_service_shops",
        "description": "[Service] Search Zeekr service centers / Zeekr Home stores by city and coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "default": "上海市"},
                "latitude": {"type": "string", "default": "31.2304"},
                "longitude": {"type": "string", "default": "121.4737"},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_post_detail",
        "description": "[Community] Fetch full detail of a community post by invitation id.",
        "inputSchema": {"type": "object", "properties": {"invitation_id": {"type": "string"}}, "required": ["invitation_id"], "additionalProperties": False},
    },
    {
        "name": "zeekr_get_post_comments",
        "description": "[Community] List paginated comments on a community post.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "module_id": {"type": "string", "description": "Post/invitation ID"},
                "module_type": {"type": "integer", "default": 1},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 15},
            },
            "required": ["module_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_list_topics",
        "description": "[Community] List trending community topics/hashtags for publishing posts.",
        "inputSchema": {"type": "object", "properties": {"page_no": {"type": "integer", "default": 1}, "page_size": {"type": "integer", "default": 20}}, "additionalProperties": False},
    },
    {
        "name": "zeekr_get_bbs_user",
        "description": "[Community] Query community user profile by account_id.",
        "inputSchema": {"type": "object", "properties": {"account_id": {"type": "string"}}, "additionalProperties": False},
    },
    {
        "name": "zeekr_get_zgreen_center",
        "description": "[Mine] Query Z-Green carbon reduction achievements, rankings, and uncollected energy balls.",
        "inputSchema": {"type": "object", "properties": {"account_id": {"type": "string"}}, "additionalProperties": False},
    },
    {
        "name": "zeekr_get_zeekr_value_tasks",
        "description": "[Mine] Query Zeekr Value (极值) level welfare definitions and growth tasks.",
        "inputSchema": _EMPTY_SCHEMA,
    },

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
        "description": "[ToC Auth - WRITE] Publish a short community post (动态, max 800 chars) with optional topic_ids and img_items ({url, width, height} on zeekrlife-oss). Only call when explicitly requested.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "topic_ids": {"type": "array", "items": {"type": "string"}, "default": []},
                "img_items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string"},
                            "width": {"type": "integer"},
                            "height": {"type": "integer"},
                        },
                        "required": ["url", "width", "height"],
                    },
                    "default": [],
                },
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

    # --- Deep status / plans / defence (19 tools, all verified live 2026-12-03) ---
    {"name": "zeekr_get_power_mode", "description": "[GRIC Deep] Query power mode (0=off/standby, 1=on, 2=ready).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_qrvs", "description": "[GRIC Deep] Quick-refresh charge state: chargerState, chargeVoltage/Current/Speed/Power, dcChargePowerLimitSts.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_vtm", "description": "[GRIC Deep] Query VTM thermal-management / pre-climate state and its setting list.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_fridge", "description": "[GRIC Deep] Query in-car fridge state (activeStatus, temperature, per-compartment settings).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_widget_status", "description": "[GRIC Deep] Query the compact home-screen widget status payload.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_charging_plan", "description": "[GRIC Deep] Query the scheduled charging plan (timerId, target SOC, startTime/endTime).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_discharge_soc", "description": "[GRIC Deep] Query the latest V2L/discharge SOC snapshot.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_latest_travel_plan", "description": "[GRIC Deep] Query the most recent departure/travel plan snapshot.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_booking_vtm", "description": "[GRIC Deep] Query the booking VTM (pre-conditioning booking) record.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_travel_plan_list", "description": "[GRIC Deep] Query the v2 departure-plan list (BookTravel / cycle times per weekday).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_ai_climate", "description": "[GRIC Deep] Query AI climate state (returns the current AI climate command, e.g. stop).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_smart_temp", "description": "[GRIC Deep] Query the smart-temperature remote-control setting.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_fridge_data", "description": "[GRIC Deep] Query fridge data from the app BFF remote-control service.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_trip_journal",
        "description": "[GRIC Deep] Query the paged trip journal (行车日志) list.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 10},
            },
            "additionalProperties": False,
        },
    },
    {"name": "zeekr_get_car_message_count", "description": "[GRIC Deep] Query unread in-car alarm message count.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_list_iot_products", "description": "[GRIC Deep] List IoT accessory catalog (灵动贴, 安全舱, 机械臂, ...).", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_list_fences",
        "description": "[GRIC Deep] List geofences (电子围栏) configured for the vehicle.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 10},
            },
            "additionalProperties": False,
        },
    },
    {"name": "zeekr_get_sentinel_photos", "description": "[GRIC Deep] Query sentry photo list from the vehicle-guard service (CN exclusive).", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_digital_key_slots", "description": "[GRIC Deep] Query remaining digital-key slots for this device.", "inputSchema": _EMPTY_SCHEMA},

    # --- ToC Catalog Expanded Verified Read-Only Tools (8 tools) ---
    {"name": "zeekr_get_signin_status", "description": "[ToC Auth] Check today's daily sign-in status and sign-in centre progress.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_messages",
        "description": "[ToC Auth] Fetch paginated messages inside a message box (e.g. box_id=8 for 爱车提醒, 1=系统消息, 9991=互动消息).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "box_id": {"type": "integer", "description": "Message box ID from zeekr_get_message_box", "default": 8},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 10},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_medals",
        "description": "[ToC Auth] List Zeekr medal templates and progress.",
        "inputSchema": {"type": "object", "properties": {"page_no": {"type": "integer", "default": 1}, "page_size": {"type": "integer", "default": 20}}, "additionalProperties": False},
    },
    {"name": "zeekr_get_collections", "description": "[ToC Auth] List Zeekr digital collectibles / achievement gallery items.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_track_rank", "description": "[ToC Auth] Query Zeekr track lap-time leaderboard.", "inputSchema": _EMPTY_SCHEMA},
    {"name": "zeekr_get_fmall_functions", "description": "[ToC Auth] Query OTA feature mall (功能商城) subscribable function tree and pricing.", "inputSchema": _EMPTY_SCHEMA},
    {
        "name": "zeekr_get_orders",
        "description": "[ToC Auth] Query combined vehicle/retail orders, vehicle sublist, and mall orders.",
        "inputSchema": {"type": "object", "properties": {"page_no": {"type": "integer", "default": 1}, "page_size": {"type": "integer", "default": 10}}, "additionalProperties": False},
    },
    {
        "name": "zeekr_global_search",
        "description": "[ToC] Search across Zeekr community/content by keyword, or omit keyword to list hot search words.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "default": ""},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 10},
            },
            "additionalProperties": False,
        },
    },

    # --- Points, Sign-in, Z-Green & Campaign Tools (10 tools) ---
    {
        "name": "zeekr_get_integral_history",
        "description": "[Points] Query Zeekr points (极分) ledger history (earn & spend records).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_earn_integral_rules",
        "description": "[Points] Query official earn-points (赚极分) task list and reward rules.",
        "inputSchema": _EMPTY_SCHEMA,
    },
    {
        "name": "zeekr_get_uncollected_balls",
        "description": "[Z-Green] List uncollected Z-Green energy, points, and fragment balls (待领取极分/碎片球).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_daily_signin",
        "description": "[Points - WRITE] Execute daily check-in (每日签到). Set with_lucky=true to also trigger the daily lucky draw.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "with_lucky": {"type": "boolean", "default": False},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_daily_signin_lucky",
        "description": "[Points - WRITE] Trigger daily sign-in lucky draw (签到抽奖).",
        "inputSchema": _EMPTY_SCHEMA,
    },
    {
        "name": "zeekr_signin_omission",
        "description": "[Points - WRITE] Retroactive sign-in for a missed day (漏签补签). Pass optional payload fields if required.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "payload": {"type": "object", "default": {}},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_collect_energy_balls",
        "description": "[Z-Green - WRITE] Collect uncollected Z-Green energy/points/fragment balls. Set collect_all=true for collectedAllEnergy or provide ball_ids/payload for collectIntegralZeekrBalls.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ball_ids": {"type": "array", "items": {"type": "string"}},
                "collect_all": {"type": "boolean", "default": False},
                "payload": {"type": "object"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_user_posts",
        "description": "[Community] List published posts of the current user (or specified account_id), including attached topicInfos and imgItemList.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_get_topic_detail",
        "description": "[Community] Query full topic description, rules, post count, and interaction count by topic_id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic_id": {"type": "string"},
            },
            "required": ["topic_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "zeekr_scan_points_campaigns",
        "description": "[Community / Points] Scan trending topics for points/prize campaigns and cross-reference against the current user's published posts to show joined vs missed campaigns.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page_no": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 15},
                "user_post_limit": {"type": "integer", "default": 50},
            },
            "additionalProperties": False,
        },
    },

    # --- Local 1,073-Endpoint Catalog Search (pairs with zeekr_raw_request to unlock all 354+ verified APIs) ---
    {
        "name": "zeekr_search_api_catalog",
        "description": "[Local Catalog] Search the bundled 1,073-endpoint ToC RPC catalog (docs/zeekr-toc-rpc-catalog.csv) by keyword, service, or verified status, returning exact Method, Path, and parameter hints for zeekr_raw_request.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keyword matching path, service, biz, or param_hint", "default": ""},
                "service": {"type": "string", "description": "Optional microservice filter e.g. zeekrlife-bbs-theme", "default": ""},
                "only_verified": {"type": "boolean", "description": "Only return live-verified read-only endpoints (default true)", "default": True},
                "limit": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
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
        elif name == "zeekr_get_control_state":
            code, raw = GricClient.from_env().control_state()
            data = format_control_state(raw) if (not args.get("raw") and code == 200 and str(raw.get("code")) == "0") else raw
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

        # GRIC deep status / plans / defence
        elif name == "zeekr_get_power_mode":
            code, data = GricClient.from_env().power_mode()
        elif name == "zeekr_get_qrvs":
            code, data = GricClient.from_env().qrvs_status()
        elif name == "zeekr_get_vtm":
            code, data = GricClient.from_env().vtm_status()
        elif name == "zeekr_get_fridge":
            code, data = GricClient.from_env().fridge_status()
        elif name == "zeekr_get_widget_status":
            code, data = GricClient.from_env().widget_status()
        elif name == "zeekr_get_charging_plan":
            code, data = GricClient.from_env().charging_plan()
        elif name == "zeekr_get_discharge_soc":
            code, data = GricClient.from_env().latest_discharge_soc()
        elif name == "zeekr_get_latest_travel_plan":
            code, data = GricClient.from_env().latest_travel_plan()
        elif name == "zeekr_get_booking_vtm":
            code, data = GricClient.from_env().booking_vtm()
        elif name == "zeekr_get_travel_plan_list":
            code, data = GricClient.from_env().travel_plan()
        elif name == "zeekr_get_ai_climate":
            code, data = GricClient.from_env().ai_climate_status()
        elif name == "zeekr_get_smart_temp":
            code, data = GricClient.from_env().smart_temp()
        elif name == "zeekr_get_fridge_data":
            code, data = GricClient.from_env().fridge_data()
        elif name == "zeekr_get_trip_journal":
            code, data = GricClient.from_env().trip_journal(
                int(args.get("page_no", 1)), int(args.get("page_size", 10))
            )
        elif name == "zeekr_get_car_message_count":
            code, data = GricClient.from_env().car_message_count()
        elif name == "zeekr_list_iot_products":
            code, data = GricClient.from_env().iot_products()
        elif name == "zeekr_list_fences":
            code, data = GricClient.from_env().fence_page(
                int(args.get("page_no", 1)), int(args.get("page_size", 10))
            )
        elif name == "zeekr_get_sentinel_photos":
            code, data = GricClient.from_env().sentinel_photo_list()
        elif name == "zeekr_get_digital_key_slots":
            code, data = GricClient.from_env().digital_key_slots()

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
                city_name=str(args.get("city_name", "上海市")),
                latitude=float(args.get("latitude", 31.2304)),
                longitude=float(args.get("longitude", 121.4737)),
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
            code, data = TocClient.from_env().public_dict(str(args.get("type_id", "zkapp_domain")))

        # Charging Map (ToC + Haohan)
        elif name == "zeekr_search_charging_stations":
            code, data = TocClient.from_env().search_charging_stations(
                latitude=float(args.get("latitude", 31.2304)),
                longitude=float(args.get("longitude", 121.4737)),
                delta=float(args.get("delta", 0.02)),
                sort_type=int(args.get("sort_type", 2)),
                current=int(args.get("current", 1)),
                size=int(args.get("size", 20)),
            )
        elif name == "zeekr_get_charging_bubbles":
            code, data = TocClient.from_env().charging_bubbles(
                latitude=float(args.get("latitude", 31.2304)),
                longitude=float(args.get("longitude", 121.4737)),
                delta=float(args.get("delta", 0.02)),
                zoom=int(args.get("zoom", 500)),
            )
        elif name == "zeekr_get_charging_map_config":
            code, data = TocClient.from_env().charging_map_config(
                province_code=str(args.get("province_code", "310000")),
                city_code=str(args.get("city_code", "310100")),
            )
        elif name == "zeekr_get_active_charge_order":
            code, data = TocClient.from_env().active_charge_order()
        elif name == "zeekr_get_station_detail":
            code, data = HaohanClient.from_env().station_detail(str(args["station_id"]))
        elif name == "zeekr_get_station_dynamic":
            code, data = HaohanClient.from_env().station_dynamic(str(args["station_id"]))
        elif name == "zeekr_get_station_connectors":
            code, data = HaohanClient.from_env().station_connectors(
                station_id=str(args["station_id"]),
                current=int(args.get("current", 1)),
                size=int(args.get("size", 20)),
            )

        # Service Shops & Community Deep & Mine Deep
        elif name == "zeekr_search_service_shops":
            code, data = TocClient.from_env().search_service_shops(
                city=str(args.get("city", "上海市")),
                latitude=str(args.get("latitude", "31.2304")),
                longitude=str(args.get("longitude", "121.4737")),
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 20)),
            )
        elif name == "zeekr_get_post_detail":
            code, data = TocClient.from_env().post_detail(str(args["invitation_id"]))
        elif name == "zeekr_get_post_comments":
            code, data = TocClient.from_env().post_comments(
                module_id=str(args["module_id"]),
                module_type=int(args.get("module_type", 1)),
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 15)),
            )
        elif name == "zeekr_list_topics":
            code, data = TocClient.from_env().list_topics(int(args.get("page_no", 1)), int(args.get("page_size", 20)))
        elif name == "zeekr_get_bbs_user":
            code, data = TocClient.from_env().bbs_user(args.get("account_id"))
        elif name == "zeekr_get_zgreen_center":
            tc = TocClient.from_env()
            c1, r1 = tc.zgreen_center()
            aid = tc.resolve_account_id(args.get("account_id"))
            if aid:
                c2, r2 = tc.uncollected_energy_balls(aid)
                code, data = max(c1, c2), {"zgreen": r1, "energy_balls": r2}
            else:
                code, data = c1, {"zgreen": r1}
        elif name == "zeekr_get_zeekr_value_tasks":
            tc = TocClient.from_env()
            c1, r1 = tc.zlevel_welfare()
            c2, r2 = tc.zeekr_value_tasks()
            code, data = max(c1, c2), {"zlevel_welfare": r1, "tasks": r2}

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
            enc_vin = (
                args.get("encrypted_vin")
                or os.environ.get("ZEEKR_FOTA_ENCRYPTED_VIN")
                or os.environ.get("ZEEKR_VEHICLE_IDENTIFIER", "")
            )
            model_code = args.get("model_code") or os.environ.get("ZEEKR_MODEL_CODE", "")
            if not enc_vin or not model_code:
                return True, {"error": "encrypted_vin and model_code are required (or set ZEEKR_FOTA_ENCRYPTED_VIN / ZEEKR_MODEL_CODE in .env)"}
            tc = TocClient.from_env()
            code, data = tc.fota_query(enc_vin, model_code)
            if args.get("include_night_config", True):
                _, night = tc.fota_night_install(enc_vin)
                data = {"fota": data, "night_install": night}
        elif name == "zeekr_publish_post":
            content = str(args.get("content", "")).strip()
            if not content:
                return True, {"error": "content cannot be empty"}
            code, data = TocClient.from_env().publish_post(
                content,
                topic_ids=args.get("topic_ids"),
                img_items=args.get("img_items"),
            )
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

        # ToC Expanded Verified Tools
        elif name == "zeekr_get_signin_status":
            code, data = TocClient.from_env().signin_status()
        elif name == "zeekr_get_messages":
            code, data = TocClient.from_env().message_page(
                box_id=args.get("box_id", 8),
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 10)),
            )
        elif name == "zeekr_get_medals":
            code, data = TocClient.from_env().medals(int(args.get("page_no", 1)), int(args.get("page_size", 20)))
        elif name == "zeekr_get_collections":
            code, data = TocClient.from_env().collections()
        elif name == "zeekr_get_track_rank":
            code, data = TocClient.from_env().track_rank()
        elif name == "zeekr_get_fmall_functions":
            code, data = TocClient.from_env().fmall_functions()
        elif name == "zeekr_get_orders":
            code, data = TocClient.from_env().orders_summary(int(args.get("page_no", 1)), int(args.get("page_size", 10)))
        elif name == "zeekr_global_search":
            code, data = TocClient.from_env().global_search(
                keyword=str(args.get("keyword", "")),
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 10)),
            )

        # Points, Sign-in, Z-Green & Campaigns
        elif name == "zeekr_get_integral_history":
            code, data = TocClient.from_env().integral_history(
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 20)),
            )
        elif name == "zeekr_get_earn_integral_rules":
            code, data = TocClient.from_env().earn_integral_rules()
        elif name == "zeekr_get_uncollected_balls":
            code, data = TocClient.from_env().uncollected_energy_balls(
                account_id=args.get("account_id"),
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 20)),
            )
        elif name == "zeekr_daily_signin":
            tc = TocClient.from_env()
            code, data = tc.daily_signin()
            if args.get("with_lucky"):
                c2, r2 = tc.daily_signin_lucky()
                code = max(code, c2)
                data = {"signin": data, "lucky": r2}
        elif name == "zeekr_daily_signin_lucky":
            code, data = TocClient.from_env().daily_signin_lucky()
        elif name == "zeekr_signin_omission":
            code, data = TocClient.from_env().signin_omission(args.get("payload"))
        elif name == "zeekr_collect_energy_balls":
            code, data = TocClient.from_env().collect_energy_balls(
                ball_ids=args.get("ball_ids"),
                collect_all=bool(args.get("collect_all", False)),
                payload=args.get("payload"),
            )
        elif name == "zeekr_get_user_posts":
            code, data = TocClient.from_env().user_posts(
                account_id=args.get("account_id"),
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 20)),
            )
        elif name == "zeekr_get_topic_detail":
            tid = str(args.get("topic_id", "")).strip()
            if not tid:
                return True, {"error": "topic_id is required"}
            code, data = TocClient.from_env().topic_detail(tid)
        elif name == "zeekr_scan_points_campaigns":
            code, data = TocClient.from_env().scan_points_campaigns(
                page_no=int(args.get("page_no", 1)),
                page_size=int(args.get("page_size", 15)),
                user_post_limit=int(args.get("user_post_limit", 50)),
            )

        # Local 1,073-endpoint catalog search
        elif name == "zeekr_search_api_catalog":
            import csv as _csv

            cat_path = Path(__file__).resolve().parent / "docs" / "zeekr-toc-rpc-catalog.csv"
            if not cat_path.is_file():
                return True, {"error": f"Catalog CSV not found at {cat_path}"}
            q = str(args.get("query", "")).strip().lower()
            svc_f = str(args.get("service", "")).strip().lower()
            only_v = bool(args.get("only_verified", True))
            limit = max(1, min(int(args.get("limit", 20)), 100))
            matches = []
            with cat_path.open(encoding="utf-8-sig") as fh:
                for row in _csv.DictReader(fh):
                    if only_v and (row.get("live") != "成功" or row.get("kind", "").startswith("写")):
                        continue
                    if svc_f and svc_f not in row.get("service", "").lower():
                        continue
                    hay = " ".join(row.get(k, "") for k in ("service", "biz", "path", "param_hint", "rpc")).lower()
                    if q and q not in hay:
                        continue
                    matches.append({
                        "service": row.get("service"),
                        "biz": row.get("biz"),
                        "method": row.get("method"),
                        "path": row.get("path"),
                        "kind": row.get("kind"),
                        "live": row.get("live"),
                        "param_hint": row.get("param_hint"),
                    })
                    if len(matches) >= limit:
                        break
            return False, {"http_status": 200, "result": {"count": len(matches), "matches": matches}}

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


def _disabled_tools() -> set[str]:
    return {t.strip() for t in os.environ.get("ZEEKR_DISABLED_TOOLS", "").split(",") if t.strip()}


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
        disabled = _disabled_tools()
        _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": [t for t in TOOLS if t["name"] not in disabled]}})
    elif method == "tools/call":
        name = params.get("name", "")
        if name in _disabled_tools():
            is_err, payload = True, {"error": f"Tool {name} is disabled by ZEEKR_DISABLED_TOOLS"}
        else:
            is_err, payload = dispatch_tool(name, params.get("arguments") or {})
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
