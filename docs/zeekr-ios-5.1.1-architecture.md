# 极氪 iOS 5.1.1 架构解剖

> 对象：`com.zeekrlife.mobile`（显示名「极氪」）5.1.1 / build 50101001，iPhone 版，iOS 13.0+，arm64。
> 方法：仅读取包内**未加密的资源与元数据**（`Info.plist`、Entitlements、`Frameworks` 的 `Info.plist`、`*.bundle` 内的 plist/json、Mach-O 的 load commands）。所有 Mach-O 主程序段 `cryptid=1`（FairPlay 加密），因此不含任何代码反编译结论。
> 采集时间：2026-12-03。

---

## 一、一句话结论

这是一个**以「吉利 GRI 车联网底座」为地基、在它之上叠了极氪自研业务、浩瀚能源、二手车/订阅三条独立业务线**的联邦式超级 App：788 MB 里 35% 是 3D 车模、20% 是 140 个动态库、15% 是主二进制；原生 + WKWebView 混合，H5 侧通过一张 **1074 条 RPC 映射表**打到 34 个后端微服务；车控与数字钥匙走一条**独立于主 App 业务的技术栈**（GRIRemoteIOV + iWall SecuritySuite + Apple CarKey）。

---

## 二、包体构成

| 部分 | 大小 | 占解压体积 | 说明 |
|---|---:|---:|---|
| `ZKRUnity3DModel.bundle` | 279 MB | 35% | 3D 车模（**Laya3D，不是 Unity**），16 个车型包 + 1 个 shader 包 + 1 个引擎包 |
| `Frameworks/` | 159 MB | 20% | 139 个 `.framework` + 1 个 Swift 运行时 dylib |
| `ZeekrLife`（主二进制） | 119 MB | 15% | Swift + Objective-C 混编，256 个链接依赖 |
| `ZLVehicle.bundle` | 81 MB | 10% | 车控主界面素材，其中 76 MB 是 `Assets.car`（图片/矢量/颜色），另有 57 个 nib 与 Lottie 动画文件 |
| `Watch/极氪.app` | 23 MB | 3% | 独立 watchOS 伴侣 App |
| `ZLVehicleCommonModule.bundle` | 20 MB | 2.5% | 车控公共组件资源 |
| `ZLBusiness.bundle` | 17 MB | 2% | 通用业务资源 + **WebView 域名白名单** |
| `ZLSVAutoFaceIDSDK.bundle` | 16 MB | 2% | 人脸/活体 SDK 资源 |
| `ZLSVRPAControl.bundle` | 8.2 MB | 1% | 遥控泊车交互资源 |
| `HHChargingMapSDK.bundle` | 8.0 MB | 1% | 浩瀚充电地图（603 个文件） |
| `PlugIns/` | 6.5 MB | 0.8% | 3 个 App Extension |
| `SC_Info/` | 3.1 MB | 0.4% | FairPlay 授权签名目录 |

合计：**788 MB 解压 / 705 MB IPA / 4177 个文件 / 62 个 `.bundle` / 140 个动态库条目**。

---

## 三、运行时形态：一个壳，五个可执行体

| 可执行体 | Bundle ID | 类型 | 体积 | 职责 |
|---|---|---|---:|---|
| `ZeekrLife` | `com.zeekrlife.mobile` | iOS App | 119 MB | 主壳，全部业务 |
| `ZeekrWidgetExtension.appex` | `com.zeekrlife.mobile.ZeekrWidget` | WidgetKit | 5.8 MB | 桌面/锁屏小组件，读车况 |
| `ZeekrWidgetIntent.appex` | `com.zeekrlife.mobile.ZeekrWidgetIntent` | Intents Service | 152 KB | 小组件配置意图 `ZeekrWidgetConfigutationIntent` |
| `ZeekrShare.appex` | `com.zeekrlife.mobile.ZeekrShare` | Share Extension | 516 KB | 系统分享入口（图/文/URL/文件各 1 个） |
| `Watch/极氪.app` | `com.zeekrlife.mobile.watchkitapp` | watchOS App | 23 MB | 独立手表端，自带车控栈 |

三个 App Group 打通数据：`group.com.zeekrlife.mobile`、`group.com.zeekrlife.mobile.share`、`group.com.zeekrlife.mobile.widget`。

