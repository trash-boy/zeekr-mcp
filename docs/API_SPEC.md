# 国内极氪 iOS App（v5.1.1 / `com.zeekrlife.mobile`）全量接口逆向总手册

> **数据来源**：基于本人设备与自有账号的实测 Loon 全量抓包（943 条全 App 巡检请求 + 414 条社区发帖/删帖请求，共提炼 **96 个实测生产接口**）+ 官方 iOS v5.1.1 `.ipa` 静态元数据与未加密符号表（`GRIRemoteIOVService` **302 个方法**、**345 个请求参数类**、**41 个车型功能码**、**72 个车端能力标志**）。  
> **脱敏声明**：本文档仅包含协议规范、路由、字段 Schema 与签名算法，**不含任何个人 Token、VIN、车牌、定位或厂商硬编码密钥**。

---

## 一、六大后端平面与认证签名体系总览

国内极氪 iOS 客户端并非单体后端，而是由 **6 个完全独立的后端平面**拼装而成：

```mermaid
flowchart LR
    App["ZeekrLife iOS v5.1.1"]
    App -->|"GRIC-sig-v2.1 + 裸 RS256 JWT"| GRIC["吉利车联网中台\ngric-z-api.geely.com\ngric-api.geely.com"]
    App -->|"ToC-SHA1 + Bearer HS256 JWT"| TOC["极氪 ToC / mPaaS 网关\napi-gw-toc.zeekrlife.com"]
    App -->|"GRIC-sig-v2.0 + 裸 JWT"| SNC["行程/充电 H5 微服务\nsnc-static.zeekrlife.com/svc"]
    App -->|"Bearer JWT + Socket.IO"| HH["浩瀚能源充电网\ngateway-prod.haohanpower.tech\nhaohan-socket-prod.haohanpower.tech"]
    App -->|"BLE / CarKey / Thrift / WS / DLNA"| CAR["车端近场 & 局域网直连"]
    App -->|"JPush / NIM / 易盾 / 神策 / SLS / RTC"| INFRA["基础与三方基础设施"]
```

### 认证与签名算法对照表

| 平面 | 代表域名 | SSL Pinning | 鉴权 Header | 签名算法 |
|---|---|---:|---|---|
| **1. GRIC 车联网中台** | `gric-z-api.geely.com`<br>`gric-api.geely.com` | 无 | `authorization: <裸RS256_JWT>`（无 `Bearer `） | **HMAC-SHA256 (`v2.1`)**：签 18 个排序头 + Query + Body MD5 + Method + Path |
| **2. 极氪 ToC 网关（原生）** | `api-gw-toc.zeekrlife.com` | 无 | `authorization: Bearer <HS256_JWT>` | **SHA-1 (`APP-SIGN-SECRET-KEY`)**：`sha1("".join(sorted([x_ca_secret, x_ca_nonce, x_ca_timestamp])))` |
| **3. 极氪 ToC 网关（内嵌 H5）** | `api-gw-toc.zeekrlife.com` | 无 | `authorization: Bearer <HS256_JWT>`（部分公开接口无） | **SHA-1 (`H5-SIGN-SECRET-KEY`)**：同上，仅 `x_ca_key` / `x_ca_secret` 与 `app_code` 换为 H5 版 |
| **4. 行程/充电 H5 网关** | `snc-static.zeekrlife.com/svc/*` | 无 | `authorization: <裸JWT>` + `x-vehicle-identifier` | **HMAC-SHA256 (`v2.0`)** |
| **5. 浩瀚能源网关** | `gateway-prod.haohanpower.tech` | 无 | `authorization: Bearer <Token>` | 无请求签名，靠 `appid` / `channelid` / `sdkversion` / `devicecode` 标识 |
| **6. 车端近场协议** | BLE / Wi-Fi 局域网 | — | P-256 双向证书 / Secure Enclave | BLE: `iwallca` ECDH + AES-128-GCM；CarKey: Apple PassKit/SE；局域网: Thrift / WS / DLNA |

---

## 二、平面一：吉利 GRIC 车联网中台（`gric-z-api.geely.com` / `gric-api.geely.com`）

运行在 **Apache APISIX + 阿里云 WAF/ALB（`acw_tc`）** 之后，响应统一为 `application/json`（支持 Brotli `br` 压缩）。

### 2.1 GRIC v2.1 签名规范

参与签名的 18 个 Header（仅非空项，按小写头名 ASCII 升序；`accept`、`content-type`、`accept-encoding`、`user-agent` **不参与签名**）：

```text
accept-language, authorization, x-api-signature-nonce, x-api-signature-version (2.1),
x-app-id (GEELYCNCH001M0001), x-app-version, x-device-brand, x-device-id,
x-device-model, x-device-os-version, x-platform, x-sales-platform (ZEEKR),
x-tenant-id (ZEEKR), x-timestamp (13位ms), x-tsp-platform (如 5),
x-vehicle-brand (ZEEKR), x-vehicle-identifier (AES-128-CBC-PKCS5 加密 VIN 的 Base64),
x-vehicle-series (Base64 车型平台代号，如 DC1E-A3 -> REMxRS1BMw==)
```

