# 车控指令面（从资源层还原）

> 来源：`ZKRemoteControl.framework` 内 297 个 Lottie 动画资源名 + `BuriedPointMap.json` 埋点表。
> 每个名字对应车控面板上一个可操作项，等价于**功能清单**；具体下发参数仍需报文验证。

## 一、能力分布

| 类别 | 指令数 |
|---|---:|
| 座椅调节 | 153 |
| 按摩 | 45 |
| 座舱模式 | 22 |
| 空调 | 22 |
| 通风 | 17 |
| 媒体 | 9 |
| 屏幕 | 9 |
| 加热 | 8 |
| 其它 | 4 |
| 香氛 | 4 |
| 灯光 | 2 |
| 状态 | 1 |
| 车门 | 1 |

## 二、按类别清单

### 座椅调节（153）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 一排右 | `lottie_efa1_seat_row1right_backrest_backward` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_backrest_forward` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_backward` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_cushion_down` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_cushion_up` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_down` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_forward` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_lumbar_backward` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_lumbar_down` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_lumbar_forward` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_lumbar_up` | 姿态调整 |
| 一排右 | `lottie_efa1_seat_row1right_up` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_backrest_backward` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_backrest_forward` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_backward` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_cushion_down` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_cushion_up` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_down` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_forward` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_lumbar_backward` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_lumbar_down` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_lumbar_forward` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_lumbar_up` | 姿态调整 |
| 一排左 | `lottie_efa1_seat_row1left_up` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_backrest_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_backrest_forward` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_cushion_down` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_cushion_up` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_forward` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_legrest_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_legrest_extand` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_legrest_forward` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_legrest_shorten` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_pedal_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_6seat_row2right_pedal_forward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_backrest_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_backrest_forward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_cushion_down` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_cushion_up` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_forward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_legrest_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_legrest_extand` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_legrest_forward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_legrest_shorten` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_pedal_backward` | 姿态调整 |
| 二排右 | `lottie_efa1_7seat_row2right_pedal_forward` | 姿态调整 |
| 二排右 | `secondRight_backrest_backward` | 姿态调整 |
| 二排右 | `secondRight_backrest_forward` | 姿态调整 |
| 二排右 | `secondRight_backward` | 整体前后/升降 |
| 二排右 | `secondRight_forward` | 整体前后/升降 |
| 二排右 | `secondRight_legSupport_backward` | 姿态调整 |
| 二排右 | `secondRight_legSupport_down` | 姿态调整 |
| 二排右 | `secondRight_legSupport_forward` | 姿态调整 |
| 二排右 | `secondRight_legSupport_up` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_backrest_backward` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_backrest_forward` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_backward` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_cushion_down` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_cushion_up` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_forward` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_legrest_backward` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_legrest_extand` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_legrest_forward` | 姿态调整 |
| 二排左 | `lottie_efa1_6seat_row2left_legrest_shorten` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_backrest_backward` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_backrest_forward` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_backward` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_cushion_down` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_cushion_up` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_forward` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_legrest_backward` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_legrest_extand` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_legrest_forward` | 姿态调整 |
| 二排左 | `lottie_efa1_7seat_row2left_legrest_shorten` | 姿态调整 |
| 二排左 | `secondLeft_backrest_backward` | 姿态调整 |
| 二排左 | `secondLeft_backrest_forward` | 姿态调整 |
| 二排左 | `secondLeft_backward` | 整体前后/升降 |
| 二排左 | `secondLeft_forward` | 整体前后/升降 |
| 二排左 | `secondLeft_legSupport_backward` | 姿态调整 |
| 二排左 | `secondLeft_legSupport_down` | 姿态调整 |
| 二排左 | `secondLeft_legSupport_forward` | 姿态调整 |
| 二排左 | `secondLeft_legSupport_up` | 姿态调整 |
| 前排右 | `firstRight_backrest_backward` | 姿态调整 |
| 前排右 | `firstRight_backrest_forward` | 姿态调整 |
| 前排右 | `firstRight_backward` | 整体前后/升降 |
| 前排右 | `firstRight_cushion_down` | 姿态调整 |
| 前排右 | `firstRight_cushion_up` | 姿态调整 |
| 前排右 | `firstRight_down` | 整体前后/升降 |
| 前排右 | `firstRight_forward` | 整体前后/升降 |
| 前排右 | `firstRight_lumbar_backward` | 姿态调整 |
| 前排右 | `firstRight_lumbar_forward` | 姿态调整 |
| 前排右 | `firstRight_up` | 整体前后/升降 |
| 前排左 | `firstLeft_backrest_backward` | 姿态调整 |
| 前排左 | `firstLeft_backrest_forward` | 姿态调整 |
| 前排左 | `firstLeft_backward` | 整体前后/升降 |
| 前排左 | `firstLeft_cushion_down` | 姿态调整 |
| 前排左 | `firstLeft_cushion_up` | 姿态调整 |
| 前排左 | `firstLeft_down` | 整体前后/升降 |
| 前排左 | `firstLeft_forward` | 整体前后/升降 |
| 前排左 | `firstLeft_lumbar_backward` | 姿态调整 |
| 前排左 | `firstLeft_lumbar_forward` | 姿态调整 |
| 前排左 | `firstLeft_up` | 整体前后/升降 |
| 四座右 | `4sRight_backrest_backward` | 姿态调整 |
| 四座右 | `4sRight_backrest_forward` | 姿态调整 |
| 四座右 | `4sRight_cushion_down` | 姿态调整 |
| 四座右 | `4sRight_cushion_up` | 姿态调整 |
| 四座右 | `4sRight_headrest_backward` | 姿态调整 |
| 四座右 | `4sRight_headrest_down` | 姿态调整 |
| 四座右 | `4sRight_headrest_forward` | 姿态调整 |
| 四座右 | `4sRight_headrest_up` | 姿态调整 |
| 四座右 | `4sRight_lumbar_backward` | 姿态调整 |
| 四座右 | `4sRight_lumbar_down` | 姿态调整 |
| 四座右 | `4sRight_lumbar_forward` | 姿态调整 |
| 四座右 | `4sRight_lumbar_up` | 姿态调整 |
| 四座右 | `4sRight_neckrest_backward` | 姿态调整 |
| 四座右 | `4sRight_neckrest_forward` | 姿态调整 |
| 四座右 | `4sRight_sidebolster_inward_mid` | 姿态调整 |
| 四座右 | `4sRight_sidebolster_inward_top` | 姿态调整 |
| 四座右 | `4sRight_sidebolster_outward_mid` | 姿态调整 |
| 四座右 | `4sRight_sidebolster_outward_top` | 姿态调整 |
| 四座左 | `4sLeft_backrest_backward` | 姿态调整 |
| 四座左 | `4sLeft_backrest_forward` | 姿态调整 |
| 四座左 | `4sLeft_cushion_down` | 姿态调整 |
| 四座左 | `4sLeft_cushion_up` | 姿态调整 |
| 四座左 | `4sLeft_footPaddle_backward` | 整体前后/升降 |
| 四座左 | `4sLeft_footPaddle_forward` | 整体前后/升降 |
| 四座左 | `4sLeft_headrest_backward` | 姿态调整 |
| 四座左 | `4sLeft_headrest_down` | 姿态调整 |
| 四座左 | `4sLeft_headrest_forward` | 姿态调整 |
| 四座左 | `4sLeft_headrest_up` | 姿态调整 |
| 四座左 | `4sLeft_legSupport_backward` | 姿态调整 |
| 四座左 | `4sLeft_legSupport_extand` | 姿态调整 |
| 四座左 | `4sLeft_legSupport_forward` | 姿态调整 |
| 四座左 | `4sLeft_legSupport_shorten` | 姿态调整 |
| 四座左 | `4sLeft_lumbar_backward` | 姿态调整 |
| 四座左 | `4sLeft_lumbar_down` | 姿态调整 |
| 四座左 | `4sLeft_lumbar_forward` | 姿态调整 |
| 四座左 | `4sLeft_lumbar_up` | 姿态调整 |
| 四座左 | `4sLeft_neckrest_backward` | 姿态调整 |
| 四座左 | `4sLeft_neckrest_forward` | 姿态调整 |
| 四座左 | `4sLeft_sidebolster_inward_mid` | 姿态调整 |
| 四座左 | `4sLeft_sidebolster_inward_top` | 姿态调整 |
| 四座左 | `4sLeft_sidebolster_outward_mid` | 姿态调整 |
| 四座左 | `4sLeft_sidebolster_outward_top` | 姿态调整 |
| 整车 | `lottie_hmi5_seatcomfort` | 姿态调整 |
| 整车 | `lottie_hmi5_seatforward` | 姿态调整 |
| 整车 | `lottie_hmi5_seatreset` | 姿态调整 |
| 整车 | `lottie_hmi5_seatreturn` | 姿态调整 |
| 整车 | `lottie_hmi5_seatstretch` | 姿态调整 |
| 整车 | `lottie_hmi5_seatzerogrativy` | 姿态调整 |
| 整车 | `seatzerogrativy` | 姿态调整 |

### 按摩（45）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 一排右 | `lottie_efa1_row1right_massage_01backrefresh` | 按摩模式/强度 |
| 一排右 | `lottie_efa1_row1right_massage_02backloop` | 按摩模式/强度 |
| 一排右 | `lottie_efa1_row1right_massage_03backrelax` | 按摩模式/强度 |
| 一排右 | `lottie_efa1_row1right_massage_04backrelease` | 按摩模式/强度 |
| 一排右 | `lottie_efa1_row1right_massage_05shoulderloop` | 按摩模式/强度 |
| 一排左 | `lottie_efa1_row1left_massage_01backrefresh` | 按摩模式/强度 |
| 一排左 | `lottie_efa1_row1left_massage_02backloop` | 按摩模式/强度 |
| 一排左 | `lottie_efa1_row1left_massage_03backrelax` | 按摩模式/强度 |
| 一排左 | `lottie_efa1_row1left_massage_04backrelease` | 按摩模式/强度 |
| 一排左 | `lottie_efa1_row1left_massage_05shoulderloop` | 按摩模式/强度 |
| 二排右 | `secondRight_massage` | 按摩模式/强度 |
| 二排左 | `secondLeft_massage` | 按摩模式/强度 |
| 二排整体 | `lottie_efa1_row2all_massage_01backrefresh` | 按摩模式/强度 |
| 二排整体 | `lottie_efa1_row2all_massage_02backloop` | 按摩模式/强度 |
| 二排整体 | `lottie_efa1_row2all_massage_03backrelax` | 按摩模式/强度 |
| 二排整体 | `lottie_efa1_row2all_massage_04backrelease` | 按摩模式/强度 |
| 二排整体 | `lottie_efa1_row2all_massage_05shoulderloop` | 按摩模式/强度 |
| 前排右 | `firstRight_massage` | 按摩模式/强度 |
| 前排左 | `firstLeft_massage` | 按摩模式/强度 |
| 四座右 | `4sRight_hotstone_backloop` | 按摩模式/强度 |
| 四座右 | `4sRight_hotstone_backrelax` | 按摩模式/强度 |
| 四座右 | `4sRight_hotstone_backrelease` | 按摩模式/强度 |
| 四座右 | `4sRight_hotstone_shoulderloop` | 按摩模式/强度 |
| 四座右 | `4sRight_hotstone_waistrefresh` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_backrefresh` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_bodyloop` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_bodyrelease` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_hiprelax` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_lowerbodyrelax` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_shoulderrelax` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_spinerelease` | 按摩模式/强度 |
| 四座右 | `4sRight_massage_waistrelax` | 按摩模式/强度 |
| 整车 | `lottie_hmi5_massage_level1` | 按摩模式/强度 |
| 整车 | `lottie_hmi5_massage_level2` | 按摩模式/强度 |
| 整车 | `lottie_hmi5_massage_level3` | 按摩模式/强度 |
| 整车 | `lottie_hmi5_massage_off` | 按摩模式/强度 |
| 整车 | `massage_0_3` | 按摩模式/强度 |
| 整车 | `massage_1_0` | 按摩模式/强度 |
| 整车 | `massage_2_1` | 按摩模式/强度 |
| 整车 | `massage_3_2` | 按摩模式/强度 |
| 整车 | `massage_cross` | 按摩模式/强度 |
| 整车 | `massage_pulse` | 按摩模式/强度 |
| 整车 | `massage_shoulder` | 按摩模式/强度 |
| 整车 | `massage_single` | 按摩模式/强度 |
| 整车 | `massage_wave` | 按摩模式/强度 |

