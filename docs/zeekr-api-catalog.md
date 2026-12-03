# 极氪全量接口目录（总索引）

> 本文是三份清单的总索引与车联网侧明细；ToC 的 1073 条见 `zeekr-toc-rpc-catalog.md` / `.csv`。
> 采集 2026-12-03。只描述路径、方法与语义，不含任何凭据。

## 一、五个平面

| 平面 | 入口 | 接口规模 | 签名 | 明细文件 |
|---|---|---:|---|---|
| 车联网 GRIC v2.1 | `gric-z-api.geely.com` / `gric-api.geely.com` | 37 条实测 + 302 个静态方法名 | HMAC-SHA256（`x-signature`） | 本文第二节 |
| 业务网关 ToC | `api-gw-toc.zeekrlife.com` | 1073 条 / 34 微服务 | `x_ca_sign`（SHA-1） | `zeekr-toc-rpc-catalog.md` |
| 行程与充电 H5 | `snc-static.zeekrlife.com` | 2 条核心 | v2.0 | 本文第三节 |
| 浩瀚能源 | `gateway-prod.haohanpower.tech` | 6 条 | Bearer + appUser | 本文第四节 |
| 车端近场 | BLE / Wi-Fi / RTC | 4 套协议、静态方法名 | 车端 | 本文第五节 |

## 二、车联网 GRIC

### 2.1 账号与车辆元数据

| 方法 | 路径 | 关键参数 | 返回要点 |
|---|---|---|---|
| POST | `/ms-midground-user/api/v1.0/user/auth/refresh/token` | `{"refreshToken"}` | `accessToken`、`refreshToken`、两个过期时间戳 |
| GET | `/ms-vehicle-core/api/v1.0/vehicle/favorite-vehicles` | `?tspPlatform=5` | 29 字段：`vin`、`seriesCode`、`tspHost`、`bleType`、`ownerFlag` 等 |
| GET | `/ms-vehicle-account/api/v1.0/vehicle-detail` | `?os=2` | `tboxId`、`iccid`、`msisdn`、`displayVersion` |
| GET | `/ms-vehicle-capability-set/api/app/v1/vehicle/capability/available` | — | 72 个能力码 `C_*`/`S_*`/`T_*`/`V_*` |
| POST | `/ms-tsp-user-setting/api/v1.0/userVeh/setting/query` | `{}` | 快捷入口配置 |
| POST | `/ms-app-online-center/api/v2.0/app/hb` | 心跳载荷 | `iotStatusList`、`remoteControlMsgList`（控车异步回执） |

### 2.2 车况与充电

| 方法 | 路径 | 关键参数 | 返回要点 |
|---|---|---|---|
| GET | `/ms-vehicle-status/api/v2.0/vehicle/status/latest` | — | 10 区块 125+ 字段（电车状态、空调、胎压、门窗、里程） |
| GET | `/ms-vehicle-status/api/v1.0/vehicle/status/powerMode` | — | `{"powerMode"}` |
| GET | `/ms-vehicle-status/api/v1.0/vehicle/status/qrvs` | — | 快充实时电压/电流/功率、`dcChargePowerLimitSts` |
| GET | `/ms-vehicle-status/api/v1.0/vehicle/status/vtm` | — | 热管理/预空调状态与设定 |
| GET | `/ms-vehicle-status/api/v1.0/vehicle/status/carFridge` | — | 冰箱状态与分区设定 |
| GET | `/ms-vehicle-status/api/v2.0/vehicle/status/widget` | — | 桌面微件用精简状态 |
| GET | `/ms-charge-manage/api/v1.0/charge/getLatestSoc` | — | `soc`、`socTime` |
| GET | `/ms-charge-manage/api/v1.0/charge/getLatestDischargeSoc` | — | 对外放电 SOC |
| GET | `/ms-charge-manage/api/v2.0/charge/getBookingCharge` | `?groupNumber` | 预约充电分组 |
| GET | `/ms-charge-manage/api/v1.0/charge/getChargingPlanNew` | — | `timerId`、`target`、`startTime`/`endTime` |
| GET | `/ms-charge-manage/api/v1.0/charge/getLatestTravelPlanNew` | — | 最近出发计划 |
| GET | `/ms-charge-manage/api/v1.0/charge/getBookingVtm` | — | 预约预热记录（常为 null） |
| POST | `/ms-charge-manage/api/v2.0/charge/getTravelPlan` | `{}` | 出发计划列表，含 `cycleTimes[]` 逐日时刻 |
| POST | `/ms-charge-manage/api/v2.0/charge/log/queryGroupMouth` | 分组/月份 | 月度充电记录 |
| POST | `/journey-statistics-service/api/v2.0/h5/mileageBaseInfo` | `{"vin","accountId"}` | 行程里程基数 |