待签名串（无尾随换行）：
```text
<按头名升序排列的 "name:value\n">
[<按 key 升序的 "k=v&k2=v2\n">]           # 仅存在 query 时
[<Base64(MD5(紧凑 JSON body bytes))\n>]  # 仅存在 body 时
<METHOD 大写>\n
<PATH>
```
`x-signature = Base64(HMAC-SHA256(SIGN_KEY, StringToSign))`

> [!IMPORTANT]
> **单会话轮换机制**：`POST gric-api.geely.com/ms-midground-user/api/v1.0/user/auth/refresh/token` 每次刷新会轮换一对新的 `accessToken` + `refreshToken` 并作废旧会话（旧端返回 `00A17`）。自动化场景强烈建议使用**副账号（主号共享车辆给副号）**。

---

### 2.2 实测验证的 GRIC 生产接口清单（共 18 个核心路由）

#### A. 账号与车辆元数据（`gric-api.geely.com` / `gric-z-api.geely.com`）
| Method | Host & Path | 请求参数 / Body | 响应 `data` 核心 Schema |
|---|---|---|---|
| `POST` | `gric-api.geely.com/ms-midground-user/api/v1.0/user/auth/refresh/token` | `{"refreshToken": "str"}`（无 `authorization` / `x-vehicle-identifier`） | `accessToken`, `refreshToken`, `accessExpiresTimestamp`, `refreshExpiresTimestamp` |
| `GET` | `gric-api.geely.com/ms-vehicle-core/api/v1.0/vehicle/favorite-vehicles` | Query: `?tspPlatform=5`（可不带 `x-vehicle-identifier`） | 车辆数组（29 字段）：`vin`, `plateNo`, `nickName`, `seriesCode`, `seriesName`, `modelCode`, `modelName`, `pno18`, `colorName`, `ownerFlag`, `defaultCarFlag`, `bleType`, `engineType`, `geea`, **`tspHost`**, `aiHost`, `webHost`, `tspPlatform`, `tspFramework`, `tenantId`, `brandCode`, `wheelPosition`, `extAttrs.loopInterval` |
| `GET` | `gric-z-api.geely.com/ms-vehicle-account/api/v1.0/vehicle-detail` | Query: `?os=...` | `vin`, `tboxId`, `displayVersion`, `iccid`, `msisdn`, `imsi` |
| `GET` | `gric-z-api.geely.com/ms-vehicle-capability-set/api/app/v1/vehicle/capability/available` | 无 | **72 个能力标志字典**（见 2.4 节） |
| `POST` | `gric-z-api.geely.com/ms-tsp-user-setting/api/v1.0/userVeh/setting/query` | `{}` | `setting[]`, `customSortBanner`, `customSortNotice`, `quickInstructions` |
| `POST` | `gric-z-api.geely.com/ms-app-online-center/api/v2.0/app/hb` | App 心跳载荷（88B） | `hbType`, `iotStatusList[]`, `remoteControlMsgList[]`, `qrvsVehicleStatusTs`, `rvsVehicleStatusTs` |

#### B. 车况、电量与充电管理
| Method | Path（Host: `gric-z-api.geely.com`） | 请求参数 | 响应 `data` 核心 Schema |
|---|---|---|---|
| `GET` | `/ms-vehicle-status/api/v2.0/vehicle/status/latest` | 无 | **10 大区块共 125+ 字段**（完整字段见 2.3 节） |
| `GET` | `/ms-charge-manage/api/v1.0/charge/getLatestSoc` | 无 | `{"soc": "str", "socTime": "str", "vin": "str"}` |
| `GET` | `/ms-charge-manage/api/v2.0/charge/getBookingCharge` | Query: `?groupNumber=...` | `{"priorityToSoc": "bool", "settings": [{"id", "sts", "startTime", "endTime"}]}` |

#### C. 远程控车与香氛
| Method | Path（Host: `gric-z-api.geely.com`） | 请求 Body | 响应 `data` 核心 Schema |
|---|---|---|---|
| `POST` | `/ms-remote-control/api/v1.0/remoteControl/control` | `{"command": "start\|stop", "serviceId": "ZAF\|RDL\|RDU\|RCS\|RWS\|RHL\|RSM\|...", "setting": {"serviceParameters": [{"key": "str", "value": "str"}]}}` | `{"sessionId": "str"}`（异步结果经 `app/hb` 或 `queryProcessResult` 回执） |
| `GET` | `/ms-app-bff/api/v1.0/remoteControl/queryVehicleFragrance` | 无 | `rcFragranceSetting`, `vehFragranceStatus`（3 字段）, `vehFragranceConfigList[]`（18 项） |

#### D. 数字钥匙（BLE 2.0 / Apple CarKey / CCC）、哨兵、分享与防盗
| Method | Path（Host: `gric-z-api.geely.com`） | 请求 Body / Query | 响应 `data` 核心 Schema |
|---|---|---|---|
| `POST` | `/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/get-ccc-key-list` | `{"deviceId": "str", "dkStatusList": ["str"], "signature": "str"}` | `{"cmacKeyCert": "str", "ownerKeyList": [object(15 keys)]}` |
| `POST` | `/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/key-list` | `{"deviceId": "str", "dkType": "int", "signature": "str", "temId": "str", "type": "int"}` | BLE/NFC/Fob/Watch 钥匙列表 |
| `POST` | `/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/sync-key-list` | 320B（含 `deviceId`, `signature`） | 同步 CEM 车端钥匙列表 |
| `GET` | `/sentinel-monitoring-service/api/v2.0/pic/list` | 无 | `{"encrypt": "bool", "pics": [object(5 keys)], "recordTime": "str"}`（海外网关 404 的 CN 专属哨兵服务） |
| `GET` | `/ms-tsp-user-vehicle/api/v1.0/vehicle-shares/owner/share-list` | Query: `?pageSize=...` | `{"current", "pageSize", "total", "pages", "data": [object(45 keys)]}` |
| `GET` | `/snc-remote-config/api/v1.0/remote/config/getUnlockStatus` | 无 | `{"unlockStatus": "int"}`（境外防盗状态） |

