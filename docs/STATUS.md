# 当前状态与交接

最后更新：2026-10-28（Asia/Shanghai）。

## 当前阶段

**P0 已完成；P1 已通过用户确认的 Steam 登录，已安装并检测到 32 位游戏进程，正在等待大厅与真实对局验证；P2–P4 未执行。** 已有专用运行脚本、双击入口和三个隔离候选目录，尚无 SwiftUI 应用。游戏可玩性尚未通过验收。

P1 工作分支：`spike/wine-runtime`。首轮两候选的 x64/x86 冒烟均通过，当前 x64 Steam 均完成更新。Wine Staging 11.18 在默认与软件渲染下均黑屏（用户确认）；WineCX 24.0.7 的内部回环 TCP 连接成功后被 Steam 拒绝，未到达可用登录界面。两组失败现场已停止并保留。用户在 10 月 28 日要求继续后，按明确失败签名新增一次 Sikarugir Wine 10.0 定向比较，使用第三个全新 prefix，详见更新后的 P1 最小实验。

**当前活动候选：`wine-10.0 (Sikarugir)` / revision 6。** x86/x64 冒烟通过；64 位 Steam manifest 1792618285 更新完成，与前两候选相同版本。10 月 28 日 09:56 启动后，内部回环连接不再被拒绝，`steamui_login.txt` 出现登录界面初始化记录。这是日志证据，E3 的通过以随后用户确认正常登录为依据。第一次 win32 更新后的自动重启曾停留，保存日志并只重启该瓶子后继续成功；自动恢复尚未解决。

**后续用户确认：已登录 Steam 主界面，三国杀已安装。** 本轮核验活动 wineserver 属于 Wine10，游戏 manifest 位于 `prefixes/p1-steam-sikarugir10`，AppID 1180320 / BuildID 16156974 / StateFlags 4，Steam 为 x64，游戏与 CEF 为 x86。Steam 日志记录 10:13:27 启动，进程工作目录也确认属于这个新瓶子；本轮未重复启动。见 [游戏启动记录](evidence/p1-game-launch.json)。同时到达的旧问答反馈没有对应新的 CX24 运行证据，因此登录通过记录归于本轮实际活动的 Wine10 环境。

本轮授权准备独立引擎和瓶子，保持 Surge；没有修改应用宝、系统网络或安装系统级 GStreamer。运行文件与原始日志均被 Git 忽略。详见 [P1 执行记录](P1_REPORT.md)。

10 月 28 日复核：应用宝 12,873 项目录元数据与 4 个关键文件内容哈希均与实验前一致；Surge system-proxy、enhanced-mode、MITM 仍为 On，模式仍为 rule。见 [保留校验](evidence/p1-preservation-2026-10-28.json)。上一轮额度导致的一次审批检查未执行，本轮已通过原审批流程重新完成，不是剩余阻塞。

私有仓库：[Hv-vH/NSGS](https://github.com/Hv-vH/NSGS)，主分支 `main`。方案基线 commit：`e8967bbc4264768a562127171743e3135ba67644`，标签 `baseline-2026-10-27`。P0 调查文档另作提交，并由 `p0-complete-2026-10-27` 标签标识；最终交付时核对远端 hash。

## 用户最新确认

- 目标是在 Mac 上玩 Steam 版《三国杀一将成名》。
- 排除虚拟机路线。
- **CrossOver 已卸载。** 以前 Steam 启动时自更新经常卡住，需要关掉重开多次；尚未证明是账号认证故障。
- **应用宝启动 Steam 没有网络问题，但无法启动三国杀。** 用户怀疑兼容性，本轮尚未验证原因。
- 使用 Surge；P1 已授权准备新引擎和新瓶子，先保持当前 Surge 配置，并要求不修改应用宝环境。
- 按标准软件开发方式推进，使用本机 Xcode、Git 和已连接的 GitHub。

## 已核验事实

| 项目 | 结果 |
| --- | --- |
| 工作目录 | `/Users/pengqiangxu/AWork/Codex/NSGS` |
| 电脑 | Apple M2、8 GiB 内存、Mac14,2 |
| 系统 | macOS 27.0.1 / 26A434 / arm64 |
| 工具链 | Xcode 27.1 / 27A9275；Git 2.54.0 |
| Rosetta | x86_64 uname 探测通过，未执行 Wine 或游戏 |
| 磁盘 | 调查时约 59.6 GiB 可用 |
| CrossOver | 主程序未找到；标准瓶子与日志目录为空；历史 FirstRunVersion 为 26.0.0.39794，不代表卸载前最终版本 |
| 应用宝 | 程序 0.8.3；引擎包 1.2.5（727），该包版本不是 Wine 上游版本 |
| 现有 Steam | 应用宝 prefix 内，x64，文件版本 10.96.30.42，win64 package manifest version 1788652215 |
| 三国杀 | AppID 1180320，BuildID 16156974；Sgsc10th.exe 为 x86，文件版本 2.5.87.0；CEF/接口组件同为 x86 |
| Surge | 6.10.0（12500）；系统代理 On，增强模式 On，rule，MITM On；HTTP/HTTPS 127.0.0.1:6152 |
| 静态规则推演 | 三个 Steam 更新域名选择代理；没有建立真实连接，不能代替实际请求证据 |
| GitHub | 创建前无同名仓库；已创建 private Hv-vH/NSGS，main，当前账号 ADMIN |

硬件、进程与代理初始查询受沙箱限制，已在适当权限下重试成功。详细路径、命令来源和日志边界见 [P0 报告](P0_REPORT.md)，脱敏机器可读快照见 [P0 JSON](evidence/p0-2026-10-27.json)。

上述表格和历史日志段落记录 P0 基线。P1 已由用户登录独立 Steam、安装并启动游戏；未修改系统网络/Surge/已有应用宝瓶子，日志分析仅输出脱敏摘要。

## 历史日志边界

只读查看了应用宝环境中 10 月 9–10 日的 Steam 日志，不是 CrossOver 日志。bootstrap 保留片段包含校验完成/无需更新记录；连接日志含 IPv6 探测与 CM 候选连接超时。它们不能证明旧 CrossOver 根因，也不能直接证明当前无法登录。

原始日志、Steam 账号信息、节点地址、Surge 完整配置和密钥未复制到项目或提交到 Git。

## 下一步

继续 [P1 最小实验](P1_MINIMAL_EXPERIMENT.md)：

1. 核对当前游戏窗口是否进入大厅；CPU 占用或进程存在不能单独判定成功/失败。
2. 若未进入大厅，收集首个失败模块、游戏/CEF 错误和对应窗口表现，再做最小改动。
3. 进入大厅后，由用户完成至少一场完整对局，反馈画面、中文、音频和掉线情况。未对局不标记 P1 完成。
4. 仅在真实请求出现对应网络失败时，再做最小网络对照；目前没有改 Surge 的依据。

入口：项目根目录 `NSGS Steam.command`、`NSGS 三国杀.command`。命令等价于 `python3 scripts/p1.py --candidate sikarugir10 steam` / `game`。正常退出用 `shutdown`；无响应时 `stop` 仅停止该瓶子并等待退出。运行目录与原始日志不进入 Git。

## 仍未知

旧 CrossOver 的完整版本/现场、应用宝游戏启动失败的具体原因、当前真实 Steam 请求命中与 MITM 范围、新引擎兼容性、实际对局稳定性。

## 后续每轮更新

记录实际完成项、对应 commit/报告、实验通过或失败原因、待用户操作项和下一项最小任务。未经执行的计划保持“待验证”。