**手表端不是遥控器壳**。它自带 15 个框架，其中 `GRIWatchControlSDK`、`GRIRemoteIOV`、`GRIVKInterface`、`GRIAuth`、`ZLSVNetwork` 都在，说明手表可以在没有手机的情况下独立走车控链路（iOS 侧由手机下发钥匙凭证）。

---

## 四、分层架构

![极氪 iOS 5.1.1 分层架构](./zeekr-ios-architecture.png)

```
┌──────────────────────────── 入口层 ────────────────────────────┐
│  ZeekrLife (Swift + ObjC)                                      │
│  ZLRouter(0.4.9) · ZLSVRouter · ZUMediator(0.0.20) · dsBridge  │
│  路由表 14 张 (route json) → 约 200 条页面路由                   │
├──────────────────────────── 业务层 ────────────────────────────┤
│ 车控 ZLVehicle / ZLSV*     社区 ZLCommunity     商城 ZLMall      │
│ 订单 ZLOrder               我的 ZLMine          消息 ZLMessageCentre│
│ 卖车 ZLCarSale             二手车 ZUUsedCar     订阅 subscription  │
│ FOTA ZLFota / ZLOTAMall    功能管理 ZLFunctionManage              │
│ 支付 ZLZeekrPay            地址/分享 ZLAddressPicker/ZLShareKit   │
├──────────────────────────── 能力层 ────────────────────────────┤
│ 车控协议 GRIRemoteIOV(3.0.0) · 数字钥匙 GRICarKeySDK(3.0.0)       │
│ 钥匙安全 SecuritySuite(iWall 1.0) · 车机互联 ZLSVCarConnection     │
│ 实时视频 VolcEngineRTC(3.57.1) · IM NIMSDK(8.9.114)              │
│ 长连接 CocoaMQTT(2.1.6)/SocketRocket · 地图 AMap(高德 3D)          │
│ 3D 车模 Laya3D · 动画 libpag(4.5.102)/Lottie(4.5.2)              │
├──────────────────────────── 基础层 ────────────────────────────┤
│ 网络 ZLNetwork + mPaaS RPC(1074 条映射) · Alamofire(5.12.2)/Moya  │
│ 存储 WCDB(2.1.16)+sqlcipher · FMDB · MMKV(2.2.4) · YYCache        │
│ 埋点 SensorsAnalytics(神策) · AliyunLogProducer(4.3.3) · GLEpicLog │
│ 安全 TspEdgeSecuritySDK(3.0.0) · ZLSVSecurity · GLCryptoKit       │
└────────────────────────────────────────────────────────────────┘
```

命名前缀就是业务归属：

| 前缀 | 归属 | 例子 |
|---|---|---|
| `GRI*` | 吉利车联网底座（Geely Remote Interface） | `GRIRemoteIOV`、`GRICarKeySDK`、`GRIAuth`、`GRIEnvs`、`GRILogSDK`、`GRIVehicleTheme` |
| `ZL*` | 极氪主业务（Zeekr Life） | `ZLMall`、`ZLCommunity`、`ZLOrder`、`ZLMine` |
| `ZLSV*` | 极氪车控线（SV 平台） | `ZLSVCarConnection`、`ZLSVRouter`、`ZLSVAutoFaceIDSDK`、`ZLSVLightShow` |
| `ZKR*` | 极氪基础组件 | `ZKRWKWebKit`、`ZKRMapKit`、`ZKRImagePickerController`、`ZKRemoteControl` |
| `HH*` | 浩瀚能源（充电） | `HHChargingMapSDK`、`HHPrivatePile`、`HHFamilyPileSDK`、`HHValetChargeSDK`、`HHDriveSDK`、`HHBaseLibSDK`、`HHEnergySDK` |
| `ZU*` | 二手车 / 订阅 / 支付中台 | `ZUUsedCar`、`ZUSubscriptionCommon`、`ZUMediator`、`ZUPermissions`、`ZUTool` |

---

## 五、三方与自研 SDK 矩阵

按能力域归类（版本取自各 `Info.plist`，完整 139 条见 `zeekr-ios-frameworks.csv`）：