---

### 2.2b 2026-12-03 新增实测通过的 19 条只读路由

这 19 条来自公开仓库（`RexzeLu/zeekr_ha`、`Fryyyyy/zeekr_ev_api`、`shovelshit/LynkCoHelper`）的路由清单，
再用本仓库账号逐条探活确认，全部返回 `HTTP 200 / code=0`。复现脚本：`scripts/probe_endpoints.py`。

| Method | Path（Host: `gric-z-api.geely.com`） | 响应 `data` 实测形态 |
|---|---|---|
| `GET` | `/ms-vehicle-status/api/v1.0/vehicle/status/powerMode` | `{"powerMode":"0"}` |
| `GET` | `/ms-vehicle-status/api/v1.0/vehicle/status/qrvs` | `chargerState`, `chargeVoltage`, `chargeCurrent`, `chargeSpeed`, `chargePower`, `dcChargePowerLimitSts`, `updateTime` |
| `GET` | `/ms-vehicle-status/api/v1.0/vehicle/status/vtm` | `activeStatus`, `currentTemperature`, `vtmTsActive`, `vtmModel.setting[]` |
| `GET` | `/ms-vehicle-status/api/v1.0/vehicle/status/carFridge` | `activeStatus`, `currentTemperature`, `fridgeModel.setting[]` |
| `GET` | `/ms-vehicle-status/api/v2.0/vehicle/status/widget` | 精简版 `electricVehicleStatus` 等（桌面微件同源） |
| `GET` | `/ms-charge-manage/api/v1.0/charge/getChargingPlanNew` | `timerId`, `target`, `startTime`, `endTime`, `command`, `setting` |
| `GET` | `/ms-charge-manage/api/v1.0/charge/getLatestDischargeSoc` | `{"soc":"200","socTime":"...","vin":"..."}` |
| `GET` | `/ms-charge-manage/api/v1.0/charge/getLatestTravelPlanNew` | `timerId`, `scheduleList[]` |
| `GET` | `/ms-charge-manage/api/v1.0/charge/getBookingVtm` | 常为 `null`（未预约时） |
| `POST` | `/ms-charge-manage/api/v2.0/charge/getTravelPlan` | `[{"btId","name","sts","bookingType","cycleTimes":[...]}]`（GET 会返回 `method not allowed`） |
| `GET` | `/ms-remote-control/api/v1.0/remoteControl/queryAiClimate` | `"stop"`（字符串） |
| `GET` | `/ms-app-bff/api/v1.0/remoteControl/getSmartTemp` | 未设置时为 `null` |
| `GET` | `/ms-app-bff/api/v1.0/remoteControl/queryFridgeData` | 未开启时为 `null` |
| `POST` | `/ms-vehicle-trail/api/v1.0/journalLog/trip/listForPage` | `{"current","pageSize","total","pages","lastId","data"}`，body `{"current":1,"pageSize":10}` |
| `GET` | `/ms-app-message-center/api/v1.0/car/message/messageCount` | `{"alarmsTotal":0}` |
| `GET` | `/ms-iot-device/api/v1.0/iot/product/modelProductList` | `[{"productId","productName"}]`（灵动贴/安全舱/机械臂…） |
| `POST` | `/ms-vehicle-defence/api/v1.0/fence/page` | 围栏数组，body `{"pageNo":1,"pageSize":10}` |
| `POST` | `/ms-vehicle-guard/api/v1.0/sentinel/queryPhotoList` | `{"displayTime","photos":[],"reqId","vin"}` |
| `POST` | `/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/get-remaining-slot-quantity` | `{"remainingSlotQuantity":8}`，body `{"deviceId":"..."}` |

同批探测到的「存在但当前账号无权限 / 需额外参数」路由（保留备查，不要反复试）：

| Method | Path | 实测返回 |
|---|---|---|
| `GET` | `/ms-vehicle-account/api/v2.0/model/series/getAllModelYearStyle` | `HTTP 401 / 079001 此接口未被授权` |
| `GET` | `/ms-app-bff/api/1.0/permissions` | `HTTP 400 / 00A06 签名或参数校验失败`（需 `tspPlatform` 等参数） |
| `POST` | `/ms-app-bff/api/v1.0/certificate-center/getVehicleCertificate` | `HTTP 200 / code=1067B002`（需证书参数） |
| `GET` | `/sentinel-monitoring-service/api/v2.0/alarm/event/query` | `HTTP 400 / 56A02`（要求 GET 但需合法查询条件） |
| `POST` | `/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/key-status` | `HTTP 400 / 1000P001`（需 keyId 等参数） |

> 令牌过期时 `GricClient.request()` 会自动调用 `refresh/token` 换新并重试一次，成功后把新 token 写回 `.env`（`ZEEKR_ENV_FILE` 可覆盖路径）。

