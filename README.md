# NSGS：在 Mac 上稳定玩 Steam 三国杀

方案日期：2026-10-27；执行进展更新于 2026-10-29。P1 最小可玩闭环已通过：用户确认完成一局；页面切换与特效仍明显卡顿，流畅度和长期稳定性未通过验收。当前已有隔离运行脚本，尚无 SwiftUI 版 NSGS 应用。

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

`config/` 固定候选来源与 SHA-256；`scripts/prepare_p1.py` 准备项目内运行库；`scripts/p1.py` 管理专用瓶子；`tests/` 验证工具保护边界；[P1 执行记录](docs/P1_REPORT.md) 区分基础执行、Steam 更新、登录和游戏实测。`NSGS.app`、Swift UI 和 Release 仍是未来交付物。

执行 [P1 最小实验](docs/P1_MINIMAL_EXPERIMENT.md) 后：首轮 Wine Staging 11.18 黑屏，WineCX 24.0.7 内部回环连接被拒绝；后续定向 Wine 10.0 已通过双架构测试及用户确认的 Steam 登录。10 月 29 日排除调试器附加干扰、按默认游戏参数重新启动后，用户确认完成一局、可以正常游玩。尚有页面切换与特效卡顿，下一步见 [P1 性能对照](docs/P1_PERFORMANCE_EXPERIMENT.md)。Surge 和应用宝环境保持不变。

已准备候选的查询与启动入口（新克隆需要先运行准备脚本，再 init 和 install-steam）：

```sh
python3 scripts/p1.py --candidate sikarugir10 info
python3 scripts/p1.py --candidate sikarugir10 steam
```

登录由用户在 Steam 窗口自行完成。运行数据、账号登录态与原始日志留在被 Git 忽略的 `prefixes/`、`runtime/`、`evidence/raw/` 中；不要将整个实验目录作为普通文件分享。

本机已准备环境可双击根目录的 **NSGS Steam.command** 或 **NSGS 三国杀.command**。两者固定使用本次完成对局的 Wine10 瓶子；后者从同一 Steam 启动 AppID 1180320。当前验证范围为一局正常完成，不能代替长期稳定性和流畅度验证。
