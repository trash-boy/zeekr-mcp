# zeekr-mcp

国内极氪（Zeekr China）全量多平面 API 客户端与 **MCP Server v4.2**（纯 Python 标准库，零三方依赖，BYOK 零硬编码密钥，支持 `ZEEKR_DISABLED_TOOLS` 按需禁用高危工具）。

> **免责声明**：本项目仅用于个人自有车辆与授权账号的互操作研究，不内置任何厂商密钥或个人凭据，不隶属于极氪、吉利或亿咖通。请勿高频滥用接口。

## 功能概览（91 个 MCP 工具 + 内置 1,073 条全量目录检索）

覆盖国内极氪 **5 套 HTTP 后端平面**，其中 **81+ 只读 MCP 工具 + 295 条 ToC 目录接口均已实测线上 `HTTP 200` 跑通**：

- **车联网 GRIC v2.1（16 个）**：`zeekr_get_vehicle_status`（125+ 车况字段，摘要含电量/续航/哨兵/胎压/位置/中文时间）、`zeekr_get_control_state`（哨兵模式 `sentry_mode_on`、驻车舒享、露营/洗车/访客模式、冰箱与手套箱开关）、`zeekr_get_soc`（充电限值）、`zeekr_get_vehicles`、`zeekr_get_vehicle_detail`、`zeekr_get_capabilities`（72 项能力码）、`zeekr_get_vehicle_settings`、`zeekr_app_heartbeat`、`zeekr_get_booking_charge`、`zeekr_get_fragrance`、`zeekr_get_sentry_pics`、`zeekr_get_share_list`、`zeekr_get_antitheft_status`、`zeekr_get_digital_keys`、`zeekr_remote_control`、`zeekr_refresh_gric_token`
- **车况深挖与计划（19 个）**：`zeekr_get_power_mode`、`zeekr_get_qrvs`（快充实时电压/电流/功率）、`zeekr_get_vtm`（热管理/预空调）、`zeekr_get_fridge`、`zeekr_get_widget_status`、`zeekr_get_charging_plan`（预约充电计划）、`zeekr_get_discharge_soc`（对外放电 SOC）、`zeekr_get_latest_travel_plan`、`zeekr_get_booking_vtm`、`zeekr_get_travel_plan_list`（出发计划 v2）、`zeekr_get_ai_climate`、`zeekr_get_smart_temp`、`zeekr_get_fridge_data`、`zeekr_get_trip_journal`（行车日志分页）、`zeekr_get_car_message_count`、`zeekr_list_iot_products`（灵动贴/安全舱等）、`zeekr_list_fences`（电子围栏）、`zeekr_get_sentinel_photos`、`zeekr_get_digital_key_slots`
- **行程与月度充电记录（2 个）**：`zeekr_get_trip_mileage`、`zeekr_get_charge_log_monthly`
- **充电地图 & 浩瀚能源（8 个）**：`zeekr_search_charging_stations`（附近充电站 V4）、`zeekr_get_charging_bubbles`（地图气泡聚合）、`zeekr_get_charging_map_config`、`zeekr_get_active_charge_order`、`zeekr_get_station_detail`（电站详情与电价）、`zeekr_get_station_dynamic`（实时快/慢充空枪与功率）、`zeekr_get_station_connectors`（逐枪明细）、`zeekr_haohan_config`
- **服务网点（1 个）**：`zeekr_search_service_shops`（极氪家/售后门店查询）
- **极分、签到、Z-Green 与话题活动（10 个）**：`zeekr_get_integral_history`（极分收支流水）、`zeekr_get_earn_integral_rules`（官方赚极分规则）、`zeekr_get_uncollected_balls`（待领取极分/碎片球）、`zeekr_daily_signin`（每日签到）、`zeekr_daily_signin_lucky`（签到抽奖）、`zeekr_signin_omission`（漏签补签）、`zeekr_collect_energy_balls`（收取 Z-Green 能量/极分球）、`zeekr_get_user_posts`（用户发帖记录含配图与话题）、`zeekr_get_topic_detail`（话题详情与规则）、`zeekr_scan_points_campaigns`（自动扫描极分活动并比对已参与/未参与）
- **社区、个人中心、订单、功能商城与 FOTA（33 个）**：`zeekr_list_car_models`、`zeekr_list_car_clubs`、`zeekr_list_activities`、`zeekr_get_app_version`、`zeekr_kbs_qa`、`zeekr_get_search_shading`、`zeekr_get_public_dict`、`zeekr_get_post_detail`、`zeekr_get_post_comments`、`zeekr_list_topics`、`zeekr_get_bbs_user`、`zeekr_get_user_home`、`zeekr_get_user_profile`、`zeekr_get_online_devices`、`zeekr_get_integral_page`、`zeekr_get_welfare_and_coupons`、`zeekr_get_owner_auth_status`、`zeekr_get_message_box`、`zeekr_get_messages`、`zeekr_get_vehicle_menu`、`zeekr_get_im_contacts`、`zeekr_get_zgreen_center`、`zeekr_get_zeekr_value_tasks`、`zeekr_get_fota_status`、`zeekr_get_signin_status`、`zeekr_get_medals`、`zeekr_get_collections`、`zeekr_get_track_rank`、`zeekr_get_fmall_functions`、`zeekr_get_orders`、`zeekr_global_search`、`zeekr_publish_post`（支持 `topic_ids` + `img_items` 配图）、`zeekr_delete_post`
- **全量目录检索 & 万能透传（2 个）**：`zeekr_search_api_catalog`（检索内置 1,073 条 ToC 目录）+ `zeekr_raw_request`（自动签名调用任意路径）

GRIC 访问令牌过期时会自动用 refresh token 换新一次并写回 `.env`（可用 `ZEEKR_ENV_FILE` 指定其他文件），不需要手动重抓。

完整文档：
- [`docs/API_SPEC.md`](docs/API_SPEC.md) — 5 平面协议与签名规范
- [`docs/zeekr-api-catalog.md`](docs/zeekr-api-catalog.md) & [`docs/zeekr-toc-rpc-catalog.csv`](docs/zeekr-toc-rpc-catalog.csv) — 1,073 条全量接口总索引与探活状态
- [`docs/zeekr-control-surface.md`](docs/zeekr-control-surface.md) — 座舱 297 项控制指令面
- [`docs/zeekr-ios-5.1.1-architecture.md`](docs/zeekr-ios-5.1.1-architecture.md) — iOS 5.1.1 架构解剖与架构图

## 快速开始

### 1. 配置本地 `.env`（绝不入库）

```bash
cp .env.example .env
chmod 600 .env
```

按 `.env.example` 填入你从自己设备抓包提取的签名密钥与会话 Token（`.env` 已在 `.gitignore` 中忽略）。

### 2. 注册到 Claude Code MCP

```bash
claude mcp add zeekr -s user -- python3 /绝对路径/zeekr-mcp/zeekr_mcp.py
```

### 3. 运行单元测试

```bash
python3 -m unittest -v test_zeekr_client.py
```