### 2.3 `GET /ms-vehicle-status/api/v2.0/vehicle/status/latest` 完整响应字段表（125+ 字段）

| 区块 | 字段数 | 全部实测字段名 |
|---|---:|---|
| **`electricVehicleStatus`** | 28 | `chargeLevel`（电量%）, `distanceToEmptyOnBatteryOnly`（纯电续航）, `chargeSts`, `chargerState`, `dcChargeSts`, `statusOfChargerConnection`, `chargeUAct`, `chargeIAct`, `dcChargeIAct`, `dcChargePileUAct`, `dcChargePileIAct`, `timeToFullyCharged`, `averPowerConsumption`, `chargeLidAcStatus`, `chargeLidDcAcStatus`, `chargingPileType`, `campingModeActive`, `disChargeConnectStatus`, `disChargeUAct`, `disChargeIAct`, `timeToTargetDisCharged`, `dcDcConnectStatus`, `hvBatteryPreHeatingActive`, `hvBatteryHTMStatus`, `hvBatteryOptimizeFlag`, `hvTempLevel`, `megaWattCharingStatus`, `megaWattCharingHint` |
| **`climateStatus`** | 32 | `activeStatus`, `preClimateActive`, `interiorTemp`, `currentTemperature`, `temperatureUpdateTime`, `airBlowerActive`, `defrost`, `climateOverHeatProActive`, `steerWhlHeatingSts`, `drvHeatLv`, `drvVentDetail`, `passHeatLv`, `passVentDetail`, `rlHeatLv`, `rlVentDetail`, `rrHeatLv`, `rrVentDetail`, `lrdHeatLv`, `lrdVentDetail`, `rrdHeatLv`, `rrdVentDetail`, `fragActive`, `fragNumber`, `fragItems`, `sunroofOpenStatus`, `curtainPos`, `sunCurtainRearPos`, `storageBoxStatus`, `winPosDriver`, `winPosPassenger`, `winPosDriverRear`, `winPosPassengerRear` |
| **`additionalMaintenanceStatus`** | 25 | `odometer`, `stateOfHealth`, `daysToService`, `distanceToService`, `brakeFluidLevelStatus`, `washerFluidLevelStatus`, `dkamModel`, `privacyMode`, `tracelessModeActive`, `tyreStatusDriver/Passenger/DriverRear/PassengerRear`, `tyreTempDriver/Passenger/DriverRear/PassengerRear`, `tyrePreWarningDriver/Passenger/DriverRear/PassengerRear`, `tyreTempWarningDriver/Passenger/DriverRear/PassengerRear` |
| **`drivingSafetyStatus`** | 14 | `centralLockingStatus`, `doorLockStatusDriver/Passenger/DriverRear/PassengerRear`, `doorOpenStatusDriver/Passenger/DriverRear/PassengerRear`, `trunkLockStatus`, `trunkOpenStatus`, `engineHoodOpenStatus`, `tankFlapStatus`, `electricParkBrakeStatus` |
| **`runningStatus`** | 10 | `avgSpeed`, `tripMeter1`, `tripMeter2`, `engineEnableRunning`, `engineCoolantLevelStatus`, `hiBeam`, `loBeam`, `hwl`, `trunIndrLe`, `trunIndrRi` |
| **`basic`** | 10 | `position`, `speed`, `distanceToEmpty`, `engineStatus`, `carMode`, `usageMode`, `parkComfortState`, `repairModeActive`, `strangerModeActive`, `vstdModeStatus` |
| **`pollutionStatus`** | 2 | `interiorPM25`, `interiorPM25Level` |
| **`drivingBehaviourStatus`** | 1 | `gearAutoStatus` |
| **`temStatus`** | 1 | `powerMode` |
| **`updateTime`** | 1 | 毫秒时间戳（`int`） |

---

### 2.4 车端 72 个能力码 & 静态 302 个 `GRIRemoteIOVService` 方法补充映射

实测 `vehicle/capability/available` 返回 72 项能力码（前缀：`C_`=控车、`S_`=安防、`T_`=钥匙/定位、`V_`=车辆特性）：
* **控车类 (`C_*`)**：`C_ZAF_1..6` / `C_ZAF_2_1..5` / `C_ZAF_5_1..6`（空调/座椅/方向盘/除霜）、`C_RFD_1..3`（香氛）、`C_RHL_1..2`（闪灯鸣笛）、`C_RWS_1`（车窗天窗）、`C_ZAD_1`（手套箱）、`C_ZAN_1`（电池预加热）、`C_ZAH_1`、`C_ZAM_1`、`C_ZAO_1`、`C_ZAZ_1`、`C_WUP_1`（唤醒）、`C_UFR_1`、`C_CJYQ_1`、`C_DGX_1`、`C_YJX_1`
* **安防类 (`S_*`)**：`S_RSM_2/4/6/51`（哨兵/警卫）、`S_ZAG_1`（访客模式）、`S_JWFD_1`（境外防盗）
* **钥匙/定位 (`T_*`)**：`T_DK_1`、`T_DKB_1..8`（蓝牙钥匙能力）、`T_DKC_1`（CCC/CarKey）、`T_RTK_1`、`T_TXDT_1`
* **车辆特性 (`V_*`)**：`V_RPA_3` / `V_RSPA_1` / `V_RAPA_1..2` / `V_RPP_1`（各类遥控/代客泊车）、`V_RCS_1/4_1/5`（充电）、`V_ZAJ_1`（冷暖箱）、`V_HWCCC_1`（华为 CarKey）、`V_ETC_1`、`V_RSM_6_1`、`V_RVS_5_7`、`V_DKB_4/5_1/5_2`、`V_DCDW_1`、`V_TJTY_1`、`V_ZAC_1`、`V_ZAR_1`、`V_ZKSD_1`