| 能力域 | 组件 | 版本 | 说明 |
|---|---|---|---|
| 车控协议 | `GRIRemoteIOV` | 3.0.0 | 4.3 MB，车控指令与状态协议 |
| 数字钥匙 | `GRICarKeySDK` | 3.0.0 | Apple CarKey 封装 |
| 钥匙安全 | `SecuritySuite` | 1.0 | `com.iwall.cn`，亿咖通/iWall 钥匙安全栈 |
| 车机互联 | `ZLSVCarConnection` | 3.0.0 | 车机投屏/互联 |
| 实时音视频 | `VolcEngineRTC` | 3.57.1 | 13.9 MB，火山引擎 RTC（哨兵实时画面） |
| 实时音视频 | `RealXBase` | 1.0.0 | `com.bytedance.rtc` |
| 音频特效 | `bdaudioeffect` | 2.2.0 | `com.bytedance`，变声/音效 |
| 音视频解码 | `TXFFmpeg` / `TXSoundTouch` | 1.0 | 腾讯 liteav 组件 |
| IM | `NIMSDK` | 8.9.114 | 6.8 MB，网易云信（极氪管家/IM 客服） |
| MQTT | `CocoaMQTT` / `MqttCocoaAsyncSocket` | 2.1.6 / 1.0.8 | 车况订阅长连接 |
| WebSocket | `SocketRocket` / `ZKStarscream` | 0.7.1 / 1.0.2 | 实时通道 |
| 地图 | `AMap.bundle`（高德 3D） | — | 含离线地图、skybox、terrainStyle |
| 动画 | `libpag` | 4.5.102 | 腾讯 PAG，2.2 MB |
| 动画 | `Lottie` / `ZLSVLottieSwift` | 4.5.2 / 2.0.0 | 车控按钮与 Tab 动画 |
| 数据库 | `WCDB` | 2.1.16 | 微信开源，4.4 MB |
| 数据库 | `sqlcipher` / `FMDB` | 1.4.8 / 2.7.12 | 加密库 + 轻量封装 |
| 键值存储 | `MMKV` / `MMKVCore` | 2.2.4 | 高频 KV |
| 网络 | `Alamofire` / `Moya` | 5.12.2 / 15.0.0 | Swift 栈 |
| 网络 | `AFNetworking` | 4.0.1 | ObjC 老栈，仍在用 |
| 图片 | `SDWebImage` / `Kingfisher` | 5.21.7 / 7.12.0 | 双栈并存 |
| 图片 | `YYImage` / `libwebp` / `SDWebImageWebPCoder` | 1.0.4 / 1.6.0 | WebP 与动图 |
| 埋点 | `SensorsAnalyticsSDK` | 1.0 | 神策 |
| 日志 | `AliyunLogProducer` | 4.3.3 | 阿里云 SLS |
| 日志 | `GLEpicLogSDK` / `GRILogSDK` | 3.0.0 | 吉利侧日志 |
| 安全 | `TspEdgeSecuritySDK` | 3.0.0 | 边缘安全/风控 |
| 安全 | `GLCryptoKit` / `CryptoSwift` / `SwiftyRSA` | 0.1.0 / 1.8.4 / 1.7.0 | 加解密 |
| 登录 | `ATAuthSDK_D` | 2.14.6 | 阿里号码认证（一键登录） |
| 验证码 | `NTESVerifyCodeResources.bundle` | v2.27.2 | 网易易盾行为验证 |
| 视频播放 | `SJVideoPlayer` / `SJBaseVideoPlayer` | 3.4.3 / 3.7.8 | 社区视频 |
| 响应式 | `ReactiveCocoa` / `ReactiveSwift` / `CombineCocoa` / `Aspects` | 12.0.0 / 7.2.1 / 0.4.1 / 1.4.1 | RAC 与 Combine 混用 |
| 布局 | `SnapKit` / `Masonry` / `FlexLayout` / `PinLayout` | — | 四种并存 |
| 路由 | `ZLRouter` / `ZLSVRouter` / `ZUMediator` / `dsBridge` | — | 原生路由 + JS 桥 |

> 观察：同一层里经常并存两套同代技术（Alamofire+Moya 与 AFNetworking、SDWebImage 与 Kingfisher、ReactiveCocoa 与 Combine、SnapKit 与 Masonry）。这是**多团队多年并行开发、底座没有统一收敛**的典型形态，也解释了 119 MB 主二进制和 140 个动态库。

---

## 六、数字钥匙：双轨并行

Entitlements 里同时出现两套钥匙能力，这不是二选一，而是**两代并存**：

| 轨道 | 证据 | 特点 |
|---|---|---|
| Apple CarKey（CCC） | `com.apple.developer.carkey.session = true`，`GRICarKeySDK.framework` | 系统级，Wallet 发卡，硬件安全元件持有私钥，支持无感解锁 |
| 蓝牙软件钥匙（BLE DK） | `SecuritySuite`（`com.iwall.cn`）、`GRIRemoteIOV` 的 `T_DKB_*` 能力位、`ms-tsp-dkbs-geely` 接口族 | 自研协议，App 内完成鉴权与标定，不依赖车厂白名单 |

