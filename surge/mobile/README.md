# Surge iOS 分流与去广告

[每六小时更新](../../.github/workflows/sync-mobile.yml)，生成和回归测试成功才提交。手机用 main 分支订阅，规则刷新间隔可设为 3600 秒。上游失效时保留上一版。此目录不包含设备配置、节点和脚本参数。

| 文件 | 类型与策略 | 处理方式 |
| --- | --- | --- |
| Reject.list | DOMAIN-SET，REJECT-DROP | 合并仓库已过滤的 Sukka 与 anti-AD。按完整标签去重，保留精确域名与后缀的区别 |
| AdsExtra.list | RULE-SET，REJECT | AWAvenue 与 Adblock4limbo 剔除上表已覆盖的条目及白名单后剩余的域名、关键词和单 IP 规则 |
| Crypto.list | RULE-SET，币 | 合并交易所、钱包、链上服务和行情域名。保留精确主机匹配，不按币名子串匹配 |
| TikTok.list | RULE-SET，TikTok | 排除抖音共享的 snssdk.com、剪映、Trae 等通用服务 |
| X.list | RULE-SET，X | 包含短链接、图片和视频域名。grok.x.com 需在此前匹配 AIGC |
| Direct.list | RULE-SET，DIRECT | 自定义直连中移除 mt、seller、navy、ipv6 这四个宽泛的关键词，原始源不变 |

iOS 后台更新如提示资源过大，可用 `Reject-0.list` 至 `Reject-7.list` 八份 DOMAIN-SET 替换单文件 `Reject.list`，不要同时加载两种版本。构建按域名稳定分片，测试验证合并后逐条一致。

建议保留内网规则在业务分组之前。将具体业务放在通用代理规则之前。Reject 和 AdsExtra 替代原来两份 DNS 广告列表与 AWAvenue 模块，避免重复启用。URL、响应体和脚本类处理见 [wool_scripts 清洗模块](../wool_scripts/README.md)。脚本与系统功能插件不能用域名列表直接替代。禁止对抖音主 API 做 HTTPS 解密，保留独立广告域名匹配。

`platforms.txt` 汇总广告服务商的公开域名，参考可莉 [ProxyResource](https://github.com/luestr/ProxyResource) 广告平台拦截器，按 CC BY-NC-SA 4.0 署名、非商业、相同方式共享。仅保留人工筛选、排序后的域名事实，去掉推送和登录域名。该部分用 `extended-matching` 检查直接连 IP 时的 TLS SNI，DNS 层无法覆盖这种连接。屏蔽项以一份 AdsExtra 规则集下发，按类型和域名去重。HTTPDNS、视频响应修改、开屏和应用专用脚本由原模块分别更新。不要把个人模块、证书或完整配置提交到本仓库。

## 来源和许可

- [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) 的 twitter、tiktok、category-cryptocurrency 及其引用，保留 MIT 声明于 [LICENSES](../../LICENSES/)。
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script/tree/master/rule/Surge) 的 Twitter、TikTok、Crypto、Cryptocurrency、OKX 和 Binance，GPL-2.0，合并后的分流数据依此许可发布。
- [limbopro/Adblock4limbo](https://github.com/limbopro/Adblock4limbo) 只收录具有明确广告前缀的精确主机名，MIT 声明见 LICENSES。
- [TG-Twilight/AWAvenue-Ads-Rule](https://github.com/TG-Twilight/AWAvenue-Ads-Rule) Surge RULE-SET，GPL-3.0，此来源派生部分依此许可发布。
- [Sukka](https://ruleset.skk.moe/List/domainset/reject.conf) 和 [anti-AD](https://github.com/privacy-protection-tools/anti-AD) 来自 [现有同步流程](../../scripts/overlap_fix.py)，沿用各自上游条款。自定义放行源自本仓库的 Dinyue 列表。

运行 `python3 scripts/sync_mobile.py` 生成，`python3 scripts/test_mobile.py` 离线验证，`python3 scripts/sync_mobile.py --check` 对照当前上游。误拦时先核实 Surge 的最终匹配和模块来源，在 `scripts/mobile_guard.py` 中优先用精确域名添加例外，并补充回归测试。域名分组不背书网站身份。
