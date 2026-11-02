# NSGS：在 Mac 上稳定玩 Steam 三国杀

**P6 个人测试版正在交付：** 已将主界面改为暖纸/墨色的「开始三国杀」「结束三国杀」两按钮。Apple Silicon DMG 内置独立 Python 和 Wine10 + DXMT 运行库，新 Mac 首次点击开始会准备自己的运行目录，再由用户在 Steam 完成登录及游戏下载。独立新目录已通过用户确认的大厅、切页、声音和中文输入；其他实体 Mac 尚待测试。安装流程、签名边界与恢复见 [安装说明](packaging/INSTALL.md)，实现及当前验收见 [P6](docs/P6_PRODUCT_DMG.md) 和 [STATUS](docs/STATUS.md)。以下 0.5.0 内容保留为上一版基线。

跨机测试应使用 Release 中的 `AppleSilicon.dmg`。本仓库的精简 ZIP 构建入口保留用于 CI 和旧版恢复，不等同于带运行库的 DMG。完整候选构建入口是 `./script/build_and_run.sh --dmg-build-only`；准备依赖与重建步骤见 P6。

方案日期：2026-10-27；执行进展更新于 2026-11-02。**本机功能验收通过，P5 标准运行目录验证完成，0.5.0 个人版已交付。** 用户确认此前 12 次成功冷启动、10 局累计约 181 分钟，声音和中文输入正常，并完成其他账号登录、账号切换、Surge 节点切换与网络中断的功能验收。此前 P4 安装候选版另通过大厅、正常退出和旧应用恢复；本轮 P5 验证新目录大厅、音效/输入、按 prefix 退出及保留原目录恢复。记录口径见 [P3 台账](docs/P3_STABILITY.md)，原 0.4.0 交付见 [P4 个人版](docs/P4_PERSONAL_RELEASE.md)，新目录与恢复见 [P5](docs/P5_MANAGED_RUNTIME.md)。具体认证连接、恢复耗时和自动/手动恢复方式未采集，其他 Mac 尚未实测。

目标：在用户当前的 Apple Silicon Mac 上，通过 Windows 兼容层运行 Steam 版《三国杀》，解决 Steam 登录不稳定的问题，逐步摆脱对付费 CrossOver 运行环境的依赖。

最新调查：**CrossOver 已卸载**，历史问题是 **Steam 启动时自更新卡住**。本机还保留腾讯应用宝的 Steam/三国杀环境；用户报告应用宝的 Steam 网络正常，但三国杀无法启动。两类故障分别验证。

