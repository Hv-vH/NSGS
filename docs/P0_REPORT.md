# P0：版本基线与本机只读调查

日期：2026-10-27；关键快照时间：16:27（Asia/Shanghai）。

## 1. 结果

P0 已完成：已建立私有 GitHub 仓库和方案基线；已核验本机、现有安装、目标 AppID、Surge 当前模式及用户报告的故障阶段；已形成 [P1 最小实验](P1_MINIMAL_EXPERIMENT.md)。

本次没有安装引擎、启动 Steam/三国杀、修改 Surge 或已有 prefix。P0 不是游戏可玩性验证；原 CrossOver 故障根因与应用宝游戏启动失败原因仍待 P1 验证。

## 2. Git/GitHub 基线

| 项目 | 结果 |
| --- | --- |
| GitHub 身份 | 连接器与 CLI 均核验为 Hv-vH |
| 同名仓库检查 | 创建前连接器与已认证 CLI 均未找到 Hv-vH/NSGS |
| 仓库 | [Hv-vH/NSGS](https://github.com/Hv-vH/NSGS) |
| 可见性 / 权限 | private / ADMIN；创建后连接器独立复核通过 |
| 主分支 | main |
| 方案基线 commit | `e8967bbc4264768a562127171743e3135ba67644` |
| 方案基线标签 | `baseline-2026-10-27`，已推送 |
| 提交身份 | 仓库局部设置为 Hv-vH 和 GitHub noreply 地址，未修改全局 Git 配置 |

首次推送前，修正了本次自动推断的本机提交身份；仅重写了本次新建、当时尚未发布的初始提交。远端发布的基线为上表版本。本报告及 P1 文档另作 P0 完成提交，使用 `p0-complete-2026-10-27` 标签标识；最终 hash 由交付时 Git 核验给出。

没有创建第三方项目 issue、PR 或评论，没有上传游戏文件、原始日志、Surge 配置和账号资料。

## 3. 故障事实分为两组

| 环境 | 用户报告 | 本轮证据边界 |
| --- | --- | --- |
| 已卸载的 CrossOver | Steam 每次启动时会检查/更新，经常卡住，需要关掉重开多次 | 用户确认已卸载；标准瓶子和日志目录为空，不能现场复现或确定根因 |
| 仍保留的腾讯应用宝环境 | Steam 无网络问题，但三国杀无法启动，用户怀疑兼容性 | 文件与历史日志存在；本轮未启动，不能确认现在仍能登录或证明兼容性就是原因 |

CrossOver 的现象首先归类为“Steam 启动自更新停滞”，不是已确认的账号认证失败。应用宝环境提示网络和游戏启动可以出现不同结果，P1 应先固定当前网络观察新引擎。

## 4. 本机与工具链

| 项目 | 只读结果 |
| --- | --- |
| 芯片 / 机型标识 | Apple M2 / Mac14,2 |
| 内存 | 8,589,934,592 bytes，即 8 GiB |
| 系统 | macOS 27.0.1，build 26A434，arm64 |
| Xcode | 27.1，build 27A9275 |
| Developer 目录 | `/Applications/Xcode.app/Contents/Developer` |
| Git | 2.54.0（Apple Git-157） |
| Rosetta 探测 | `/usr/bin/arch -x86_64 /usr/bin/uname -m` 返回 x86_64；没有安装动作 |
| 数据卷可用空间 | 快照约 59.6 GiB；会随系统变化 |
| 当前相关进程 | Surge、其 helper 和 network extension；未发现运行中的 CrossOver/Steam/Wine |

硬件、进程和系统代理首次查询受沙箱限制，已在适当权限下重试；以上采用重试成功的结果。空的受限查询结果不作为“未运行”或“没有代理”的证据。

## 5. CrossOver 历史残留

未在常用安装目录和 Spotlight 查询中找到 CrossOver 主程序，且用户已确认卸载。

- `$HOME/Library/Application Support/CrossOver/Bottles/`：空目录。
- `$HOME/Library/Logs/CrossOver/`：空目录。
- `$HOME/Applications/CrossOver/`：仅 `.DS_Store`。
- `$HOME/Library/Preferences/com.codeweavers.CrossOver.plist`：历史字段 `FirstRunVersion=26.0.0.39794`、`LastHelperVersion=43`。

这只能证明历史配置曾记录该首运行版本，不代表卸载前最后版本。没有恢复、移动或清理这些文件。

## 6. 实际保留的 Steam 与三国杀

以下 `$HOME` 表示本机用户目录；仅列运行程序与安装元数据路径，不列账号资料路径。

| 对象 | 路径 |
| --- | --- |
| 应用宝 | `/Applications/YYBMacApp.app` |
| Steam 包装入口 | `/Applications/腾讯应用宝/com.tencent.macexe.com.steampowered.steam.app` |
| 三国杀包装入口 | `/Applications/腾讯应用宝/com.tencent.macexe.com.steampowered.steam.1180320.app` |
| 应用宝 Wine 引擎 | `$HOME/Library/Application Support/com.tencent.yybmac/ExeEngineDownload/wine-engine.app` |
| prefix | `$HOME/Library/Application Support/com.tencent.yybmac.wine.engine/wine` |
| Windows Steam | 上述 prefix 下 `drive_c/Program Files (x86)/Steam/steam.exe` |
| 游戏清单 | Steam 下 `steamapps/appmanifest_1180320.acf` |
| 游戏目录 | Steam 下 `steamapps/common/Sgsc10th/` |
| 游戏主程序 | 游戏目录下 `Sgsc10th.exe` |

静态读取的版本与架构：

| 对象 | 结果 | 边界 |
| --- | --- | --- |
| 应用宝 | 0.8.3 / build 2218 | 程序包版本 |
| Steam/游戏包装入口 | 1.2.2 / build 2162 | 不是 Steam 或三国杀本体版本 |
| 应用宝 Wine 引擎包 | 1.2.5 / build 727 | 不是 Wine 上游版本号；上游提交与补丁来源未核验 |
| wineloader / wineserver | Mach-O x86_64 | 未执行这些引擎程序 |
| prefix | `#arch=win64`；ProductName 为 Windows 10 Pro，CurrentBuild 为 19045 | 兼容层报告值，不是安装了一套 Windows |
| Steam 主程序 | PE32+ x86-64；文件版本资源 10.96.30.42 | 文件格式和版本资源静态读取 |
| Steam win64 manifest | version 1788652215 | 本地包清单；不声称最新版本 |
| 旧 win32 manifest | version 1769731672 | 残留清单，不证明当前启动旧客户端 |
| 游戏 | AppID 1180320；名称 三国杀；目录 Sgsc10th；BuildID 16156974 | Steam 本地安装清单 |
| 游戏主程序 | PE32 x86；文件版本资源 2.5.87.0 | 未启动 |
| 游戏 CEF/接口组件 | libcef.dll、steam_api.dll、libEGL.dll、libGLESv2.dll 均为 PE32 x86 | 支持选择混合位数引擎；不直接证明故障成因 |
| 游戏安装清单 | StateFlags 4、UpdateResult 0、SizeOnDisk 175,182,164 bytes | 清单状态不代表可运行或远端资源齐全 |
| 现有 prefix 占用 | `du -sk` 为 2,529,952 KiB，约 2.41 GiB | 整个 prefix，不是单个游戏大小 |

P1 候选必须同时验证 x64 Steam 和 x86 游戏/CEF。不能只验证一个 64 位样例或只打开 Steam 后宣称适配成功。

## 7. Surge 当前状态

使用应用自带 CLI 的只读查询，并以系统代理状态交叉核验：

| 项目 | 结果 |
| --- | --- |
| 版本 | Surge 6.10.0 / build 12500 |
| system-proxy | On |
| enhanced-mode | On |
| mode | rule |
| mitm | On |
| 系统 HTTP / HTTPS | enabled，127.0.0.1:6152 |
| 系统 SOCKS / PAC / 自动发现 | 未开启 |

MITM 全局开关开启不等于 Steam 请求被解密；未检查完整配置、域名解密范围或真实 Steam 请求。也不能将本次配置状态倒推到旧 CrossOver 故障发生时。

通过 `rule explain` 对以下历史更新域名做无连接推演：`client-update.akamai.steamstatic.com`、`client-update.fastly.steamstatic.com`、`client-update.steamstatic.com`。HTTPS 结果均命中 RULE-SET，最终为代理策略；提供应用宝 wineloader 路径与不提供路径时类别一致。另对第一个域名的 HTTP 情形进行了补充推演，结果相同。

仅确认“当前规则对这些合成条件选择代理”，未确认真实 Steam 的进程识别、出口可达性、请求是否经过 MITM 或历史路由。节点地址、策略组名称、密钥和完整规则未输出或保存。

## 8. 历史日志的有限证据

只读分析应用宝 prefix 内 2026-10-09 至 2026-10-10 的 Steam 日志。它们不是已卸载 CrossOver 的日志。

- bootstrap_log.txt：356 行；识别到 9 条 Verification complete 与 9 条 Nothing to do。指定的下载失败、超时、证书/TLS 错误模式未命中；这只描述保留片段，不证明所有历史更新成功。
- connection_log.txt：397 行；14 条 IPv6 连通探测超时，33 条 PingWebSocketCM 候选连接 timeout/neterror。候选连接失败不等于每次登录失败，也不能据此认定 IPv6 是根因。
- cef_log.txt：155 行；有网络变化通知、DNS、媒体及 crash_reporting 等组件的警告/错误。出现 crash_reporting 字样不是崩溃次数，本次没有将其报告为游戏崩溃。

历史更新主机包括 `cdn.steamstatic.com` 和上述三个 client-update 主机，观察到 HTTPS 来源。只记录域名与事件分类，没有复制原始日志、URL 查询参数、SteamID、会话或节点信息。

## 9. 尚未确认

1. 旧 CrossOver 的最终版本、Steam 版本、故障时网络设置与卡住阶段的真实日志。
2. 当前应用宝环境是否仍能成功登录；三国杀具体在哪一步失败及错误码。
3. 游戏启动失败是包装器、32 位执行、运行库、CEF、图形、网络还是其他兼容性问题。
4. 新免费引擎的 Steam 更新、登录及真实对局结果。
5. 当前代理对真实 Steam 请求的命中、性能及 MITM 适用范围。

这些未知项作为 P1 的验证输入。下一步按 [P1 最小实验](P1_MINIMAL_EXPERIMENT.md) 执行，不因缺失旧环境而重新安装付费 CrossOver。
