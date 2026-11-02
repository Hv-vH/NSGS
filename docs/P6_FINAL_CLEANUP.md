# P6：验收后的开发数据清理

日期：2026-11-02。用户报告“已经在本机和其他 Mac 上通过验证”，随后要求清理开发生成的数据，必要资料留在 GitHub。本轮清理结束历史实验与重装前备份的保留期；没有再复制一份将被清理的备份。

## 已保留并核对的资料

- 私有仓库中的源码、配置、构建脚本、设计稿、脱敏证据和阶段标签。
- [0.6.0-rc.1 DMG](https://github.com/Hv-vH/NSGS/releases/tag/v0.6.0-rc.1)、[0.5.0](https://github.com/Hv-vH/NSGS/releases/tag/v0.5.0) 与 [0.4.0](https://github.com/Hv-vH/NSGS/releases/tag/v0.4.0)。三个 Release 共 18 个附件，删除本地副本前逐一核对远端大小和 SHA-256，均一致。
- 当前日常 `/Applications/NSGS.app` 与 `~/Library/Application Support/NSGS`。保存的运行目录位于项目外，清理前后流畅配置完整性通过，已安装应用逐文件匹配 Release，运行标记与固定配置未变。没有结束日常会话、修改 Surge 或腾讯应用宝。

当前 DMG SHA-256：`b72f944870d4194046283860cffd8b8e8a7df5596195787613fa1ece6688c143`。后续需要安装包时从 GitHub 下载；本地 `dist` 副本已删除。

## 已删除

| 对象 | 删除前分配量 |
| --- | ---: |
| `local-private`：历史瓶子/运行库/重装备份、迁移清单、旧偏好和开发记录 | 13,220,741,120 字节 |
| `dist`：已发布安装包的本地副本、已被正式版替代的中间候选包 | 600,621,056 字节 |
| `evidence/raw`：历史原始诊断日志 | 52,703,232 字节 |
| `artifacts`：其余开发诊断与临时副本 | 1,032,192 字节 |
| 项目及 raw-evidence 容器的 `.DS_Store` | 24,576 字节 |

项目内合计删除 **13,875,122,176 字节，约 12.92 GiB**。项目目录由 13,877,702,656 字节缩至约 2.5 MiB，之后增加的只有小型文档/证据及 Git 提交。另删除了 5 个本任务的临时辅助文件。磁盘可用空间观测从约 39.8 GiB 增至 52.7 GiB；系统其他活动也会影响该值，目录删除前分配量是本轮更明确的统计口径。

所有删除对象均为 Git 未跟踪的开发产物，执行前检查不存在目录链接跳转或打开文件占用。当前应用与游戏数据在固定删除清单之外。详细结果见 [清理证据](evidence/p6-final-development-cleanup-2026-11-02.json)。

## 恢复方式与边界

此前 `P6_CLEANUP_RECOVERY.md`、`P6_CLEAN_REINSTALL_TEST.md` 中列出的本地私有归档已经删除，旧实验登录态不再可通过那些路径回滚。它们没有上传 GitHub；私有仓库也不存放 Steam 凭据、登录态、完整代理配置或原始网络日志。

日常数据继续留在 Application Support。需要重新安装时，使用 GitHub DMG 并自行登录和下载游戏；需要重新开发时，从 Git 源码和同版本的已安装应用或 DMG 恢复公共构建输入：

```sh
python3 -B scripts/restore_distribution_inputs.py --app /Applications/NSGS.app
./script/build_and_run.sh --dmg-build-only
```

无需为清理后的源码再保留一整份已登录测试瓶子。当前源码工作区仅约 2.5 MiB，保留便于维护；应用日常运行不依赖它。

## 用户验收口径

接受用户报告的本机重装与其他 Mac 验证通过，见 [用户验收](evidence/p6-cross-mac-user-acceptance-2026-11-02.json)。其他机器数量、型号、macOS 版本及每台逐项步骤没有提供，未补造对局数或时长，也没有把该结论扩大为全部 Apple Silicon Mac 兼容。当前代码仍为已发布的 0.6.0-rc.1，本轮未修改应用代码或重新构建。