静态符号表补充的其余未触发 GRIC 业务域（共 302 个方法）：
* **哨兵实时看车（VolcEngineRTC）**：`alarmRequestLaunchLive`, `alarmQequestLaunchToken`, `getRTCInfo`, `alarmQueryEventList`, `alarmQueryAIEventList/Detail`, `alarmQueryCampList`, `alarmQueryVideoList`, `alarmDownloadFile`, `alarmQueryDownloadFileResult`, `parkSpaceQueryList`, `parkSpaceEnhancePic`
* **数字钥匙全生命周期**：`createAppCertificate`, `getAppCertificate`, `createBleKey`, `authBLEKeyAPI`, `getKeyInfo`, `getPhoneCoef`, `syncDeviceIRK`, `getCalibrationGears/set/reset`, `carkey*`（11 个 Apple CarKey 接口）, `createOwnerNFCKey/write/unlock`, `transCard*`（交通卡钥匙 6 接口）, `createOwnerFobKey/activate`, `createOwnerWatchBleKey`, `gri10*`/`gri15*`（老代 BLE 兼容）
* **人脸 / 围栏 / 场景 / IoT / 卫星 / 制氧机 / 流量**：`faceQueryStatus/PubKey/regist/delete/wakeup`、`createFence/query/update/delete/enable`、`getScene*/saveScenario/shareScene`、`getIOTDeviceList/sendIOTControlCmd`、`satellite*/satellite20*`、`queryOxgenSupply/setOxygenSupply`（`ZBB` 制氧机）、`queryFlow/queryUsageInfo/queryZebraFlow`、`otaReplaceFlymeNotice/Signed`

---

## 三、平面二：极氪 ToC 业务网关（`api-gw-toc.zeekrlife.com`）

基于阿里云 mPaaS 网关，涵盖**社区 BBS、用户中心、FOTA 升级、积分权益、消息推送、配置中心、日志告警**。

### 3.1 `x_ca_sign` 签名规范（已实测 100% 验签通过）

```python
x_ca_sign = hashlib.sha1(
    "".join(sorted([x_ca_secret, x_ca_nonce, x_ca_timestamp])).encode("utf-8")
).hexdigest()
```
* **原生 App 接口**：`app_code: toc_ios_zeekrapp`、`x_ca_key: APP-SIGN-SECRET-KEY`、`authorization: Bearer <HS256_JWT>`
* **内嵌 H5 接口**：`app_code: toc_h5_web_zeekrapp`（或空）、`x_ca_key: H5-SIGN-SECRET-KEY`

### 3.2 实测 ToC 接口全景（按微服务前缀归类）

#### 1. 社区 BBS & IM（`/zeekrlife-bbs-theme/*`）
| Method | Path | 说明 / 关键 Schema |
|---|---|---|
| `POST` | `/zeekrlife-bbs-theme/v1/invitation/submitInvitationReturnData` | **发布动态**：`{"content", "invitationType": 1, "backgroundUrl", "localLongitude", "localLatitude", "imgItemList": [], "topicIds": []}` |
| `POST` | `/zeekrlife-bbs-theme/v1/invitation/deleteInvitation` | **删除帖子** |
| `POST` | `/zeekrlife-bbs-theme/v1/invitation/pub/recommend` | 帖子详情页相关推荐 |
| `POST` | `/zeekrlife-bbs-theme/v1/discovery/pub/list/activitySessionListWithRecommendationsV2` | 广场活动流（H5 签）：`activityAddrSessionDTOS[]`, `recommendActivityAddrSessionDTOS[]` |
| `POST` | `/zeekrlife-bbs-theme/toc/v1/carClub/pub/listWithCache` | 车友会/车圈列表（H5 签） |
| `POST` | `/zeekrlife-bbs-theme/pub/dict/carModels` | 社区车型字典（H5 签，11 款车） |
| `GET` | `/zeekrlife-bbs-theme/v1/specialproject/pub/carbuying/list?pageNo&pageSize` | 购车专题列表 |
| `POST` | `/zeekrlife-bbs-theme/toc/v1/srv/card/list` | 服务页卡片列表 |
| `GET` | `/zeekrlife-bbs-theme/v1/im/friend/toc/open/friendApplyCheck` | 好友申请按钮状态 |
| `POST` | `/zeekrlife-bbs-theme/v1/im/addressBook/listNoGrouping` | 通讯录（`friendList`, `ownerGroupList`, `otherGroupList`） |
| `POST` | `/zeekrlife-bbs-theme/v1/im/chatList/hxChatList` | 会话列表 |
| `POST` | `/zeekrlife-bbs-theme/v1/im/zeekrButler/pub/queryCardList` | 极氪管家卡片 |