P0 已完成。私有仓库：[Hv-vH/NSGS](https://github.com/Hv-vH/NSGS)；方案基线标签：`baseline-2026-10-27`。

## 本机使用

直接打开 `/Users/pengqiangxu/Applications/NSGS.app`，点击“开始游戏”。需要登录时，在 Steam 窗口自行完成账号验证。结束对局后使用应用中的“结束运行”；只关闭启动器会保留游戏。运行环境页面可在退出当前会话后切换到原版回退，诊断页面可导出不含账号及原始日志的摘要。

```sh
open "/Users/pengqiangxu/Applications/NSGS.app"
```

**0.5.0 本机个人版**使用已验证的 `/Users/pengqiangxu/Library/Application Support/NSGS/`，日常运行数据已独立于源码目录。保留这个目录中的 `runtime/`、`prefixes/`、`config/` 和 `local-private/`。原项目内的两套环境仍作为恢复副本；未经单独确认不要删除。`.app` 不包含引擎、游戏或登录态。当前依赖 Xcode 提供的 `/usr/bin/python3`，签名为本机 ad-hoc，未做 Developer ID 公证。其他机型与系统没有游戏实测。0.5.0 安装包及校验文件在 `dist/releases/0.5.0-arm64/`，也可从[私有 Release](https://github.com/Hv-vH/NSGS/releases/tag/v0.5.0) 获取，操作说明见 [安装与恢复](packaging/INSTALL.md)。

在“诊断与恢复 → 使用记录”可确认大厅、记录一局的实际时长、声音和中文输入，或记录启动异常/掉线。未知时长请留空，程序不会把后台存活时间算作对局。P3 的验收口径与历史记录见 [稳定性台账](docs/P3_STABILITY.md)。

## 开发与构建

可用 Xcode 打开 `Package.swift`。Codex 的 Run 按钮和终端共用同一入口：

```sh
./script/build_and_run.sh              # 构建并打开真正的 .app
./script/build_and_run.sh --build-only # 只构建
./script/build_and_run.sh --verify     # 构建、打开并检查启动器进程
./script/build_and_run.sh --release-build-only # 优化构建，可放在其他位置的启动器
/usr/bin/python3 -B scripts/package_release.py # 干净源码提交后生成版本包与校验值
swift test --jobs 2
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

构建输出为 `dist/NSGS.app`，构建只重启本项目启动器，保留正在运行的游戏。`--verify` 的进程检查不能代替可见界面或真实对局；本轮两者均已另行实测。SwiftUI 调用包内固定服务，复用 P1 唯一的 Wine 启动/退出实现，详情见 [P2 设计与验收](docs/P2_NATIVE_LAUNCHER.md)。

## 阅读顺序

1. [项目方案](docs/PROJECT_PLAN.md)：产品范围、技术路线、架构、里程碑、验收与成本边界。
2. [网络实验计划](docs/NETWORK_EXPERIMENTS.md)：Surge 与 Windows Steam 的分层诊断、对照实验、判定标准。
3. [Codex 推进指南](docs/CODEX_WORKFLOW.md)：Git/GitHub 工作方式、阶段提示词、交付格式。
4. [当前状态](docs/STATUS.md)：实测事实、尚未验证的事项、下一步入口。
5. [调研依据](docs/RESEARCH.md)：官方与项目维护者来源，及其适用边界。
6. [项目协作约定](AGENTS.md)：供后续 Codex 会话读取的持续约束。
7. [P0 调查报告](docs/P0_REPORT.md)：本机事实、安装路径、历史日志边界和未确认项。
8. [P1 最小实验](docs/P1_MINIMAL_EXPERIMENT.md)：基于本机证据更新的执行顺序、具体改动和恢复办法。
9. [P2 本机启动器](docs/P2_NATIVE_LAUNCHER.md)：原生应用、会话保护、构建与验收边界。
10. [P3 稳定性验证](docs/P3_STABILITY.md)：会话记录、实测台账、网络采样与恢复。
11. [P4 个人版](docs/P4_PERSONAL_RELEASE.md)：发布包、安装目录、版本校验与恢复。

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

## 当前实现与 P1 入口

`Sources/NSGS/` 是 SwiftUI 应用，`Sources/NSGSCore/` 负责类型、状态策略、受控服务调用和诊断白名单。`config/` 固定来源与 SHA-256；`scripts/prepare_p1.py` 准备项目内运行库；`scripts/p1.py` 管理专用瓶子；`scripts/launcher_service.py` 为应用提供固定 JSON 接口；`tests/` 验证保护边界。公开发行包和新机器安装流程仍是后续交付物。

执行 [P1 最小实验](docs/P1_MINIMAL_EXPERIMENT.md) 后：首轮 Wine Staging 11.18 黑屏，WineCX 24.0.7 内部回环连接被拒绝；后续定向 Wine 10.0 已通过双架构测试及用户确认的 Steam 登录。10 月 29 日排除调试器附加干扰、按默认游戏参数重新启动后，用户确认完成一局，但切页和特效卡顿。随后独立 DXMT 副本通过单局及重启，用户确认明显更流畅，见 [P1 性能对照](docs/P1_PERFORMANCE_EXPERIMENT.md)。Surge 和应用宝环境保持不变。

以下查询与启动命令用于本机已经准备好的环境。新克隆应先按 P1 最小实验准备 Wine10、初始化并登录，再按性能文档准备 renderer 和独立副本，不能直接假设运行目录已存在：

```sh
python3 scripts/p1.py --candidate sikarugir10-dxmt info
python3 scripts/p1.py --candidate sikarugir10-dxmt steam
```

登录由用户在 Steam 窗口自行完成。运行数据、账号登录态与原始日志留在被 Git 忽略的 `prefixes/`、`runtime/`、`evidence/raw/` 中；不要将整个实验目录作为普通文件分享。

以下是保留的 P1 项目内入口，仍操作旧项目 prefix，**不会跟随应用的标准运行目录设置**。日常请打开已安装的 NSGS.app；需要恢复旧副本时，先确认新目录会话已经退出，再使用 **NSGS Steam.command** 或 **NSGS 三国杀.command**。两者已切换至通过本轮复验的 Wine10 + DXMT 瓶子；后者从同一 Steam 启动 AppID 1180320。这不是从空仓库直接运行的安装流程，新机器仍需准备引擎、瓶子并自行登录。

10 月 29 日独立 **DXMT 0.74 副本**的双架构执行通过，真实游戏进程已加载新的 x86 D3D11/DXGI/Metal 桥接库。用户确认切页和特效明显更流畅、完成一局，正常退出后重启也能回到大厅且仍然流畅。这是 P1 阶段的主观体验与实际对局证据，没有 FPS/帧时间测量；后续 P3 本机稳定性已另行验收。

| 用途 | 本机双击入口 |
| --- | --- |
| 项目内恢复启动：Wine10 + DXMT | `NSGS 三国杀.command` |
| 退出项目内副本及清理其残留 | `NSGS 退出.command` |
| 回退到较慢的原图形组合 | `NSGS 原版三国杀.command` |
| 退出原图形组合 | `NSGS 原版退出.command` |

先结束对局，再用对应退出入口。窗口关闭可能留下后台进程；`quit` 会先请求当前瓶子内的 Steam 正常关闭，超时后仅停止该瓶子；如果只剩后台助手则直接清理，不重新启动 Steam。一次只运行一个组合。恢复原版：先用 `NSGS 退出.command` 退出，再打开 `NSGS 原版三国杀.command`，无需改 Surge 或删除副本。`NSGS 性能实验.command` / `NSGS 性能实验退出.command` 保留为同一 DXMT 组合的实验别名。
