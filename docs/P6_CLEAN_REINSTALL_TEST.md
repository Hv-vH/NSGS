# P6：本机清空后测试个人 DMG

**后续验收与清理：** 用户现已报告本机及其他 Mac 验证通过。下文记录当时的重置和准备流程；其中私有备份与本地 DMG 已在验收后的开发数据清理中删除，不能再按这些本地路径恢复。当前日常应用/游戏保留，后续使用 GitHub Release。见 [最终清理记录](P6_FINAL_CLEANUP.md) 和 [用户验收](evidence/p6-cross-mac-user-acceptance-2026-11-02.json)。

日期：2026-11-02。用户要求将新旧 NSGS 应用及游戏数据全部清理，然后亲自验证刚发布的 DMG。此次授权覆盖原本保留的日常应用和 Application Support 运行目录；Surge、应用宝、系统 Rosetta、Xcode 和源码不在删除范围。

## 重置范围

- `~/Applications/NSGS.app`：0.6.0 新界面。
- 项目 `artifacts/p5-recovery/NSGS.app`：0.4.0 旧界面。
- 项目 `artifacts/p6-recovery/NSGS-0.5.0.app`：0.5.0 旧界面。
- `~/Library/Application Support/NSGS`：两套 NSGS 专用环境、Steam、三国杀、登录态、缓存和使用记录。
- `io.github.Hv-vH.NSGS` 偏好域及其 plist：避免新安装继承旧设置。

检查 `~/Applications`、`/Applications`、桌面、下载及项目产物目录，按 bundle identifier 核对应用归属。NSGS 的缓存、保存窗口状态等标准目录也单独检查；不删除通用 Steam 或腾讯应用宝目录。未发现 NSGS 的 Dock 固定项。

## 新备份与恢复

最新日常环境单独归档到项目 `local-private/p6-recovery/pre-dmg-reset-2026-11-02`。这是本地私有恢复资料，不上传 Git，也不会被首次安装自动读取。

- `daily-runtime.tar.gz`：完整日常 NSGS 目录；保留原目录结构、内部链接和文件模式。
- `old-app-0.4.0.tar.gz`、`old-app-0.5.0.tar.gz`：旧版应用压缩归档，不保留可被系统发现的 `.app` 副本。
- `preferences.plist`：删除前导出的偏好；完整逐文件清单、回执和 `SHA256SUMS` 也只留本地。
- 0.6.0 应用逐文件匹配已核验 DMG，直接从该 DMG 恢复应用即可。

仅在需要回退时恢复；先退出测试环境，保证 `~/Library/Application Support/NSGS` 不存在。若测试已产生新数据，先单独备份，不能将两个目录直接合并或覆盖。校验私有归档后，将 `daily-runtime.tar.gz` 解包到 `~/Library/Application Support`，并按需导入原偏好。已归档的历史项目环境仍按 [原清理说明](P6_CLEANUP_RECOVERY.md)恢复。

## 用户首次安装测试

1. 打开 `dist/releases/0.6.0-rc.1-arm64-dmg/NSGS-0.6.0-rc.1-AppleSilicon.dmg`，将 NSGS.app 拖到 Applications，弹出 DMG，再从 Applications 打开应用。
2. 首次应进入待准备状态；点击「开始三国杀」后，由应用展开运行库并初始化新的标准目录。此时没有继承旧 Steam 登录态或已安装游戏。
3. 按需处理 macOS 对个人 ad-hoc 包的安全提示；遵循 [安装说明](../packaging/INSTALL.md)，不要关闭全局安全机制。
4. Steam 更新后，在本机自行登录并完成 Steam Guard，安装库中的《三国杀》（AppID 1180320）到默认位置；不要发送账号、密码或验证码。
5. 从 NSGS 开始游戏，确认大厅、切页、声音和中文输入；方便时完成一局。
6. 完成后用「结束三国杀」退出，再验证重新开始。遇到卡住或报错，记录发生步骤和窗口表现即可，不发送原始登录日志。

这轮验证本机清空 NSGS 用户数据后的安装流程；本机仍有 Rosetta 和 Xcode，不能据此声称验证了缺少这些系统组件时的首次安装，更不能替代另一台实体 Mac 测试。

执行结果以 [重置证据](evidence/p6-clean-install-reset-2026-11-02.json) 和 STATUS 为准。清理后不会自动重装或初始化，留给用户从 DMG 开始完整操作。

## 已执行结果

三个应用副本与完整标准运行目录均已删除；偏好域已清空，`defaults delete` 留下的空 plist 在确认无键后也已删除。相关进程为零。删除目录原分配量合计 8,521,490,432 字节；这是删除前目录占用，不是净磁盘释放量。

完整日常备份归档 4,301,625,790 字节，35,009 个条目核验通过，SHA-256 `5b85874dec5f9089ab5b53337cf86094e83bef61a70bbd422e44aaf0f440c4de`；两份旧应用各 20 个条目核验通过。当前 DMG 仍为 SHA-256 `b72f944870d4194046283860cffd8b8e8a7df5596195787613fa1ece6688c143`。未自动重装、启动或准备新环境，测试结果待用户实际操作后记录。
