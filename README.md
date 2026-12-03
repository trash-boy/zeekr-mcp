# zeekr-mcp

国内极氪（Zeekr China）双平面 API 客户端与 **MCP Server**（纯 Python 标准库，零三方依赖，BYOK 零硬编码密钥）。

> **免责声明**：本项目仅用于个人自有车辆与授权账号的互操作研究，不内置任何厂商密钥或个人凭据，不隶属于极氪、吉利或亿咖通。请勿高频滥用接口。

## 功能概览

暴露 **38 个 MCP 工具**，覆盖国内极氪 4 套 HTTP 业务平面 + 万能自动签名透传：

- **车联网 GRIC v2.1（15 个）**：`zeekr_get_vehicle_status`（125+ 车况字段）、`zeekr_get_soc`（充电限值）、`zeekr_get_vehicles`、`zeekr_get_vehicle_detail`、`zeekr_get_capabilities`（72 项能力码）、`zeekr_get_vehicle_settings`、`zeekr_app_heartbeat`、`zeekr_get_booking_charge`、`zeekr_get_fragrance`、`zeekr_get_sentry_pics`、`zeekr_get_share_list`、`zeekr_get_antitheft_status`、`zeekr_get_digital_keys`、`zeekr_remote_control`、`zeekr_refresh_gric_token`
- **行程与充电记录（2 个）**：`zeekr_get_trip_mileage`、`zeekr_get_charge_log_monthly`
- **社区与业务 ToC SHA-1（19 个）**：`zeekr_list_car_models`、`zeekr_list_car_clubs`、`zeekr_list_activities`、`zeekr_get_app_version`、`zeekr_kbs_qa`、`zeekr_get_search_shading`、`zeekr_get_public_dict`、`zeekr_get_user_home`、`zeekr_get_user_profile`、`zeekr_get_online_devices`、`zeekr_get_integral_page`、`zeekr_get_welfare_and_coupons`、`zeekr_get_owner_auth_status`、`zeekr_get_message_box`、`zeekr_get_vehicle_menu`、`zeekr_get_im_contacts`、`zeekr_get_fota_status`、`zeekr_publish_post`、`zeekr_delete_post`
- **浩瀚能源（1 个）**：`zeekr_haohan_config`
- **万能签名透传（1 个）**：`zeekr_raw_request`（支持 `gric` / `gric-core` / `snc` / `toc-app` / `toc-h5` / `haohan` 自动签名）

完整协议与接口逆向文档见 [`docs/API_SPEC.md`](docs/API_SPEC.md)。

## 快速开始

### 1. 配置本地 `.env`（绝不入库）

```bash
cp .env.example .env
chmod 600 .env
```

按 `.env.example` 填入你从自己设备抓包提取的签名密钥与会话 Token（`.env` 已在 `.gitignore` 中忽略）。

> **防互踢提示**：直接拿当前 `ZEEKR_GRIC_ACCESS_TOKEN` 做只读查询（有效期约 7 天）不会踢掉手机 App；若需长期自动刷新 `refreshToken`，建议使用**副账号（主号把车共享给副号）**。

### 2. 注册到 Claude Code MCP

```bash
claude mcp add zeekr -s user -- python3 /绝对路径/zeekr-mcp/zeekr_mcp.py
```

### 3. 命令行使用与单元测试

```bash
python3 -m unittest -v test_zeekr_client.py
python3 zeekr_client.py status
python3 zeekr_client.py home
python3 zeekr_client.py post "动态内容"
```