### 座舱模式（22）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `4S_sterilization` | 场景/空间/净化 |
| 整车 | `4S_switch` | 场景/空间/净化 |
| 整车 | `dc1ea3_ai_btoo` | 场景/空间/净化 |
| 整车 | `dc1ea3_ai_otob` | 场景/空间/净化 |
| 整车 | `dc1ea3_escape_btoo` | 场景/空间/净化 |
| 整车 | `dc1ea3_escape_otob` | 场景/空间/净化 |
| 整车 | `dc1ea3_focus_btoo` | 场景/空间/净化 |
| 整车 | `dc1ea3_focus_otob` | 场景/空间/净化 |
| 整车 | `dc1ea3_natural_btoo` | 场景/空间/净化 |
| 整车 | `dc1ea3_natural_otob` | 场景/空间/净化 |
| 整车 | `dc1ea3_sway_btoo` | 场景/空间/净化 |
| 整车 | `dc1ea3_sway_otob` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type1` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type2` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type3` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type4` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type5` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type6` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type7` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type8` | 场景/空间/净化 |
| 整车 | `lottie_cm2e_room_type9` | 场景/空间/净化 |
| 整车 | `lottie_ef1e4s_airpurge_smarteffect` | 场景/空间/净化 |

### 空调（22）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `ac_switch` | 空调与风向 |
| 整车 | `autocirculation` | 空调与风向 |
| 整车 | `blowfeet` | 空调与风向 |
| 整车 | `blowhead` | 空调与风向 |
| 整车 | `blowwindow` | 空调与风向 |
| 整车 | `focus` | 空调与风向 |
| 整车 | `innercirculation` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_circulation_auto` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_circulation_inner` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_circulation_outer` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_cleanup` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_face` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_foot` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_power` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_rapidcooling` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_rapidwarming` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_speed_down` | 空调与风向 |
| 整车 | `lottie_ex1h_aircondition_speed_up` | 空调与风向 |
| 整车 | `outercirculation` | 空调与风向 |
| 整车 | `speeddown` | 空调与风向 |
| 整车 | `speedup` | 空调与风向 |
| 整车 | `sweep` | 空调与风向 |

