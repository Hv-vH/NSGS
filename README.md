# NSGS：在 Mac 上稳定玩 Steam 三国杀

方案日期：2026-10-27。当前交付为项目方案与开发交接文档，尚无可运行的 NSGS 应用。

目标：在用户当前的 Apple Silicon Mac 上，通过 Windows 兼容层运行 Steam 版《三国杀》，解决 Steam 登录不稳定的问题，逐步摆脱对付费 CrossOver 运行环境的依赖。

最新需求：用户使用 **Surge**，主要故障是 **CrossOver 中的 Windows Steam 经常无法登录**。因此优先完成登录链路诊断和免费运行环境验证，再开发原生启动器。

## 阅读顺序

1. [项目方案](docs/PROJECT_PLAN.md)：产品范围、技术路线、架构、里程碑、验收与成本边界。
2. [网络实验计划](docs/NETWORK_EXPERIMENTS.md)：Surge 与 Windows Steam 的分层诊断、对照实验、判定标准。
3. [Codex 推进指南](docs/CODEX_WORKFLOW.md)：Git/GitHub 工作方式、阶段提示词、交付格式。
4. [当前状态](docs/STATUS.md)：实测事实、尚未验证的事项、下一步入口。
5. [调研依据](docs/RESEARCH.md)：官方与项目维护者来源，及其适用边界。
6. [项目协作约定](AGENTS.md)：供后续 Codex 会话读取的持续约束。

## 推荐路线

```mermaid
flowchart TD
    A[记录当前环境与登录故障] --> B[验证 Surge 接管和 Steam 登录路径]
    B --> C[在独立 Wine 环境中运行 Windows Steam]
    C --> D[实际进入三国杀并完成对局]
    D --> E[封装为 SwiftUI 原生启动器]
    E --> F[稳定性测试与可恢复发布]
```

阶段通过以真实运行结果为依据。网页能访问、脚本成功退出、应用能编译，都不能代替 Steam 登录与游戏对局验证。

## 当前文件与未来文件

此目录目前只有方案文件。方案中出现的 `NSGS.app`、Swift 源码、诊断工具、运行引擎清单、测试报告和 Release 都是未来交付物。

下一步建议执行 P0：建立 Git/GitHub 基线、做只读环境调查并形成具体的 P1 实验任务。可直接使用 [Codex 推进指南](docs/CODEX_WORKFLOW.md) 中的 P0 提示词。
