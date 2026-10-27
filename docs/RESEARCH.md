# 调研依据与判断边界

核验日期：2026-10-27。以下链接用于支持技术选型，不代表这些项目已经在本机通过游戏测试。本机调查的最新结果见 [P0 报告](P0_REPORT.md)；其中包含用户对故障阶段的后续澄清。

## 1. 目标游戏

[Steam 官方商店：三国杀，AppID 1180320](https://store.steampowered.com/app/1180320/?l=schinese)

商店当前提供 Windows 系统需求，含旧版 Windows/DirectX 信息。方案以此作为目标线索，本地 AppID 与当前可执行文件仍需核验。不能从旧的最低配置推导现代 Steam 的完整依赖。

## 2. Wine 与 macOS 构建

[Wine 官方镜像 README](https://github.com/wine-mirror/wine/blob/master/README.md)

Wine 提供 Windows 可执行文件加载和 API 实现，支持 macOS，项目声明使用 GNU LGPL。NSGS 据此选择兼容层方向；具体构建和附加组件的适用条件仍需分别核对。

[Gcenx macOS Wine builds](https://github.com/Gcenx/macOS_Wine_builds)

维护者说明其包支持 32/64 位 Windows 二进制，提供 stable/devel/staging 路线。已读取的构建参数包含 x86_64 macOS 目标；这使 Apple Silicon 上的运行翻译依赖成为必须验证的事项。

[Gcenx releases](https://github.com/Gcenx/macOS_Wine_builds/releases)

本次接口返回的最近条目为 11.18（2026-09-25）、11.17、11.16，条目列出 GStreamer 等依赖，且资产带有 SHA-256。这个列表是调查快照，不是最终引擎版本选择；也不证明最新版本对 Steam 最兼容。

## 3. 其他运行工具

[Sikarugir 官方仓库](https://github.com/Sikarugir-App/Sikarugir)

本次核验仓库未归档，README 声明 macOS 14.6 起支持，Apple Silicon 需要 Rosetta 2，并对图形后端及不同组件许可作了区分。其部分组件不在 LGPL 覆盖范围内，因此不能把整个工具视作可直接改名重发的全开源启动器。兼容性比较可使用用户正常安装的官方工具。

[Whisky 官方仓库](https://github.com/Whisky-App/Whisky)

GitHub 仓库接口返回 `archived: true`。不选为长期维护的默认基础。

[Valve Proton 官方仓库](https://github.com/ValveSoftware/Proton)

官方 README 将 Proton 定义为让 Windows 游戏在 Linux 下运行的工具。标准 Proton 不作为直接用于 macOS Steam 的现成方案。

## 4. Surge 官方机制

[How Surge Works](https://manual.nssurge.com/getting-started/how-surge-works.html)

区分系统代理、本地代理监听和 VIF；macOS 增强模式使用 VIF 接管不遵循系统代理的连接。方案据此设计“是否接管”和“命中哪个出口”两层验证。

[Process Rules](https://manual.nssurge.com/rules/process.html)

进程规则可匹配可执行文件名、绝对路径或应用目录前缀。必须以真实观测决定 Wine/Steam 的匹配方式，不能只看 Windows 中显示的进程名。

[HTTP API](https://manual.nssurge.com/tools/http-api.html)

文档列出增强模式/系统代理等状态查询和修改入口，鉴权使用 `X-Key`。NSGS 将 API 设为可选能力，不假设用户已经启用，不复制示例中的对外监听配置。

## 5. Apple Rosetta 支持边界

[Apple：Using Intel-based apps on a Mac with Apple silicon](https://support.apple.com/en-us/102527)

Apple 说明 macOS 27 及以前可用通用 Rosetta；macOS 28 起保留范围限于某些依赖 Intel 框架的旧游戏。不能据此推断通用 Wine 启动器及其 Windows Steam 链路一定继续受支持。

方案因此只承诺经过实测的系统组合，并保留引擎替换接口。首版仍需核验本机 Rosetta 实际运行状态。

## 6. Codex 官方工作方式

[Codex environments](https://learn.chatgpt.com/docs/environments/modes)

Local/Worktree 可在本机运行，Cloud 不自动获得本机文件、进程和网络访问。NSGS 的实机验证安排在本机。

[Custom instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

Codex 在工作前读取适用的 AGENTS.md。项目提供该文件以保存目标与协作约定。

[Worktrees](https://learn.chatgpt.com/docs/environments/git-worktrees)

Git worktree 为代码提供独立工作目录。方案推导：代码隔离不会复制或隔离全局 Surge 设置与外部 prefix，因此本项目的网络实验需要单一执行者和独立运行数据。

## 7. 本轮证据边界

- 来源陈述：上述官方或维护者页面的功能与状态。
- 本机事实：STATUS.md 中记录的只读命令与应用元数据。
- 用户报告（P0 更新）：CrossOver 已卸载，历史故障为 Steam 自更新卡住；应用宝 Steam 网络正常但三国杀无法启动。
- 设计判断：推荐 Wine + SwiftUI + Surge 集成，按阶段验证。
- 未证实：登录故障根因、免费运行引擎兼容性、真实对局表现、macOS 28 可用性。