### 2.3 控车与座舱

| 方法 | 路径 | 关键参数 | 返回要点 |
|---|---|---|---|
| POST | `/ms-remote-control/api/v1.0/remoteControl/control` | `{"command","serviceId","setting.serviceParameters[]"}` | `{"sessionId"}`，结果走心跳回执 |
| GET | `/ms-app-bff/api/v1.0/remoteControl/queryVehicleFragrance` | — | 香氛状态与 18 项配置 |
| GET | `/ms-remote-control/api/v1.0/remoteControl/queryAiClimate` | — | AI 空调当前指令（字符串） |
| GET | `/ms-app-bff/api/v1.0/remoteControl/getSmartTemp` | — | 智能温度设定（未设置为 null） |
| GET | `/ms-app-bff/api/v1.0/remoteControl/queryFridgeData` | — | 冰箱数据 |

### 2.4 数字钥匙

| 方法 | 路径 | 关键参数 | 返回要点 |
|---|---|---|---|
| POST | `/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/get-ccc-key-list` | `{"deviceId","dkStatusList","signature"}` | `cmacKeyCert` + `ownerKeyList` |
| POST | `/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/key-list` | `{"deviceId","dkType","signature","temId","type"}` | BLE/NFC/Fob/Watch 钥匙列表 |
| POST | `/ms-tsp-dkbs-geely/api/v1.0/app/digital-key-center/get-remaining-slot-quantity` | `{"deviceId"}` | `{"remainingSlotQuantity"}` |
| POST | `/ms-tsp-dkbs-geely/api/v2.0/app/digital-key-center/sync-key-list` | 320B 载荷 | 同步 CEM 车端钥匙 |

同族还有 30 余条未逐一实测：`create-owner-nfc-key`、`write-owner-nfc-key`、`unlock-owner-nfc-key`、`create-owner-fob-key`、`activate-owner-fob-key`、`auth-blu-key`、`create-blu-key`、`update-blu-key`、`reset-blu-key`、`pairing-code`、`phonecoef`、`bind-ccc-id`、`unbind-ccc-id`、`destroy-ccc-key`、`unpair-ccc-key`、`ccc-set-switch-of-approach-unlock`、`ccc-set-switch-of-walk-away-lock`、`loop-ccc-report-status`、`loop-key-status`、`key-status`、`key-info`、`remove-one-key`、`share-key`、`create-share-key`、`get-bind-user-list`、`key-linked-share-account`、`get-calibration-gears`、`set-calibration-gear`、`reset-calibration-gears`、`upload-mobile-brand`、`repush-key-to-vehicle`。

### 2.5 安防、哨兵、分享

| 方法 | 路径 | 关键参数 | 返回要点 |
|---|---|---|---|
| GET | `/sentinel-monitoring-service/api/v2.0/pic/list` | — | 哨兵图片列表（CN 专属） |
| POST | `/ms-vehicle-guard/api/v1.0/sentinel/queryPhotoList` | `{}` | `photos[]`、`reqId`、`vin` |
| GET | `/ms-tsp-user-vehicle/api/v1.0/vehicle-shares/owner/share-list` | `?pageSize` | 45 字段的分享记录 |
| GET | `/snc-remote-config/api/v1.0/remote/config/getUnlockStatus` | — | 境外防盗解锁状态 |
| POST | `/ms-vehicle-defence/api/v1.0/fence/page` | `{"pageNo","pageSize"}` | 电子围栏列表 |

