# NSGS：在 Mac 上玩 Steam 三国杀

NSGS 是 Apple Silicon Mac 上的个人三国杀启动器，采用独立 Wine10 + DXMT，不使用虚拟机。用户已经在本机日常游玩，启动、对局、声音、中文输入和 Surge 网络切换均通过实际使用检查。

**0.6.0-rc.1 个人测试 DMG 已交付。** 主窗口只保留「开始三国杀」「结束三国杀」，使用暖纸、墨色与少量金色的书页版式；运行环境、诊断和使用记录放在菜单「工具」中。

![NSGS 原生界面](docs/design/launcher-native.png)

## 下载与安装

从[私有 Release](https://github.com/Hv-vH/NSGS/releases/tag/v0.6.0-rc.1) 下载 `NSGS-0.6.0-rc.1-AppleSilicon.dmg`，拖动 NSGS.app 到 Applications，弹出 DMG 后打开应用。

- 面向 Apple Silicon，应用最低 macOS 15。用户已报告本机重装及其他 Mac 验证通过；其他机器型号和系统版本尚未提供，不能扩大为全部机型保证。
- DMG 自带 Python、Wine10、GStreamer 和 DXMT；运行不需要 Xcode、Homebrew 或 CrossOver。
- 首次点击开始会创建独立环境并从官方获取 Steam；仍需联网更新 Steam、由用户登录并安装《三国杀》（AppID 1180320）。Rosetta 缺失时按 Apple 的流程安装。
- 包中没有账号、Steam 登录态、游戏资源、Surge 配置或节点。既有运行目录继续沿用，新目录安装拒绝覆盖其他环境。
- 当前使用 ad-hoc 签名，没有 Developer ID 公证，首次打开可能出现 macOS 安全提示。请核对来源及哈希，并按[安装说明](packaging/INSTALL.md)操作，不关闭全局安全设置。

DMG 大小 598,773,733 字节，SHA-256：

```text
b72f944870d4194046283860cffd8b8e8a7df5596195787613fa1ece6688c143
```

附件的 `SHA256SUMS` 可校验所有交付文件。本包仅用于所有者自己的 Mac 测试；第三方组件和公开再分发的剩余材料见[组件说明](packaging/COMPONENTS.md)。

## 日常使用

**2026-11-02 最新状态：** 用户确认 DMG 已在本机及其他 Mac 验证通过。开发生成的历史备份、原始日志、临时副本和本地安装包已清理；现用 `/Applications/NSGS.app` 与 Application Support 游戏环境保留，清理后完整性检查通过。详见 [验收后的清理记录](docs/P6_FINAL_CLEANUP.md)。

安装到 Applications 后，日常入口为 `/Applications/NSGS.app`；若选择自己的 `~/Applications`，以实际安装位置为准。

```sh
open /Applications/NSGS.app
```

点击「开始三国杀」，完成对局后点击「结束三国杀」并确认。只关闭启动器窗口会保留游戏；重新点击程序坞图标可以打开主窗口。账号验证始终在 Steam 窗口内自行完成。

日常运行目录为 `~/Library/Application Support/NSGS`，其中的游戏、登录态和本地记录不随 Git 或 DMG 分发。当前运行引擎和网络配置沿用此前通过验收的组合，NSGS 不修改 Surge 或腾讯应用宝环境。

已验证：84 项 Python、13 项 Swift 测试；[发布源码 CI](https://github.com/Hv-vH/NSGS/actions/runs/41383854377)；两份独立空目录的首次准备与 Steam x64 更新；用户确认新环境大厅、切页、声音、中文输入正常；两按钮启动和正常退出；DMG 挂载与签名、逐文件核验。长期对局记录来自之前阶段，本轮未增加未发生的对局或时长。详见[当前状态](docs/STATUS.md)。

## 开发与构建

源码：SwiftUI 主界面、`NSGSCore` 类型与受控服务、Python 环境管理脚本。日常运行与源码目录分离。

```sh
swift test --jobs 2
python3 -B -m unittest discover -s tests -p 'test_*.py'
./script/build_and_run.sh --build-only
```

完整 DMG 使用固定清单中的公共依赖。清理构建缓存后，可从相同依赖版本的已安装应用或 DMG 恢复输入，不需要复制已登录的瓶子：

```sh
python3 -B scripts/restore_distribution_inputs.py --app /Applications/NSGS.app
./script/build_and_run.sh --dmg-build-only
# 在提交源码且工作区干净后：
python3 -B scripts/package_dmg.py
```

`dist/NSGS.app` 是构建输出。`--release-build-only` 和 `package_release.py` 生成的精简 ZIP 保留给 CI / 旧版恢复，不包含完整运行库；跨机测试请用 DMG。

发布源码 commit：`8170956f55efd0a4fb964505f6e01bdedd3b8514`，标签 `v0.6.0-rc.1`。本轮开发分支为 `codex/p6-product-dmg-cleanup`，后续交付记录在该分支持续更新。

## 清理与恢复

开发产物已清理约 12.92 GiB，源码工作区保留约 2.5 MiB。必要资料已保存在私有 GitHub：源码、设计稿、配置、脱敏证据以及 0.6.0-rc.1 / 0.5.0 / 0.4.0 的发行附件；删除本地安装包前，18 个远端附件均已核对大小和 SHA-256。

历史实验、迁移和重装前的私有备份已按用户要求删除，不再保留旧实验登录态回滚；这些数据没有上传。当前日常游戏与登录数据留在 `~/Library/Application Support/NSGS`，不在本轮删除范围。需要重装时从 Release 下载 DMG，自行登录及安装游戏；重新开发时按上方命令从同依赖版应用恢复公共构建输入。

旧项目 `.command` 仅作为历史实验脚本保留，日常使用已安装的 NSGS.app。早期文档中的私有归档恢复路径已经失效，当前恢复方式见 [最终清理与维护](docs/P6_FINAL_CLEANUP.md)。Git 标签不能保存账号数据或阻止 Steam、游戏服务及 macOS 的外部变化。

## 项目记录

- [当前状态与下一步](docs/STATUS.md)
- [P6 界面、个人 DMG 与清理](docs/P6_PRODUCT_DMG.md)
- [项目方案](docs/PROJECT_PLAN.md)、[网络实验](docs/NETWORK_EXPERIMENTS.md)、[协作约定](AGENTS.md)、[Codex 工作方式](docs/CODEX_WORKFLOW.md)
- [P0 调查](docs/P0_REPORT.md)：CrossOver 已卸载，历史表现为 Steam 自更新卡住；不能直接归类为账号认证失败。
- [P1 最小实验](docs/P1_MINIMAL_EXPERIMENT.md)、[性能对照](docs/P1_PERFORMANCE_EXPERIMENT.md)：从失败候选收敛到 Wine10 + DXMT，并由用户完成真实对局。
- [P2 原生启动器](docs/P2_NATIVE_LAUNCHER.md)、[P3 稳定性](docs/P3_STABILITY.md)
- [P4 个人版](docs/P4_PERSONAL_RELEASE.md)、[P5 标准运行目录](docs/P5_MANAGED_RUNTIME.md)

工程成功、进程存在或网页可访问，都不能代替真实 Steam 登录和游戏对局。其他 Mac 的结果只有经过实际启动、游玩和退出测试后，才列入已验证范围。