#### 2. 车机 FOTA 升级（`/zeekr-ud-ota/*`）— 注意挂在 ToC 网关而非 GRIC
| Method | Path | 请求 Body | 响应 `data` 核心字段 |
|---|---|---|---|
| `POST` | `/zeekr-ud-ota/toc/v1/fota/query` | `{"language": int, "encryptedVin": str, "modelCode": str}` | `vin`, `modelCode`, `statusCode`, `reasonCode`, `title`, `content`, `installationOrderId`, `assignmentId`, `currentVersion.displayVersion`, `totalInstallationTime`, `popupConfirm` |
| `POST` | `/zeekr-ud-ota/v1/fota/config/nightInstall/get` | 120B | `id`, `vin`, `tag`, `name`, `status`, `activeStatus`, `changeTime`（夜间自动升级配置） |

#### 3. 用户、积分、任务、订单与认证
| Method | Path | 说明 / 核心字段 |
|---|---|---|
| `GET` | `/zeekrlife-app-user/v1/user/info/query` | 用户完整档案（`userInfoDTO` 19 字段、`carOwnerRoleList`、`seriesPicUrlList`） |
| `GET` | `/zeekrlife-app-user/v2/user/info/homePageUserInfo` | 主页用户信息（昵称/头像/车主角色） |
| `POST` | `/zeekrlife-app-user/v1/identity/toc/account/info` | 账号身份摘要 |
| `GET` | `/zeekrlife-app-user/v2/pub/appLatestVersion?appSource&appType&appVersion` | App 版本检查与强制更新标志 |
| `POST` | `/zeekrlife-app-user/toc/v1/pub/appResourceVersion` | 离线资源包版本检查 |
| `POST` | `/zeekrlife-app-user/v1/user/privacyClause/isAccept` | 隐私协议签署检查 |
| `POST` | `/zeekrlife-mp-account/v1/account/toc/queryOnLineDevice` | 在线登录设备查询 |
| `GET` | `/zeekrlife-duc/toc/checkUserPhone` | 手机号状态检查 |
| `POST` | `/zeekrlife-mp-sconfig/toc/v1/userInfo/home` | 「我的」首页汇总：`integralLeft`（极分）, `zeekr`（极值）, `medalCount`, `signStatus`, `signInNumber`（连签天数）, `cerNum` |
| `GET` | `/zeekrlife-mp-integral/v3/integral/userPage` | 极分明细与每日任务列表（H5 签） |
| `POST` | `/zeekrlife-mp-integral/toc/v1/carWelfare/getRecordMsg` | 车主福利记录（H5 签） |
| `POST` | `/zeekrlife-mp-integral/v1/couponRecord/isUnRead` | 卡包未读红点 |
| `POST` | `/zeekrlife-mp-car/toc/v1/auth1st/getStatus` | 车主首任认证状态（`carVin`, `isCarOwner`, `carTerm`，H5 签） |
| `POST` | `/zeekrlife-mp-mkt/toc/v1/taskTemplate/taskShowList` | 营销任务列表（H5 签） |
| `POST` | `/zeekrlife-mp-mkt/toc/v1/inviteRelation/vipBenefit` | 邀请权益检查（H5 签） |
| `GET` | `/zeekrlife-config-order/v1/order/toc/ifShow?accountId` | 购车订单入口展示判断 |
| `POST` | `/zeekrlife-mp-sic/toc/v1/skin/getOwnerWear` | 车主装扮/皮肤 |

#### 4. 消息、搜索、知识库、页面配置与日志
| Method | Path | 说明 |
|---|---|---|
| `POST` | `/zeekrlife-mp-mps/v4/user/msg/upgrade/boxList` | 消息盒子分类列表（6 类） |
| `POST` | `/zeekrlife-mp-mps/v1/jpush/bindReg` | 极光推送 RegistrationID 绑定 |
| `GET` | `/zeekrlife-dod-search/v1/open/search/shading` / `v2/...` | 顶部搜索框底纹热词 |
| `GET` | `/zeekrlife-dod-kbs/open/kbs/guess/ask?pageSize` | 客服/用车猜你想问 |
| `POST` | `/zeekrlife-dod-kbs/open/kbs/list` | 知识库问答分页列表 |
| `POST` | `/zeekrlife-mp-bnr/open/toc/v2/menu/get/vehicle` | 爱车页动态菜单配置（10 项） |
| `POST` | `/zeekrlife-mp-bnr/open/v1/container/page` / `feign/v1/container/get` / `toc/v1/lowPage/open/getView` | 运营位/低代码页面容器配置 |
| `POST` | `/zeekr-configboss/toc/configboss/dict/public/list` | 全局公共字典（77 项） |
| `POST` | `/zeekrlife-mp-alarm/open/v1/app/getGreyScreenConfig` | 置灰模式开关配置 |
| `POST` | `/zeekrlife-mp-alarm/toc/v1/app/sys/pub/patch` | 热修复补丁检查 |
| `POST` | `/zeekrlife-mp-alarm/open/v1/app/bizlog/add` | 通用业务日志上报（26 次命中） |
| `POST` | `/zeekrlife-mp-alarm/open/v1/toc/app/bizlog/unity3d/addV2` | 3D 车模渲染日志（**无鉴权**，单次巡检命中 **66 次**） |

---

## 四、平面三 & 四：行程/充电 H5 网关 与 浩瀚能源充电网