围栏同族：`fence/create`、`fence/update`、`fence/delete`、`fence/enable`。

### 2.6 日志与其它

| 方法 | 路径 | 关键参数 | 返回要点 |
|---|---|---|---|
| POST | `/ms-vehicle-trail/api/v1.0/journalLog/trip/listForPage` | `{"current","pageSize"}` | 行车日志分页 |
| GET | `/ms-app-message-center/api/v1.0/car/message/messageCount` | — | `{"alarmsTotal"}` |
| GET | `/ms-iot-device/api/v1.0/iot/product/modelProductList` | — | IoT 配件目录（灵动贴/安全舱/机械臂） |

### 2.7 静态符号表里的 302 个方法（只有名字，未验证路径）

按业务域归类，可作为后续探测的候选：

| 域 | 方法名 |
|---|---|
| 哨兵实时看车（RTC） | `alarmRequestLaunchLive`、`alarmQequestLaunchToken`、`getRTCInfo`、`alarmQueryEventList`、`alarmQueryAIEventList`、`alarmQueryCampList`、`alarmQueryVideoList`、`alarmDownloadFile`、`parkSpaceQueryList` |
| 数字钥匙全生命周期 | 见 2.4 同族清单，另含 `carkey*` 11 个 Apple CarKey 接口、`transCard*` 6 个交通卡接口 |
| 人脸 | `faceQueryStatus`、`faceQueryPubKey`、`faceRegist`、`faceDelete`、`faceWakeup` |
| 电子围栏 | `createFence`、`queryFence`、`updateFence`、`deleteFence`、`enableFence` |
| 场景编排 | `getSceneList`、`saveScenario`、`shareScene`、`getSceneDetail` |
| IoT 控制 | `getIOTDeviceList`、`sendIOTControlCmd` |
| 卫星通信 | `satellite*`、`satellite20*` |
| 制氧机 | `queryOxgenSupply`、`setOxygenSupply` |
| 流量 | `queryFlow`、`queryUsageInfo`、`queryZebraFlow` |
| OTA | `otaReplaceFlymeNotice`、`otaSigned` |

## 三、行程与充电 H5（SNC）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/svc/.../mileageBaseInfo` | 行程里程（实际走 GRIC v2.1 通道） |
| GET | `/svc/...` | 充电记录 H5 微服务，`snc-static.zeekrlife.com`，签名版本 2.0 |

## 四、浩瀚能源（充电生态）

| 方法 | 路径 | 关键参数 | 返回要点 |
|---|---|---|---|
| POST | `/haohan-base-front/app/config` | `{}` | 充电地图 App 配置 |
| POST | `/haohan-base-front/user/global/config` | `{}` | 用户级全局配置 |
| POST | `/haohan-charge/common/param/query` | `{}` | 充电参数（费率、协议版本） |
| POST | `/haohan-charge/find/station/detail` | `{"stationId"}` | 电站详情、电价、营业时间 |
| POST | `/haohan-charge/find/station/dynamic` | `{"stationId"}` | 实时快/慢充空枪与功率 |
| POST | `/haohan-charge/find/station/connector/page/V2` | `{"stationId","current","size"}` | 逐枪明细 |

另在 ToC 侧还有 8 条充电地图接口（`chargeMap/V4/station/list`、`bubble/charge/getListV2`、`functionSetting` 等），见 ToC 清单。

## 五、车端近场协议

| 协议 | 承载 | 用途 |
|---|---|---|
| BLE 数字钥匙（iWall SecuritySuite） | `CoreBluetooth` + `SecuritySuite` | 无网解锁、迎宾、离车落锁 |
| Apple CarKey（CCC） | `carkey.session` entitlement + `GRICarKeySDK` | Wallet 发卡，UWB/NFC 无感 |
| 车机 Wi-Fi 直连 | `HotspotConfiguration` + `GRIVehicleWifiMediaBizZeekr` | 哨兵视频/相册快传 |
| 近场投屏 | `ZLSVPoScreenCast` + `ZLSVCarConnection` | 手机投屏到车机 |

