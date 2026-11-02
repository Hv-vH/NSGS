# P6：日常界面、个人测试 DMG 与清理

**最终状态（2026-11-02）：** 用户报告本机重装与其他 Mac 验证通过；随后要求清理全部开发生成数据。历史私有备份、原始日志和本地安装包副本已清除，日常 `/Applications/NSGS.app` 与 Application Support 游戏目录保留。源码与发行附件已在 GitHub，详见 [最终清理与维护](P6_FINAL_CLEANUP.md)。下文是开发与首次交付时的历史记录，不代表旧备份仍存在。

日期：2026-11-02。用户报告已经长期日常游玩，暂无错误；本轮不补造局数或时长。

## 已确认范围

- 默认书页版式，暖纸、墨色、少量金色；主窗口只保留「开始三国杀」「结束三国杀」。可交互 v0 已经用户确认，见 [设计约定](design/brand-spec.md)。
- 其他机器均为 Apple Silicon，具体 macOS 版本尚未提供。应用最低版本暂沿用 macOS 15；其他机器仍需实测，不能把本机结果扩大为全部 M 系列保证。
- 无 Developer ID 账号，做个人测试 DMG，采用本地 ad-hoc 签名，不承诺首次打开没有系统安全提示。
- 源码与适合分发的产物保存到私有 Hv-vH/NSGS。Steam 登录态、prefix、原始日志及代理配置不上传。

## 实现顺序与验收

1. 原生 SwiftUI 重构：小窗口与深浅外观；辅助功能通过工具菜单访问。保留操作标识、快捷键、退出确认、会话归属和诊断能力。
2. 取消日常运行对 Xcode Python 的依赖。采用 Astral 官方、版本与 SHA-256 锁定的 Apple Silicon CPython，随应用携带许可文本；构建用 Python 和用户运行用 Python 分开。
3. 准备不含账号的运行载荷，仅含既有 Wine10、GStreamer 和 x86 DXMT；不打包当前 Steam/三国杀用户目录。新机首次运行创建自己的环境，官方获取 Steam，用户自行登录并安装游戏。
4. 首次安装具备目录归属校验、有限写入范围、校验后解包、明确失败状态和可重试/恢复路径；已有标准运行目录直接沿用，不覆盖。
5. 生成 DMG、安装说明、组件来源/许可说明和哈希。做应用包校验、独立空目录准备与双架构执行，再做安装/启动回归；跨实体 Mac 留为用户测试，Rosetta 缺失路径单独说明。
6. 远端源码与发布附件校验后，再删除可再生缓存和已归档的重复输出。现用 `~/Applications/NSGS.app` 与 `~/Library/Application Support/NSGS` 保留；含账号的旧 prefix 需明确对象及可用本地备份后才能删除。

## 恢复

- 开发在 `codex/p6-product-dmg-cleanup`；基线 `839164d`，已验证发布为 `v0.5.0`。
- 界面开发只更新项目 `dist/NSGS.app`，正式安装前保留旧应用归档。
- 运行引擎/图形配置保持原固定组合。新环境准备只能作用于新的专用目录；失败不得覆盖现有已准备环境。
- 清理前记录精确路径、类别、大小、恢复来源和实际删除结果。Git 标签不能替代含账号 prefix 的备份。

## 当前进展

- 两轮设计确认完成；原生两按钮界面构建及可见界面检查通过，工具菜单提供运行环境和诊断入口，跟随系统深浅外观。
- CPython 3.13.18 / 20261026 官方 arm64 stripped 归档已下载，SHA-256 匹配官方 release 的 `8392b6ea51d94391befb2c31ebe75463f045d0b69dfcf5e1bb3234e1f5fa3405`；已经随候选包携带，并实际使用其解释器执行首次安装。10 个 Mach-O 签名核验通过，完整发行归档的 20 份许可证另行携带。
- 运行载荷 556,536,062 字节，展开 1,585,735,616 字节；6,292 个条目、238 个内部链接，来自固定运行库子树。载荷 SHA-256 `580910036668e1196ac3bac1696caa592f957efa36b226fc8c6ffa0a63c8cda2`。应用文件白名单核验 1,703 项，不包含账号路径。
- 第一份独立空目录 `artifacts/p6-clean-install` 已完成双架构执行、官方下载并安装 Steam。实测重现 win32 初段更新完成后仍驻留的衔接问题；补入仅识别「Installing update + win32 + 最后 Shutdown」的一次专属 prefix 重启，实际完成 x64 更新。没有把更新阶段称为登录失败，也没有改 Surge。
- 用户已在这份新环境完成 Steam 登录和游戏下载；从新原生界面启动后，用户确认大厅、切页、声音、中文输入正常。本轮没有增加完整对局数或时长。进程映射显示游戏及 DXMT 全部来自新目录，旧运行目录映射为 0，见 [新安装证据](evidence/p6-fresh-install-2026-11-02.json)。
- 当前 84 项 Python、13 项 Swift 测试通过。新界面的应用内结束已通过，记录为 `normal_shutdown`，全部测试 prefix 进程归零，界面回到「已就绪」。第二份空目录也已自动完成 x64 更新，仅一次识别到更新完成后的专属重启，无人工重开；180 秒观察结束时仍在更新，随后架构核验通过，见 [第二次准备证据](evidence/p6-bootstrap-repeat-2026-11-02.json)。DMG 发布与授权清理均已完成，具体数据见下方交付记录。
- 已逐文件备份已安装的 0.5.0 到 `artifacts/p6-recovery/NSGS-0.5.0.app`（14 个文件一致）。正式应用已从完整 DMG 安装到原日常入口；标准运行目录及其保存设置保持原样。

