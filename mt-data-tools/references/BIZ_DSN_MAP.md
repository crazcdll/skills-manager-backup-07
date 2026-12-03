# 业务线 ID 与 DSN 对照表

| 业务 | 起源业务线ID | DSN |
| --- | --- | --- |
| 外卖 | 252 | hmart_waimai, hmart_cdcrm |
| 闪购 | 253 | hmart_lingshou |
| 履约 | 48 | hmart_peisong, app_peisong |
| 商企通 | 232 | hmart_shangqitong, hmart_dw_sqt |
| 酒旅 | 1 | app_hotel, ba_hotel, hmart_hoteltopic |
| 特团 | 283 | hmart_tjtg_daodian |
| 商业增值技术部 | 323 | hmart_addata |
| Keeta | 274 | hmart_sailor_global |
| 到餐 | 325 | hmart_catering |
| 服务零售 | 280 | general_onedata, app_general_extcoop, general_dataplt, app_general_shopgrowth, hmart_general_dpgj, hmart_general_model, data-assets |
| 医药健康 | 247 | hmart_healthdw, hmart_med_health |
| 全景 | 198 | hmart_uzen |
| 度假 | 399 | hmart_trip_dw |
| 景点 | 33 | ba_travel, hmart_ticket |
| 小象 | 49 | hmart_mall, hmall_dm, hmall_data, hmart_mallrt |
| 联盟 | 351 | hmart_pep |
| 会员 | 324 | hmart_mtmem |
| 神券 | 324 | hmart_jdrh |
| 到家广告 | 303 | hmart_waimai_dw_ad |
| 美团直播 | 243 | hmart_mlive, hmart_semantic |
| 快乐猴 | 374 | hmart_mall_n |
| 快驴 | 53 | hmart_caterb2b |
| 金服-风险管理 | 52 | hmart_finrisk, hmart_fin_mining |
| 金服-支付事业部 | 179 | hmart_fspinno_maiton, ba_pay_mart, hmart_fsp_platform, ba_pay_dw, ba_pay, ba_pay_dim, hmart_fsp_fund, hmart_fsp_comply |
| 金融-商户平台事业部 | 205 | hmart_mec_dw, hmart_fin_fortune |
| 数据智能-保险用户 | 173 | hmart_fspinsur |
| 安全技术-智能数据 | 236 | ba_rc |

## 用途说明

- **biz_id**：`mtdata` 中 `--biz` 参数的值，用于 table search、columns、metric search、quality etyma 等命令
- **DSN**：数据源名称，出现在 DDL 结果中，系统会自动从表名推导 DSN，无需手动指定