## 六、探活结果（2026-12-03）

五轮探活共 611 条，全部按 2.5 次/秒：

| 轮次 | 范围 | 条数 | 成功 | 说明 |
|---|---|---:|---:|---|
| 第一轮 | GET（排除写动词、路径变量、test） | 223 | 119 | 只带 Token 即可取数 |
| 第二轮 | POST 且末段为读动词（get/query/list/page/detail…），空 body | 263 | 113 | 88 条返回非空数据 |
| 第三轮 | POST 末段为读名词（boxList/boxDetail/userList/rank/features…），空 body | 29 | 19 | 人工挑选，避开 OTA/支付类 |
| 第四轮 | POST 末段以 List/Page/Detail/Info/Calendar/Order 等读名词结尾，逐个过否定词过滤 | 57 | 28 | 含首页聚合、勋章、门店坐标、IM 好友 |
| 第五轮 | POST 读名词第二批（storeNearest2/shop/banner/highlights/entrance/qrcode…） | 39 | 19 | 含门店、特殊专题、推荐码、年度活动 |
| 第六轮 | 对 114 条"缺参"接口灌通用参数重试 | 114 | 12 | 门店卡片、关注列表、订阅日历、订单列表等 |
| 第七轮 | 用真实 id 链式调用（帖子 id、消息盒子 id） | 2 | 1 | 消息盒子详情 v1/v3 打通 |
| 合计 | | 611 | **311** | 可用接口从 39 条扩到 311 条 |

失败分布：

| 结果 | 条数 | 含义 |
|---|---:|---|
| HTTP 400 | 61 | 缺必填参数，Spring 直接回 400 页 |
| HTTP 404 | 25 | 路径已下线（`/actuator/health`、`preSale/modelList` 等） |
| `000005` / `99999` / `1005` / `500006` | 76 | **缺参**，但后端返回了中文提示，能直接读出字段名 |
| `999999` / `500` | 45 | 服务异常或需特定上下文 |

**114 条接口的必填参数被后端自己"说"了出来**，例如：

| 接口 | 后端返回 |
|---|---|
| `GET /v1/discovery/pub/card/getShopListV2` | 纬度不能为空, 城市编码不能为空, 经度不能为空, 城市名称不能为空 |
| `POST /v1/comment/pub/list` | 模块资源id不能为空, 模块类型不能为空 |
| `GET /v1/bbsUser/pub/globalSearch` | 搜索类型不能为空 |
| `GET /v1/user/consignAddress/query` | 收货地址id不能为空 |
| `POST /v1/activity/pub/getSignCodeList` | 活动id不能为空, 链接不能为空 |
| `GET /v1/platform/openId/query` | 授权code, 授权平台不能为空 |
| `POST /v1/user/msg/box/detail` | 消息盒子id不能为空, 用户id不能为空 |
| `POST /v1/discovery/pub/chargeMap/V2/user/features` | 市编码不能为空, 省编码不能为空 |
| `POST /v1/redenvelope/whitelist` | 手机号码不能为空, 用户ID不能为空 |
| `POST /toc/v1/appEvaluate/record` | 评价点击类型不能为空 |
| `POST /v2/subscribe/selectCepAppointmentTimeInterval` | 经销商代码不能为空, 预约日期不能为空 |
| `POST /v1/logistics/logisticList` | bizOrderId 不能为空 |
| `POST /v1/order/vehicleCodeList` | 车架号不可为空 |
| `POST /v1/arredpackage/withinStoreRange` | 纬度不能为空, 经度不能为空, 用户ID不能为空 |
| `POST /v1/order/realname/account` | 订单号、姓名、验证码、手机号、证件号均不能为空 |
| `POST /v1/redenvelope/offer` | 手机号码不能为空, 页码不能为空, 用户ID不能为空, 页面数据大小不能为空 |
| `POST /v1/recommend/qrcode` | 渠道不能为空 |
| `GET /v1/discovery/pub/subscribe/jumpInfo` | 城市名称不能为空 |