配套还开了 `com.apple.developer.contactless-payment-pass-provisioning`（NFC 交通卡/门禁卡）与 `HotspotConfiguration`（车机 Wi-Fi 直连）。

后台接口侧对应 `digital-key-center` 一整套生命周期：创建/激活/同步/标定/解绑/CCC 配对/分享钥匙/剩余槽位，共 30 余条路由。

---

## 七、3D 车模：Laya3D 而不是 Unity

`ZKRUnity3DModel.bundle` 名字里有 Unity，但实际引擎是 **Laya3D**（`laya3DManifest.json`，H5 3D 引擎），资源按车型打 zip 包，运行时从 OSS 拉取并本地缓存。manifest 共 18 条：16 个车型包、1 个公共 shader 包、1 个引擎包（`bunType=1`，v45）：

| bunId | 车型 | 版本 |
|---|---|---:|
| `001` / `00124` / `00125` / `00126` | 极氪 001（含 24/25/26 款） | 3 / 3 / 3 / 5 |
| `007` / `00725` / `00726` | 极氪 007 | 3 / 3 / 4 |
| `009` / `00925` / `00926` | 极氪 009 | 3 / 3 / 1 |
| `7X` / `7X26` / `7XA2` | 极氪 7X | 3 / 3 / 6 |
| `8X` / `9X` | 极氪 8X / 9X | 5 / 6 |
| `cc1e` | 007GT / MIX 系（内部代号） | 11 |
| `shader` | 公共着色器 | 3 |

另有 `bunType=1` 的 `2025001007001`（v45），是 Laya 引擎本体包。资源 URL 指向 `zeekrlife-oss.zeekrlife.com/frontend/unity/laya/hybrid/public/resources/car/<series>/`，支持增量（`diff:1`）与热更（`hotSwap`）。

---

## 八、混合 H5 体系：一张 1074 条的 RPC 映射表

`ZLNetwork.bundle/mPaaSToMse.plist` 是本次分析里信息量最大的单个文件：它把 App 内的 RPC 方法名映射到后端 HTTP 路径与 method，共 **1074 条**，覆盖 **34 个微服务**。

服务分布（Top 15）：

| 微服务 | 条数 | 业务 |
|---|---:|---|
| `zeekrlife-bbs-theme` | 242 | 社区、话题、门店、充电地图、IM |
| `zeekrlife-mp-integral` | 193 | 积分、权益、勋章、救援、活动 |
| `zeekrlife-mp-order` | 163 | 下单、合同、实名、保险 |
| `zeekrlife-app-user` | 82 | 用户、版本、首页信息 |
| `zeekrlife-mp-mps` | 62 | 营销中台 |
| `zeekrlife-mp-mkt` | 45 | 活动 |
| `zeekrlife-mp-store` | 35 | 门店 |
| `zeekrlife-mp-fmall` | 27 | 金融商城 |
| `zeekrlife-gm-racer` | 23 | 车友/赛道 |
| `zeekrlife-mp-val` | 22 | 估值 |
| `zeekrlife-mp-account` | 21 | 账户 |
| `zeekrlife-mp-car` | 20 | 车辆 CRM |
| `zeekr-ud-ota` | 15 | FOTA |
| `zeekrlife-search-api` | 14 | 搜索 |
| `zeekrlife-mp-bnr` | 12 | 运营位 |

调用形态示例：

```
com.zeekrlife.micro.mporder.v1.order.vehicleRealNameList
  → POST /zeekrlife-mp-order/v1/order/vehicleRealNameList
com.zeekrlife.micro.bbstheme.v1.discovery.station.charge.features
  → POST /zeekrlife-bbs-theme/v1/discovery/pub/station/charge/features
```

这套映射由 mPaaS 网关统一签名（`x_ca_sign`）后发往 ToC 网关，原生与 H5 共用同一条链路。

**离线包**：包内有加密 H5 离线包（如根目录 `2025001001…zip`，1.8 MB，高熵非标准 zip），`Manifest.json` 里每条记录带 `version`/`md5`/`enMd5`/`hotSwap`/`isSSR`，说明支持版本化下发与热替换。

