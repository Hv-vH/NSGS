# NSGS：在 Mac 上稳定玩 Steam 三国杀

方案日期：2026-10-27。当前交付为项目方案与开发交接文档，尚无可运行的 NSGS 应用。

目标：在用户当前的 Apple Silicon Mac 上，通过 Windows 兼容层运行 Steam 版《三国杀》，解决 Steam 登录不稳定的问题，逐步摆脱对付费 CrossOver 运行环境的依赖。

最新调查：**CrossOver 已卸载**，历史问题是 **Steam 启动时自更新卡住**。本机还保留腾讯应用宝的 Steam/三国杀环境；用户报告应用宝的 Steam 网络正常，但三国杀无法启动。两类故障分别验证。

P0 已完成。私有仓库：[Hv-vH/NSGS](https://github.com/Hv-vH/NSGS)；方案基线标签：`baseline-2026-10-27`。

## 阅读顺序

1. [项目方案](docs/PROJECT_PLAN.md)：产品范围、技术路线、架构、里程碑、验收与成本边界。
2. [网络实验计划](docs/NETWORK_EXPERIMENTS.md)：Surge 与 Windows Steam 的分层诊断、对照实验、判定标准。
3. [Codex 推进指南](docs/CODEX_WORKFLOW.md)：Git/GitHub 工作方式、阶段提示词、交付格式。
4. [当前状态](docs/STATUS.md)：实测事实、尚未验证的事项、下一步入口。
5. [调研依据](docs/RESEARCH.md)：官方与项目维护者来源，及其适用边界。
6. [项目协作约定](AGENTS.md)：供后续 Codex 会话读取的持续约束。
7. [P0 调查报告](docs/P0_REPORT.md)：本机事实、安装路径、历史日志边界和未确认项。
8. [P1 最小实验](docs/P1_MINIMAL_EXPERIMENT.md)：基于本机证据更新的执行顺序、具体改动和恢复办法。

## 推荐路线

```mermaid
flowchart TD
    A[记录更新与游戏启动故障] --> B[固定 Surge 验证独立引擎中的 Steam]
    B --> C[验证 32 位三国杀启动]
    B -->|出现网络失败| N[按真实请求做小范围对照]
    N --> B
    C --> D[实际进入三国杀并完成对局]
    D --> E[封装为 SwiftUI 原生启动器]
    E --> F[稳定性测试与可恢复发布]
```

阶段通过以真实运行结果为依据。网页能访问、脚本成功退出、应用能编译，都不能代替 Steam 登录与游戏对局验证。

## 当前文件与未来文件

此目录目前只有方案文件。方案中出现的 `NSGS.app`、Swift 源码、诊断工具、运行引擎清单、测试报告和 Release 都是未来交付物。

下一步执行 [P1 最小实验](docs/P1_MINIMAL_EXPERIMENT.md)：保持现有 Surge 配置，先验证独立免费引擎中的 64 位 Steam 与 32 位游戏；仅在出现对应网络故障时启用小范围对照。
