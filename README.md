# NSGS：在 Mac 上玩 Steam 三国杀

NSGS 是 Apple Silicon Mac 上的个人三国杀启动器，采用独立 Wine10 + DXMT，不使用虚拟机。用户已经在本机日常游玩，启动、对局、声音、中文输入和 Surge 网络切换均通过实际使用检查。

**0.6.0-rc.1 个人测试 DMG 已交付。** 主窗口只保留「开始三国杀」「结束三国杀」，使用暖纸、墨色与少量金色的书页版式；运行环境、诊断和使用记录放在菜单「工具」中。

![NSGS 原生界面](docs/design/launcher-native.png)

## 下载与安装

从[私有 Release](https://github.com/Hv-vH/NSGS/releases/tag/v0.6.0-rc.1) 下载 `NSGS-0.6.0-rc.1-AppleSilicon.dmg`，拖动 NSGS.app 到 Applications，弹出 DMG 后打开应用。

- 面向 Apple Silicon，应用最低 macOS 15。目前实际游戏验证限于本机 M2 / macOS 27，其他实体 Mac 仍待测试。
- DMG 自带 Python、Wine10、GStreamer 和 DXMT；运行不需要 Xcode、Homebrew 或 CrossOver。
- 首次点击开始会创建独立环境并从官方获取 Steam；仍需联网更新 Steam、由用户登录并安装《三国杀》（AppID 1180320）。Rosetta 缺失时按 Apple 的流程安装。
- 包中没有账号、Steam 登录态、游戏资源、Surge 配置或节点。既有运行目录继续沿用，新目录安装拒绝覆盖其他环境。
- 当前使用 ad-hoc 签名，没有 Developer ID 公证，首次打开可能出现 macOS 安全提示。请核对来源及哈希，并按[安装说明](packaging/INSTALL.md)操作，不关闭全局安全设置。

DMG 大小 598,773,733 字节，SHA-256：

```text
b72f944870d4194046283860cffd8b8e8a7df5596195787613fa1ece6688c143
```

附件的 `SHA256SUMS` 可校验所有交付文件。本包仅用于所有者自己的 Mac 测试；第三方组件和公开再分发的剩余材料见[组件说明](packaging/COMPONENTS.md)。

## 本机重装测试与日常使用

**2026-11-02 最新状态：** 按用户要求，已清空三个新旧 NSGS 应用副本、标准运行目录中的全部游戏数据及偏好，尚未重新安装。请从上方 DMG 亲自安装并测试，步骤见 [本机清空后重装](docs/P6_CLEAN_REINSTALL_TEST.md)。私有恢复归档只留本地，不参与新安装。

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

本轮先清理旧项目环境与独立测试目录；随后用户要求本机从 DMG 重装验证，进一步清空现用应用和 Application Support 日常环境。两轮均有本地核验备份，当前没有已安装 NSGS 或标准游戏数据。旧项目 `.command` 入口不再作为日常入口；需要旧实验时，先按[清理与恢复说明](docs/P6_CLEANUP_RECOVERY.md)恢复原路径。

源码、设计稿、脱敏记录及个人 DMG 均在私有 GitHub；含账号的归档只保存在本地 `local-private/p6-recovery`，不能上传。最新日常环境、两份旧应用及偏好另归档到 `local-private/p6-recovery/pre-dmg-reset-2026-11-02`。0.5.0 旧发行包也保留在 [v0.5.0](https://github.com/Hv-vH/NSGS/releases/tag/v0.5.0)。Git 标签不能替代账号数据备份，也不能阻止 Steam、游戏服务或 macOS 的外部变化。

## 项目记录

- [当前状态与下一步](docs/STATUS.md)
- [P6 界面、个人 DMG 与清理](docs/P6_PRODUCT_DMG.md)
- [项目方案](docs/PROJECT_PLAN.md)、[网络实验](docs/NETWORK_EXPERIMENTS.md)、[协作约定](AGENTS.md)、[Codex 工作方式](docs/CODEX_WORKFLOW.md)
- [P0 调查](docs/P0_REPORT.md)：CrossOver 已卸载，历史表现为 Steam 自更新卡住；不能直接归类为账号认证失败。
- [P1 最小实验](docs/P1_MINIMAL_EXPERIMENT.md)、[性能对照](docs/P1_PERFORMANCE_EXPERIMENT.md)：从失败候选收敛到 Wine10 + DXMT，并由用户完成真实对局。
- [P2 原生启动器](docs/P2_NATIVE_LAUNCHER.md)、[P3 稳定性](docs/P3_STABILITY.md)
- [P4 个人版](docs/P4_PERSONAL_RELEASE.md)、[P5 标准运行目录](docs/P5_MANAGED_RUNTIME.md)

工程成功、进程存在或网页可访问，都不能代替真实 Steam 登录和游戏对局。其他 Mac 的结果只有经过实际启动、游玩和退出测试后，才列入已验证范围。