**域名白名单**：`ZLBusiness.bundle/ZKRSystemConfig.plist` 里 `PDomain` 66 条生产域名、`TDomain` 12 条测试域名，就是 WKWebView 的放行清单。生产侧覆盖 `zeekrlife.com`、`haohanpower.tech`、`geelytravel.com`、`amap.com`、`tenpay.com`、`jinshuju.com`、阿里云 OSS/COS 等。

---

## 九、页面路由：14 张路由表

每个业务 bundle 自带 `*_route.json`，格式统一为 `key → {path, title, pageClass}`：

| 路由表 | 条数 | 模块 |
|---|---:|---|
| `ZLMine.bundle/mine_route.json` | 56 | 我的 |
| `ZLCarSale.bundle/carsale_route.json` | 38 | 卖车 |
| `ZLCommunity.bundle/ZLCommunityRouter.json` | 37 | 社区 |
| `ZLMall.bundle/ZLMallAppRouter.json` | 32 | 商城 |
| `ZLMessageCentre.bundle/message_route.json` | 15 | 消息中心 |
| `ZLVehicle.bundle/ZLVehicleRouter.json` | 12 | 车控 |
| `Frameworks/ZLSVRouter.framework/.../VehicleRouter.plist` | 11 | 车控（框架内置） |
| `ZLOrder.bundle/ZLOrderRouter.json` | 6 | 订单 |
| `ZUUsedCar.bundle/ZUUsedCar_route.json` | 4 | 二手车 |
| `ZLFunctionManage.bundle/ZLFMRouter.json` | 3 | 功能管理 |
| `ZLUserCenter.bundle/user_route.json` | 3 | 用户中心 |
| `ZLBusiness.bundle/zl_business_route.json` | 2 | 通用业务 |
| `ZLFota.bundle/zl_fota_route.json` | 2 | OTA |
| `ZLOTAMall.bundle/zl_otamall_route.json` | 2 | OTA 商城 |
| `ZLZeekrPay.bundle/pay_route.json` | 1 | 支付 |

车控路由最能说明它的页面骨架：

| key | path | 页面 | 类 |
|---|---|---|---|
| `zl_main` | `/vehicle` | 车控首页 | `GRIVHomeController` |
| `zl_carstatue` | `/vehicle/sy/carcondition` | 车辆状况 | `ZKRVehiclePSIVC` |
| `zl_carlightshow` | `/vehicle/sy/carlightshow` | 灯光秀 | `ZLVHLightShowViewController` |
| `zl_carkeymanager` | `/vehicle/sy/carkeymanager` | 钥匙管理 | `ZLVHKeyManageViewController` |
| `zl_carRPA` | `/vehicle/A_VehicleMoveParkingActivity` | 遥控泊车 | `ZLVHRemoteCarControl` |
| `zl_carsharemanager` | `/vehicle/A_VehicleCarShareActivity` | 车分享 | `ZLSVCarShareMainVC` |
| `zl_mapHomeManager` | `/vehicle/A_VehicleMapHomeActivity` | 位置服务 | `ZLVH_HYC_GAODE_MAP_HOME_VC` |
| `zl_envlRegulationSengment` | `/vehicle/A_VehicleEnvironmentalRegulationActivity` | 环境调节 | `ZKREnvlRegulationSengmentController` |

---

## 十、后端平面矩阵

| 平面 | 域名 | 承载 | 签名方式 |
|---|---|---|---|
| 车联网 GRIC v2.1 | `gric-z-api.geely.com` / `gric-api.geely.com` | 车况、控车、数字钥匙、行程、充电记录 | HMAC-SHA256 → `x-signature`（v2.1） |
| 业务网关 ToC | `api-gw-toc.zeekrlife.com` | 34 个微服务、1074 条 RPC、FOTA、社区、商城 | `x_ca_sign`（SHA-1） |
| 浩瀚能源 | `gateway-prod.haohanpower.tech`、`*.haohanpower.tech` | 充电站详情、实时枪况、私桩、代客充电 | Bearer + appUser |
| 静态 H5 / 资源 | `snc-static.zeekrlife.com`、`zeekrlife-oss.zeekrlife.com` | 行程 H5、3D 车模、离线包 | v2.0 签名 |
| 地图 | `cache.amap.com` + `AMap.bundle` 本地离线 | 高德 3D 地图 | — |
| 推送 | APNs（`aps-environment=production`） | 消息推送 | — |