完整 114 条见 `zeekr-toc-rpc-catalog.md` 的「必填参数」列。

**按服务看**（成功条数 / 该服务 GET 条数）：

| 服务 | 成功 | 说明 |
|---|---:|---|
| `zeekrlife-bbs-theme` | 39/59 | 社区、活动、门店、话题基本都能直接读 |
| `zeekrlife-mp-order` | 23/58 | 车型、配置、订单查询可读，下单类需参数 |
| `zeekrlife-mp-integral` | 17/27 | 积分、任务、权益可读 |
| `zeekrlife-search-api` | 11/12 | 搜索侧几乎全通 |
| `zeekrlife-app-user` | 9/14 | 用户资料、头像、昵称可读 |
| `zeekrlife-dod-search` | 4/4 | 热词、热搜全通 |
| `zeekrlife-mp-val` | 3/3 | 碳积分、步数可读 |
| 其余 9 个服务 | 13/46 | 多数需要参数或属于低频业务 |

**14 条 404 的典型**：`/actuator/health`、`/v1/bbsUser/pub/follow/list`、`/v1/applet/pub/preSale/modelList`、`/v1/finance/pub/year/rate/list` —— 都是配置表里残留但后端已下线的路径。

> 诚实说明：这批 GET 里有 **1 条实际是状态变更**——`/zeekrlife-mp-val/v1/carEnergy/quitActivity`（退出碳积分活动），
> 它返回了 `000000`，无法确认是否真的改变了活动参与状态。其余 42 条"伪装成 GET"的写操作（消息已读、签到、锁单、加入活动等）在探测前已被过滤，未调用。

## 七、覆盖现状

| 平面 | 已实现 | 已实测成功 | 说明 |
|---|---:|---:|---|
| GRIC | 37 | 37 | `zeekr-cli` 全部 CLI 子命令 |
| ToC | 39 | 311 | 已封装 39 条；探活另有 272 条可直接调用但未封装 |
| 浩瀚 | 6 | 6 | 电站详情/动态/枪况 |
| 合计 | 82 | 354 | MCP 暴露 71 个工具 |

**还没挖到的部分**：剩下 462 条里，291 条是写操作（下单、支付、签到、发帖、分享、点赞、入群等），调用有真实副作用；171 条是名字歧义、需要逐条判断的接口（`index`、`chat`、`task`、`msg`、`complete`、`fabulous`、`take`、`log`、`click`、`report`）。这批里既有只读页面配置，也有埋点上报和真正的状态变更，只能人工逐条判语义，不适合脚本批量扫。另有 3 条带路径变量。

第六轮的 12 条翻转说明一件事：**通用参数能过校验，但拿不到真实数据**——比如 `redenvelope/offer` 补了页码和用户ID后只差手机号，`comment/pub/list` 补了资源 id 后仍然 999999，因为 `moduleType` 的枚举值不在报错里。这类只能靠 HAR 报文对齐。

### 禁测清单（明确不要盲测）

| 接口 | 风险 |
|---|---|
| `POST /zeekr-ud-ota/ota/v1/fota/install`、`/fota/v1/fota/install` | 触发车端 OTA 安装 |
| `POST /zeekr-ud-ota/fota/v1/fota/scheduleInstall`、`/ota/v1/fota/scheduleInstall` | 预约安装，会占用车辆 |
| `POST /zeekr-ud-ota/ota/v1/fota/download` | 触发升级包下载 |
| `PUT /zeekrlife-mp-order/v1/order/pay/{bizOrderId}` | 真实支付 |
| `GET /zeekrlife-mp-sic/v1/signin/create` | 签到 |
| `POST /zeekrlife-mp-order/v1/order/lock` | 锁单 |
| `GET /zeekrlife-mp-mps/**/msg/*read*` | 标记消息已读 |
| `GET /zeekrlife-mp-val/v1/carEnergy/joinActivity` / `quitActivity` | 加入/退出活动 |