### 通风（17）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 一排右 | `lottie_efa1_seat_row1right_hentVent` | 通风档位 |
| 一排左 | `lottie_efa1_seat_row1left_hentVent` | 通风档位 |
| 二排右 | `lottie_efa1_6seat_row2right_hentVent` | 通风档位 |
| 二排右 | `lottie_efa1_7seat_row2right_hentVent` | 通风档位 |
| 二排右 | `secondRight_hentVent` | 通风档位 |
| 二排左 | `lottie_efa1_6seat_row2left_hentVent` | 通风档位 |
| 二排左 | `lottie_efa1_7seat_row2left_hentVent` | 通风档位 |
| 二排左 | `secondLeft_hentVent` | 通风档位 |
| 前排右 | `firstRight_hentVent` | 通风档位 |
| 前排左 | `firstLeft_hentVent` | 通风档位 |
| 四座右 | `4sRight_hentVent` | 通风档位 |
| 整车 | `lottie_ex1h_aircondition_ventilation` | 通风档位 |
| 整车 | `lottie_hmi5_ventilation_level1` | 通风档位 |
| 整车 | `lottie_hmi5_ventilation_level2` | 通风档位 |
| 整车 | `lottie_hmi5_ventilation_level3` | 通风档位 |
| 整车 | `lottie_hmi5_ventilation_off` | 通风档位 |
| 整车 | `vent` | 通风档位 |

