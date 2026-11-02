# P6 清理与恢复

**历史记录，归档已删除：** 本文记录前两轮清理与当时的备份。用户完成本机重装和其他 Mac 验证后，已明确要求清理开发数据；本文列出的本地私有备份、旧应用归档及本地安装包副本现均已删除。下方旧归档恢复命令不再可执行。当前日常应用/游戏保留，后续从 GitHub 获取安装包与源码，见 [最终清理与维护](P6_FINAL_CLEANUP.md)。

现用应用为 `~/Applications/NSGS.app`，日常运行目录为 `~/Library/Application Support/NSGS`。两者不属于清理对象。源码、阶段记录、设计稿及构建脚本保留在 Git，完整个人测试 DMG 保存在私有 Release；账号数据不上传。

## 清理对象与条件

- `.build`、`downloads`、`artifacts/distribution`、`artifacts/p6-input-restore-check`、旧阶段重复应用与 `dist/NSGS.app`：可重新生成；完整 DMG 在远端校验通过后已删除。当前安装的应用也可恢复相同的公共构建输入。
- `prefixes` 下四个旧实验瓶子，以及不再用于日常启动的项目 `runtime`：已做本地归档核验；用户针对这些对象明确确认后，已再次核验源未变并删除。
- `artifacts/p6-clean-install`：本次已登录并完成大厅检查的独立测试目录。其 prefix 已备份，配置/准备标记另存本地；用户单独确认后已删除。
- `artifacts/p6-bootstrap-repeat`：第二份自动更新测试目录。核验时无保存账号条目、无游戏，未请求用户登录；为避免与普通缓存混淆，与独立测试目录一起获得明确确认后已删除。

四个旧瓶子分别是 `p1-steam`、`p1-steam-cx24`、`p1-steam-sikarugir10` 和 `p1-steam-sikarugir10-dxmt`。这会让旧项目内 `.command` 入口暂时不可用；日常已安装应用不依赖这些路径。若需要旧实验，先恢复，不能直接运行入口后假定环境存在。

## 本地恢复资料

全部保存在 `local-private/p6-recovery`，目录 0700、文件 0600，受 `.gitignore` 保护。私有 GitHub 仓库也不是存放 Steam 登录态的替代地点。

- `old-prefixes-2026-11-02.tar.gz`：四个旧瓶子，47,751 个条目，5,787,005,027 字节，SHA-256 `48b2a02d29b3268e7937d8684c5f458a96920d22f8a65cd46d5509a1851f0065`。
- `fresh-test-prefixes-2026-11-02.tar.gz`：新安装测试瓶子，12,638 个条目，1,541,755,006 字节，SHA-256 `7b941a258f5c154268fb744b3698218b1c29e013e0237668d19dee9542d48790`。
- `old-runtime-2026-11-02.tar.gz`：旧项目公共运行库，18,098 个条目，1,559,299,438 字节，SHA-256 `d731d416c6ee48c4d85c091a7f0a20c985064ded0106537c19a85ab6836b7663`。
- `fresh-test-metadata`：新安装测试的固定配置及准备标记。恢复新测试瓶子时与对应 prefix 一起使用。
- 三组 `*-manifest.json`、`*-receipt.json`：私有逐文件清单及归档核验结果。不能把这些详细清单上传到普通诊断或 Git。

已完成归档逐文件读取比对及归档前后源一致性检查。此结论不等于在恢复后的账号里再次登录或完成对局；未来 Steam 可能要求重新验证。

## 旧项目环境恢复

先在日常应用中结束游戏并退出启动器。确认目标 `prefixes`、`runtime` 不存在，避免合并或覆盖新资料。在项目根目录校验备份后再解包：

```sh
(cd local-private/p6-recovery && shasum -a 256 -c SHA256SUMS)
test ! -e prefixes && tar -xzf local-private/p6-recovery/old-prefixes-2026-11-02.tar.gz
test ! -e runtime && tar -xzf local-private/p6-recovery/old-runtime-2026-11-02.tar.gz
python3 -B scripts/p1.py --candidate sikarugir10-dxmt info
```

恢复到原路径后，检查归属与完整性；只在确认日常环境空闲时运行旧 `.command`。不要把旧瓶子反向覆盖到 Application Support。

新测试环境恢复时先创建原来的空 `artifacts/p6-clean-install`，复制 `fresh-test-metadata` 中的配置/标记，将 `fresh-test-prefixes` 解包到该目录。其公共运行库可从 `old-runtime` 解包到相同根目录；包含相同固定 Wine10/GStreamer/DXMT，额外旧候选不影响该配置。恢复时需重新核验包内完整性，默认日常运行目录设置保持不变。

## 源码构建缓存恢复

```sh
python3 -B scripts/restore_distribution_inputs.py --app "$HOME/Applications/NSGS.app"
./script/build_and_run.sh --dmg-build-only
```

恢复脚本只复制并校验固定清单中的公共依赖，不读取 prefix。若已安装不同依赖版，改从相同标签 DMG 取出 NSGS.app。新的完整发布仍要求干净 Git 提交；每次打包均重验文件与签名。若回退启动器，已核验的 0.5.0 应用保留在 `artifacts/p6-recovery/NSGS-0.5.0.app`，也可从 `v0.5.0` Release 获取。

## 执行结果

2026-11-02 已执行。构建缓存/重复应用删除前分配量 3,106,271,232 字节；旧环境与独立测试目录 22,451,023,872 字节，合计 25,557,295,104 字节（23.8 GiB）。这是目录删除前分配量，不等同于净可用空间变化；三份恢复归档本身占 8,888,059,471 字节。

当前保留已安装 NSGS.app、日常 Application Support 目录、三个私有归档及其校验清单、0.5.0 应用恢复副本、源码 Git 工作区和最新 DMG。源码与发布附件均已在私有 GitHub；账号备份只在本地。删除后使用已安装应用自带 Python 检查两套日常配置通过，主界面重新检查仍显示「已就绪」，不需要恢复开发缓存才能日常运行。