## 构建输入与再生成

完整包使用 `config/distribution-python.json` 固定的官方解释器归档及 full 归档中的许可元数据；`scripts/distribution_payload.py` 负责受限解包/打包，`scripts/prepare_distribution.py` 对 Python 签名并固定 `config/distribution-assets.json` 清单。运行库来源与准备仍按 P1 固定引擎、GStreamer 和 x86 DXMT 配置，不能从已登录 prefix 制作模板。`scripts/build_bundle.py --standalone` 只接受清单一致的材料。

`./script/build_and_run.sh --dmg-build-only` 构建完整、可迁移的候选应用；源码提交干净后运行 `python3 -B scripts/package_dmg.py`，创建只读 DMG，重新挂载并核对包内文件及签名后输出 manifest 与 SHA256SUMS。源文件指纹、实际打包 commit 和外部组件 SHA 各自保留，不声称不同工具链的二进制逐字节一致。

清理缓存后，仅修改启动器源码的开发者可从已安装或 DMG 中的同依赖版 NSGS.app 恢复构建输入：`python3 -B scripts/restore_distribution_inputs.py --app /path/to/NSGS.app`。脚本只读取固定清单中的 Python、许可和压缩运行库，校验后复制到新的 `artifacts/distribution`；拒绝覆盖已有目录，不读取任何 prefix 或运行目录。随后正常构建即可，不必为恢复构建缓存重新登录 Steam。

## 来源与范围

- [Astral 发行版与运行说明](https://docs.astral.sh/python-build-standalone/running/)：独立可迁移解释器及许可材料说明。
- [DXMT 系统要求](https://github.com/3Shain/dxmt/wiki/Device-System-Runtime-Specifications)：上游最低 macOS 14、推荐 15；本项目继续以应用最低 15 为候选，不据此替代真实对局验证。
- [Apple Developer ID](https://developer.apple.com/developer-id/)：正常外部分发的签名、公证路径；本轮按用户选择交付个人测试包。
- [Apple Rosetta 说明](https://support.apple.com/en-us/102527)：新机可能需要系统安装 Rosetta，用户自行确认；不自动接受许可或关闭系统安全设置。

## 清理准备

四个旧项目 prefix 已在空闲状态归档到本地私有 `local-private/p6-recovery/old-prefixes-2026-11-02.tar.gz`，47,751 个条目逐项核验，源在归档期间未变化。归档 5,787,005,027 字节，SHA-256 `48b2a02d29b3268e7937d8684c5f458a96920d22f8a65cd46d5509a1851f0065`。这份归档含账号数据，不上传 GitHub；用户随后已针对四个旧 prefix、旧 runtime 与两个测试目录明确同意删除；执行前再次核验源清单、备份 SHA 与空闲状态，已完成清理。备份核验为归档逐文件读取比对，没有宣称执行过整套账号恢复。

构建输入恢复脚本已用实际完整应用复制并核验 Python、许可、运行载荷及清单；84 项 Python 测试包含输入被改动、目标链接跳转及已有目录保护。首份实现 commit `7da5b52` 的 [GitHub CI](https://github.com/Hv-vH/NSGS/actions/runs/41377784444) 全部通过。

## 最终交付与清理结果

- 标签 `v0.6.0-rc.1`，构建源码 `8170956f55efd0a4fb964505f6e01bdedd3b8514`，84 项 Python / 13 项 Swift 测试及 [源码 CI](https://github.com/Hv-vH/NSGS/actions/runs/41383854377) 通过。发布后收尾只更新文档、设计截图和证据，没有改变该应用的运行代码。
- [私有 Release](https://github.com/Hv-vH/NSGS/releases/tag/v0.6.0-rc.1) 六个附件均与本地大小及 SHA 一致。DMG 598,773,733 字节，SHA-256 `b72f944870d4194046283860cffd8b8e8a7df5596195787613fa1ece6688c143`，本地位于 `dist/releases/0.6.0-rc.1-arm64-dmg/`。见 [发布证据](evidence/p6-release-2026-11-02.json)。
- 应用已从该 DMG 安装到 `~/Applications/NSGS.app`，逐文件、签名和界面检查通过。旧 0.5.0 应用恢复副本保留，日常 Application Support 环境完整性通过。见 [安装](evidence/p6-installed-2026-11-02.json) 与 [清理后检查](evidence/p6-post-cleanup-2026-11-02.json)。
- 删除前分配量合计约 23.8 GiB：构建缓存与重复应用约 2.9 GiB，明确授权的旧环境/独立测试约 20.9 GiB。日常应用与环境不在删除范围。归档约 8.3 GiB 只留本地，不能把它当作 GitHub 已保存的账号资料。精确字节数、逐项结果和恢复步骤见 [清理与恢复](P6_CLEANUP_RECOVERY.md)。
- 其他实体 Mac 尚未进行真实对局验收；当前交付为用户选择的无公证个人测试 DMG。后续优先使用该包记录另一台自有 Apple Silicon Mac 的首次准备、对局、音效/输入及退出/重启。