### 媒体（9）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `lottie_media_bon` | 媒体播放 |
| 整车 | `lottie_media_boo` | 媒体播放 |
| 整车 | `lottie_media_clap` | 媒体播放 |
| 整车 | `lottie_media_next` | 媒体播放 |
| 整车 | `lottie_media_pause` | 媒体播放 |
| 整车 | `lottie_media_playlist` | 媒体播放 |
| 整车 | `lottie_media_previous` | 媒体播放 |
| 整车 | `lottie_media_replay` | 媒体播放 |
| 整车 | `lottie_media_start` | 媒体播放 |

### 屏幕（9）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `lottie_screen_ef1ea2g__closing` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ef1ea2g_opening` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ex1h_closing` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ex1h_fold` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ex1h_lock` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ex1h_offscreen` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ex1h_open` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ex1h_opening` | 屏幕开合/锁屏/投影 |
| 整车 | `lottie_screen_ex1h_projector_hide` | 屏幕开合/锁屏/投影 |

### 加热（8）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `lottie_hmi5_heating_level1` | 加热档位 |
| 整车 | `lottie_hmi5_heating_level2` | 加热档位 |
| 整车 | `lottie_hmi5_heating_level3` | 加热档位 |
| 整车 | `lottie_hmi5_heating_off` | 加热档位 |
| 整车 | `warm_0_3` | 加热档位 |
| 整车 | `warm_1_0` | 加热档位 |
| 整车 | `warm_2_1` | 加热档位 |
| 整车 | `warm_3_2` | 加热档位 |