### 4.1 行程统计与充电记录 H5 微服务（`snc-static.zeekrlife.com`）
页面容器为内嵌 H5（`/minapp/wap/trip/home`、`/minapp/wap/charge/index`），后端 API 挂载在 `/svc/` 前缀下，使用 **`GRIC-sig-v2.0` + 裸 JWT + `x-vehicle-identifier`**：

| Method | Path | 请求 Body | 响应 `data` 核心字段 |
|---|---|---|---|
| `POST` | `/svc/journey-statistics-service/api/v2.0/h5/mileageBaseInfo` | `{"vin": "str", "accountId": "str"}` | `mileage`, `monthTotalMileage`, `monthElectricityConsumed`, `monthAvgEc`, `monthDynamicAvgEc`, `existingMonth[]`, `yesterdayDisplay`, `allowRecordMark`, `powerType`, `avgFuelConsumption`（兼容混动/增程） |
| `POST` | `/svc/ms-charge-manage/api/v2.0/charge/log/queryGroupMouth` | 52B | 按月分组的充电历史记录 |

### 4.2 浩瀚能源充电生态（`*.haohanpower.tech` + `api-gw-toc` 充电地图协作）

充电地图由 **ToC 网关（列表/气泡） + 浩瀚能源网关（电站详情/实时空枪/逐枪列表）** 双层协作完成：

#### A. ToC 侧充电地图接口（`api-gw-toc.zeekrlife.com`，`APP-SIGN-SECRET-KEY` + `Bearer JWT`）
| Method | Path | 请求 Body 核心字段 | 响应摘要 |
|---|---|---|---|
| `POST` | `/zeekrlife-bbs-theme/v1/discovery/pub/chargeMap/V4/station/list` | `{"condition": {"sortType": 2, "currentLat/Lng", "centerLat/Lng", "topRightLat/Lng", "bottomLeftLat/Lng", "scopeOption": 1, "searchConditionList": []}, "current": 1, "size": 20}` | 附近充电站分页列表（站名、距离、品牌、价格、空枪） |
| `POST` | `/zeekrlife-bbs-theme/v1/discovery/pub/bubble/charge/getListV2` | `{"currentLat/Lng", "centerLat/Lng", "upperRightCornerLat/Lng", "bizType": 3, "mapZoomRatio": 500}` | 地图视野内充电站气泡数组（单次可返 500–700 站） |
| `POST` | `/zeekrlife-bbs-theme/v1/discovery/v2/pub/chargeMap/functionSetting` | `{}` | 充电地图功能/筛选配置（6 项） |
| `POST` | `/zeekrlife-bbs-theme/v1/discovery/pub/chargeMap/V4/user/features` | `{"type": 1, "provinceCode", "cityCode"}` | 用户充电权益特性 |
| `POST` | `/zeekrlife-bbs-theme/v1/discovery/order/charge/orderDetail` | `{}` | 当前进行中的充电订单 |

#### B. 浩瀚能源电站详情与实时空枪（`gateway-prod.haohanpower.tech`）
无请求签名，鉴权使用 `Authorization: Bearer <Token>` + 固定 SDK 头（`appid: 11001`, `channelid: 100000001`, `sourcecode: 1`, `sdkversion: 2.0.8.9`, `devicetype: IOS`, `version: 5.1.1`, `xpatternsize: 63`, `datatheme: light`, `appuser`, `devicecode`, `requestid`）：
* `POST /haohan-charge/find/station/detail`（`{"stationId": "str"}`）：站名、地址、营业时间、分时电价、总价、评分
* `POST /haohan-charge/find/station/dynamic`（`{"stationId": "str"}`）：实时快充空闲 `ableDcCount/dcCount`、慢充 `ableAcCount/acCount`、功率范围 `powerRangeStr`、评价标签
* `POST /haohan-charge/find/station/connector/page/V2`（`{"condition": {"stationId": "str"}, "current": 1, "size": 20}`）：逐枪分页列表（每把枪状态、功率、编号、地锁）
* `POST /haohan-charge/autoCharge/station/index/icon`（`{"currentLat", "currentLng"}`）：即插即充入口图标
* `POST /haohan-base-front/app/config` & `/haohan-base-front/user/global/config` & `/haohan-charge/common/param/query`：充电配置与占位费参数
* `WSS  https://haohan-socket-prod.haohanpower.tech/socket.io/?EIO=...&token=...&transport=websocket`：充电实时 Socket.IO 推送
* `POST https://hh-wd-prod.haohanpower.tech/common-business/haohan/api/haohan-base-front/member/queryMemberIdentityCard` & `superMemberConfig`：浩瀚超级会员配置