对应能力开关：后台下发 72 个能力码（`C_*` 控车 / `S_*` 安防 / `T_*` 钥匙 / `V_*` 车型特性），App 按码决定页面与按钮是否出现——这也是为什么不同车型同一个包里能显示不同功能。

---

## 十一、工程与安全观察

按严重度排序，均为包内可直接读到的事实：

1. **全局关闭 ATS**：`NSAllowsArbitraryLoads = true`，且 `NSAllowsArbitraryLoadsInWebContent = true`。同时额外放行 6 个保留/内网地址：`198.18.34.14`、`198.18.34.15`、`198.18.36.7`、`198.18.36.17`、`198.18.37.20`、`10.201.0.7`、`192.168.66.1`。这些通常是车机热点或内网联调地址，出现在**线上包**里，属于配置泄漏。
2. **测试域名进包**：`applinks` 里包含 `zeekrlife-h5-dev/pre/test.lkhaowu.com`、`zeekrlife-dodqn-h5-test.lkhaowu.com`；域名白名单里还有 `activity-h5-gray.lkhaowu.com`、`zlab.lkhaowu.com`、`usedcars-m-uat.lkhaowu.com` 等 12 条 UAT/SIT 域名。
3. **Dart VM 调试服务名残留**：`NSBonjourServices` 声明了 `_dartob`、`_dartobservatory._tcp`，但包内**没有任何 Flutter/Dart 框架**。属于模板或历史残留，攻击面很小，但说明清单没有做过收敛。
4. **二进制全部 FairPlay 加密**（主程序与 139 个框架 `cryptid=1`），字符串与符号表不可直接读取；离线 H5 包同样加密。因此"从包里读出接口和密钥"这条路本身走不通，能读到的是**资源层**。
5. **支付与分享面很宽**：微信、支付宝、银联、微博、抖音、快手、B 站、E-COM 各自 URL scheme 全开，`LSApplicationQueriesSchemes` 列出 35 个 scheme，可被用于设备指纹与 App 存在性探测。
6. **健康数据用途单一**：`NSHealthShareUsageDescription` 只用于"步行减排量"，属于碳积分场景，不涉及运动健康深度读取。

---

## 十二、与 `borconi/openzeekr` 的对照

| 维度 | 国内极氪 5.1.1 | openzeekr（海外） |
|---|---|---|
| 车控协议 | GRIRemoteIOV 3.0.0（闭源动态库） | 自研 Kotlin 重写，协议公开 |
| 数字钥匙 | Apple CarKey + iWall SecuritySuite 双轨 | 纯 Kotlin BLE 协议栈 + CCC |
| 3D 车模 | Laya3D，17 车型离线包 | 无 |
| 车机互联 | Android Auto 无关（国内以 Flyme Link/ICCOAL 为主） | 自研 AA MITM，注入电车能耗与测速预警 |
| 业务体量 | 34 微服务 / 1074 RPC / 62 bundle | 4 模块 / 约 4.6 万行 |
| 手表端 | 独立 watchOS App + GRIWatchControlSDK | Wear OS 复用 core |
| 可复用性 | 协议层可对齐，实现层不可复用 | 可作为协议语义参考 |

结论：openzeekr 的价值在**协议语义与流程编排**（什么时机发什么指令、状态怎么轮询），国内包的价值在**业务与接口广度**（车况字段、计划、围栏、哨兵、钥匙生命周期）。两者互补，不能互相替代。

---

## 十三、这次分析的边界

| 层级 | 是否完成 | 依据 |
|---|---|---|
| 包结构、体积、模块划分 | 完成 | 文件系统 + `Info.plist` |
| 权限、Entitlements、扩展、App Group | 完成 | `codesign -d --entitlements` |
| 三方 SDK 清单与版本 | 完成 | 各 framework `Info.plist` |
| 后端平面与 RPC 全量清单 | 完成 | `mPaaSToMse.plist` + 域名白名单 |
| 页面路由结构 | 完成 | 14 张 `*_route.json` |
| 3D 车模与离线包机制 | 完成 | `laya3DManifest.json`、`Manifest.json` |
| 代码级调用链、算法实现、内嵌密钥 | **未做** | Mach-O 全部 FairPlay 加密，不做解密 |

如果后续需要代码级信息（比如某个 `serviceParameters` 的精确结构），正确路径是**抓自己账号的报文**，而不是解二进制：Charles/Proxyman 存 HAR，按路径对齐到本文第十节的平面矩阵即可。