### 其它（4）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 四座右 | `4sRight_soundvibration` | 未归类 |
| 整车 | `customize` | 未归类 |
| 整车 | `escape` | 未归类 |
| 整车 | `lottie_hmi5_button_breath` | 未归类 |

### 香氛（4）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `fen_0_3` | 香氛通道 |
| 整车 | `fen_1_0` | 香氛通道 |
| 整车 | `fen_2_1` | 香氛通道 |
| 整车 | `fen_3_2` | 香氛通道 |

### 灯光（2）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `lottie_light_ex1h_readinglight_close` | 阅读灯 |
| 整车 | `lottie_light_ex1h_readinglight_open` | 阅读灯 |

### 状态（1）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `lottie_connect_loading` | 连接/加载 |

### 车门（1）

| 位置 | 资源名 | 含义 |
|---|---|---|
| 整车 | `EFA1_dooropen` | 车门开闭 |

## 三、埋点表暴露的面板结构

`BuriedPointMap.json` 分 4 组：`entry`（入口）、`AC`（空调）、`seat`（座椅）、`light`（灯光）；事件共 6 个：`Control_HomePageBrowse`、`Control_HomePageClick`、`Control_AirPageClick`、`Control_ChairSubClick`、`Control_LightDriveClick`、`Control_LightBusinessClick`。

也就是说车控面板的**一级结构就是空调 / 座椅 / 灯光**三块，其余功能（媒体、屏幕、香氛、座舱模式）挂在二级或长按菜单里。

## 四、车型差异

资源名里带车型前缀，能直接看出配置差异：

| 前缀 | 车型 | 特征 |
|---|---|---|
| `efa1_6seat` / `efa1_7seat` | EFA1 六座 / 七座 | 二排左右独立座椅、右侧脚踏、二排整体按摩 |
| `efa1_row1` | EFA1 一排 | 左右独立按摩 5 模式 |
| `4s*` | 四座版（001 FR 类） | 热石按摩、腿托、脚踏、杀菌、四座切换 |
| `dc1ea3_*` | DC1E-A3 | AI / 逃逸 / 专注 / 自然 / 摇摆 五种座舱模式，带 btwo/otob 双向过渡 |
| `cm2e_room_type1..9` | CM2E | 9 种座舱空间模式 |
| `ex1h_*` | EX1H | 空调风向、屏幕开合、阅读灯 |
| `hmi5_*` | HMI5 座舱 | 加热/按摩/通风三档 + 零重力/伸展/复位 |