### 4.3 服务网点、社区深度、个人中心深度与极物商城补充接口
* **服务网点（极氪家）**：`POST api-gw-toc.zeekrlife.com/zeekrlife-mp-integral/v1/shops/pub/queryShops`（`{"city", "latitude", "longitude", "sortType", "pageNo", "pageSize"}`）
* **社区深度**：`GET /zeekrlife-bbs-theme/v1/invitation/pub/detail?id=...`（帖子详情）、`GET /zeekrlife-bbs-theme/v1/comment/pub/list?moduleId&moduleType=1&pageNo&pageSize`（评论列表）、`GET /zeekrlife-bbs-theme/v1/topic/pub/list?pageNo&pageSize`（热门话题）、`GET /zeekrlife-bbs-theme/v1/bbsUser/pub/user?accountId=...`
* **个人中心深度（H5 签）**：`POST /zeekrlife-mp-val/toc/v1/zgreen/center`（Z-Green 减排成就与榜单）、`POST /zeekrlife-mp-val/v1/carEnergy/getUncollectedBallsPageNew`（待收能量球）、`POST /zeekrlife-mp-integral/toc/v1/zlevelWelfare/listDefMsg`（极值等级权益）、`POST /zeekrlife-mp-integral/v1/zeekr/zeekrTaskList`（极值成长任务）、`POST /zeekrlife-mp-sic/v1/feign/signincalendar/festival`（签到日历）
* **极物商城第 5 独立网关（`zkmall-apigw.halvie.com`）**：采用阿里云 API Gateway `x-ca-key` / `x-ca-signature` / `x-ca-signature-headers` 签名，核心接口含 `GET /pub/v7/index/getAppIndexInfo?type=...`、`POST /pub/v2/index/getWaterFallPagingInfo`、`POST /pub/v1/sts/credentials`；前端 H5 域为 `zeekrlife-halvie-mall-uni-h5.halvie.com` 与 `activity-h5.zeekrlife.com`

---

## 五、平面五 & 六：车端近场协议与外围基础设施

### 5.1 车端 4 套非 HTTP 直连协议（静态框架还原）
1. **BLE 数字钥匙（`ZLSVCarConnection` + `TspEdgeSecuritySDK` + `iwallca`）**：CoreBluetooth 双角色保活（`bluetooth-central` + `bluetooth-peripheral`），兼容 1.0/1.5/2.0，与 `openzeekr` 的 `iwallca` PKI 同源。
2. **Apple Wallet CarKey（`GRICarKeySDK`）**：系统 `CarKey.framework` + `PassKit.framework`，暴露 22 项标准 RKE 指令 + 9 项 OEM 扩展（空悬/电动门/换气/迎宾/离车）+ CarKey 通道 RPA 遥控泊车。
3. **车内多排控制 Apache Thrift RPC（`ZLVehicleThrift` + `ZKRemoteControl`）**：`AideServiceClient`（`ping`/`post`/`apost`），支撑 4/6/7 座座椅/腿托/按摩控制。
4. **灯光秀 WebSocket（`ZeekrLightShow3`） & DLP 大灯投屏（`ZLSVPoScreenCast`）**：直连车机 IP WebSocket 控灯光秀；SSDP/DLNA + 本地 `GCDWebServer` 投射手机视频到智能投影大灯。

### 5.2 基础设施域名清单
* **推送**：`jpc.zeekrlife.com/v3/report`（HTTPS）+ `jpt.zeekrlife.com:3000`（TCP）
* **即时通讯**：`im-web.zeekrlife.com/lbs/conf.jsp` + `im.zeekrlife.com`（网易云信 NIM）
* **风控反作弊**：`yidun-api.zeekrlife.com/v4/c`（网易易盾）
* **埋点与日志**：`touchpoint-api.zeekrlife.com/sa?project=zeekrc`（神策）+ `gl-log-fusion.cn-hangzhou.log.aliyuncs.com/logstores/log-fusion-zeekr/shards/lb`（阿里云 SLS）
* **静态与证书**：`zeekrlife-oss.zeekrlife.com`（含 `/app/zeekr/cert/zeekrlife.com.cer` 与 17 款车 Laya3D 离线包）、`ud-static-0..9.zeekrlife.com`

---

## 六、附录：静态发现的 16 款车型平台码与 41 项车型功能开关

* **车型代号映射（`vehicle_functions.json`）**：`1=DC1E`（001老）, `2=EF1E`（009）, `3=BX1E`（X）, `4=CS1E`（007）, `5=DC1EA2`（24/25/26款001）, `6=DC1EFR`（001FR）, `7=EF1E4S`（009光辉）, `8=EF1EA1`（新款009）, `9=CM2E`（MIX）, `10=CX1E`（7X）, `11=EX1E`, `12=CC1E`（007GT）, `13=EX1H`（9X）, `14=DX1H`（8X）, `15=BX1EA2`, `16=DX1E`
* **客户端功能开关码（41 项）**：`bleAuthorityStart`, `remoteAuthorityStart`, `loop2ChargingStatus`, `li_iron_chargeLimit`, `directChangeFragLevel`, `climate_order_supportZAF`, `faceRecognition`, `familyAccount`, `storageBox`, `parkComfortMode`, `homeThrift`, `homeLightShow`, `homeFridge`, `homeSentry`, `homeSentryVideo`, `sentrySound`, `homeTrackMode`, `homeFunctionMall`, `homeHealthWatch`, `homeHood`, `slidingDoor`, `oppositeDoor`, `sunShade`, `vistorModel`, `openRpaFunction`, `openRspaFunction`, `dkCardeKey`, `dkFobKey`, `dkWactchKey`, `dkBleWatchKey`, `dkSelfCalibration`, `dkWalkAwayLockAlter`, `dkApproachUnlock`, `dkRemoteApproachUnlock`, `dkRemoteWalkAwayLock`, `dkdUnlockLocDis`, `dkHFBLEDividedParseLockSwitch`, `fobConnectedAccount`, `vehicleShareStatus`, `functionManage`, `default`
