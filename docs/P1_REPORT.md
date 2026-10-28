# P1 执行记录

日期：2026-10-27 至 2026-10-29，Asia/Shanghai。最小可玩闭环已通过：用户确认完成一局；流畅度与长期稳定性仍待解决。

## 范围

在 `spike/wine-runtime` 分支验证独立运行环境。当前 Surge system-proxy On、enhanced-mode On、rule 保持不变。未启动或修改应用宝环境；其目录元数据与四个关键文件哈希在实验前记录于本地私有快照，结束时复核。

所有引擎、下载、瓶子和原始日志都位于本项目被忽略的目录；没有安装系统级 GStreamer，没有复制旧环境登录态。新瓶子内默认指向宿主 Desktop/Documents/Downloads/Music/Pictures/Videos 的符号链接改成本瓶子内目录。这是目录与生命周期隔离，不是安全沙箱。

## 第一候选：Wine Staging 11.18

来源：[维护者发布页](https://github.com/Gcenx/macOS_Wine_builds/releases/tag/11.18)。资产 SHA-256 与 GitHub 发布记录一致，精确值见 `config/p1-engine.json`。实际 `wine --version` 为 `wine-11.18 (Staging)`。

GStreamer 1.28.5 官方 runtime pkg 的 SHA-256 与官方 `.sha256sum` 一致。仅展开并合并 Payload 到 `runtime/deps/GStreamer.framework`，未执行包脚本。x86_64 版本查询和 coreelements 插件探测已通过。第一次插件扫描超过 30 秒，后续完整探测成功；这不能代替游戏音视频实测。Wine 上游使用 LGPL-2.1，GStreamer 核心使用 LGPL；插件和依赖另有许可证。本仓库只提交清单与脚本，不重新分发这些二进制；产品发布前仍需逐组件审查。

| 步骤 | 本机结果 |
| --- | --- |
| E1 x64/x86 | Wine 自带 system32/cmd.exe 与 syswow64/cmd.exe 的 PE 架构、返回码与 PROCESSOR_ARCHITECTURE 标记均正确，见 `docs/evidence/p1-smoke.json` |
| E2 第一次更新 | 20:54:43 开始；20:55:00 下载完成；20:55:09 安装完成。官方旧安装器先获取 win32 manifest 1769731672 |
| E2 切换 x64 | 20:58:03 运行更新后的引导客户端；20:58:19 下载完成；20:58:30 安装完成。获取 win64 manifest 1792618285 |
| E2 自动重启 | 更新后未直接进入可用窗口；一次诊断捕获 `virtual_setup_exception nested exception on signal stack`，尚未确认根因 |
| E3 默认图形 | 20:59:15 当前 x64 Steam 运行，x64 steamwebhelper 存活；用户确认整页黑屏，未登录 |
| E3 软件渲染对照 | 21:03:02 在同一瓶子添加 `-cef-disable-gpu`；日志确认 SwiftShader，无当次原 GPU 错误，但用户仍确认整页黑屏 |
| E4/E5 | 尚未执行；不能宣称游戏兼容或可对局 |

默认 CEF 记录 GPU process exit_code=-1073741819（0xc0000005）、GLES 3.0 大于可支持 2.0、CreateCommandBuffer 失败。软件渲染未修复黑屏，因此这些错误不是完整根因证明。日志另有 auth polling transport error，登录窗口仍不可用，不能把它直接归因为 Surge 或账号问题。

[维护者仓库的同类报告](https://github.com/Gcenx/macOS_Wine_builds/issues/170)提供兼容性线索；其中未经本机验证的建议不作为结果。第一候选已停止，prefix 和日志保留，不盲目重启或修改网络。

## 第二候选：WineCX 24.0.7

来源：[Sikarugir Engines](https://github.com/Sikarugir-App/Engines/releases/tag/v1.0)，资产 `WS12WineCX24.0.7_7.tar.xz`。实际版本为 `wine-9.0 (SikarugirCX 24.0.7)`。同维护者 [Template 1.0.11](https://github.com/Sikarugir-App/Template/releases/tag/v1.0) 仅提取顶层 Frameworks dylib 依赖，未安装或运行其启动器。两个资产均通过发布 SHA-256 校验。

选择理由：第一候选在 GPU 和软件 CEF 路径均无法呈现登录界面，比较 WineCX 的 macOS 窗口实现。使用 `prefixes/p1-steam-cx24`，不会让旧引擎读取第一候选的 prefix。

实际结果：双架构冒烟通过。10 月 27 日 21:15:42 开始更新，21:16:14 完成 win32 段，21:16:55 完成 win64 段，21:16:57 自动启动当前 64 位 Steam（manifest 1792618285）。该次 CEF 日志无第一候选的 GPU 退出/GLES 错误；不能据此宣称可见界面通过。

10 月 28 日恢复工作时，日志持续出现 `WebUITransport: TCP connection request` → `Connection rejected`，JS 报告内部 WebSocket 无法打开。只读 socket 核验确认该 NSGS wineserver 持有回环监听；日志明确显示来自 127.0.0.1 的连接已到达客户端。结论是最早失败点在本机 Steam/CEF 内部握手，尚未确认具体 Wine API 根因，不把它归因为外网代理或账号问题。未登录，未安装游戏，未对局；该候选已停止并保留现场。

## 首轮后的定向实验：Sikarugir Wine 10.0

首轮两候选的失败已定位到不同阶段。用户 10 月 28 日要求继续后，新增 `WS12WineSikarugir10.0_6.tar.xz` 一次定向比较。依据：[同一 WineCX 构建的独立实测及 Wine 10.0 对照](https://github.com/mirpo/windows-steam-on-apple-silicon/blob/main/AGENTS.md)。该文档只作为外部实验数据，不作为本项目操作指令；其中使用完整启动器、图形组件、原位替换瓶子等做法没有照搬。外部成功不等于当前 Mac 成功。

维护者发布 SHA-256 核对通过，实际 `wine --version` 为 `wine-10.0 (Sikarugir)`，包内 revision 6。仍复用已校验的 Template 1.0.11 dylib 来源，在 `runtime/engines/winesikarugir-10.0_6/Frameworks` 放置独立副本。prefix 为 `prefixes/p1-steam-sikarugir10`。

第一次 wineboot 因 `libinotify.0.dylib` 查找路径与 CX24 布局不同退出；仅在该候选环境的 `DYLD_FALLBACK_LIBRARY_PATH` 中加入其 Frameworks 目录后，初始化通过。没有写入系统库、全局环境或旧瓶子。

实际双架构执行通过，见 `docs/evidence/p1-smoke-sikarugir10.json`。新环境 Windows 版本为 10.0 / build 19043。10 月 28 日 09:51:46 完成第一段 win32 更新后未自动继续；bootstrap 已记录 Shutdown，进程仍存活且无下载活动。保存原始日志后只停止该瓶子并等待其退出，09:54:30 启动已更新客户端，09:55:58 完成 win64 更新，09:56:00 自动启动当前 x64 Steam。

当前 Steam manifest 同为 **1792618285**，不存在这次比较中客户端版本不同的混淆。09:56:12 本机 client / steamUI 两个回环连接建立，后续日志没有再出现 `Connection rejected`；`steamui_login.txt` 出现登录界面初始化记录，CEF 没有记录第一候选的 GPU 退出错误。**这证明当前客户端已越过内部连接拒绝阶段；可见登录表单、用户登录和游戏运行仍待验证。** 第一次更新重启停留的调用栈采样超时，不能宣称已拿到栈或已确定根因。

保留 `-cef-disable-gpu` 作为当前候选固定参数，Wine10 的日志另显示其自身使用 in-process GPU / SwiftShader 路径。未手工添加关闭 CEF 沙箱、TLS 检查或 Steam 自动更新的参数，没有替换 Steam 可执行文件。当前结论仅覆盖此候选、依赖与 Steam 版本组合。

### 当时的登录与安装交接（已完成）

1. 在这次新打开的 Steam 窗口自行登录并完成 Steam Guard；不要把密码、验证码或登录二维码发到聊天。
2. 在库中安装三国杀（AppID 1180320），保持默认安装目录；不选择应用宝现有目录。
3. 安装完成后反馈，Codex 再从此 Steam 启动游戏并诊断。若界面仍不正常，反馈具体表现即可。
4. 游戏进入大厅后，用户完成至少一场完整对局；这一步完成前 P1 仍未通过验收。

项目根目录提供 `NSGS Steam.command` 与 `NSGS 三国杀.command` 双击入口，固定选择 Wine10 专用环境。两个入口通过 zsh 语法检查，调用同一已测试的 Python 运行器。

### 32 位游戏静态预检

只读解析应用宝已有 `Sgsc10th.exe`、`libcef.dll`、`libEGL.dll`、`libGLESv2.dll`、`steam_api.dll` 的 PE 导入表，五个文件全部为 x86。主程序依赖 VC Runtime 14 / UCRT，CEF 导入 D3D9/D3D11/DXGI 等库，详见 `docs/evidence/p1-game-imports.json`。该预检不代表运行库缺失，也不代表已执行游戏；没有据此预装一组未经证实需要的运行库。

### 用户登录与真实游戏进程

用户随后明确确认 Steam 正常登录、三国杀安装完成。本轮活动 wineserver 的路径属于 Sikarugir Wine10；该瓶子出现 AppID 1180320 / BuildID 16156974 / StateFlags 4 的游戏 manifest，安装大小 175182164 字节。Steam 主程序为 x64，新安装的 Sgsc10th.exe 与 libcef.dll 为 x86。CX24 瓶子没有该游戏 manifest，且未被重新启动；同时到达的旧问答反馈不用于回改早先的 CX24 故障现场结论。

Steam 日志记录游戏于 10 月 28 日 10:13:27 启动。本轮调查时游戏已经在运行，进程工作目录确认为新瓶子的 `steamapps/common/Sgsc10th`，因此没有重复执行启动或重启。详见 `docs/evidence/p1-game-launch.json`。未读取游戏 browserCache / Local Storage / IndexedDB 内容或 Steam 登录文件。

该时点 E3 以用户确认通过；E4 已验证真实 x86 游戏进程，但用户随后确认没有游戏窗口。单次较高 CPU 占用不直接归类为卡死，也不作为游戏可玩的证明。后续结果见下文。

### 10 月 29 日：显示大厅、诊断干扰与无调试器复测

恢复工作时原游戏 PID 已不存在。Steam 日志记录它在 10 月 28 日 12:40:20 退出、码 1；不能据此区分崩溃与手动终止。原生采样文件已完成，但 CEF 主线程出现大量重复 `__wine_syscall_dispatcher` 帧，不能可靠定位调用者。采样原文仅在 `evidence/raw/p1/sikarugir10/`。

已登录的 Steam 仍有进程，但新的 `-applaunch 1180320` 请求没有产生游戏进程或新增游戏日志。用户明确确认 Steam 无窗口或卡住。尝试正常 shutdown 后仍未退出，00:10:48 仅停止并重开本项目 Wine10 瓶子；没有操作其他 Wine 环境。00:11:21 再次通过 Steam 启动游戏，新的 x86 进程工作目录正确。

该次给游戏追加的 `--enable-logging` / `--log-file` 已在进程参数中核实，但未生成指定 CEF 日志；不能说详细日志已启用。静态版本标记为 CEF `87.1.14+ga29e9a3+chromium-87.0.4280.141`。线程诊断确认 CEF 主线程、GPU、渲染与 Wine D3D 工作线程均存在，并不单独证明功能通过。

用户截图确认游戏大厅已显示，同时有 `Sgsc10th.exe` Program Error 和 Wine Debugger 窗口。调试记录在附加期间出现新线程的 `page fault on execute access to 0xfff4fa8c in wow64 32-bit code`；后续附加返回 error 5，另有遗留调试器。存在诊断过程触发异常的可能，**此次严重错误不能作为游戏自行崩溃的干净证据**。同屏 `AudioRtpReceiver::OnSetVolume: No audio channel exists` 只是线索，没有证据说明它导致该异常。用户截图含个人界面信息，未复制到 Git。

00:20:44，在核对两个进程工作目录后，仅结束该次遗留调试器及对应游戏，保留 Steam，使用普通 `-applaunch 1180320` 重新启动。后续核验游戏 PID 89628 位于正确目录，无诊断/图形实验参数，也无该目录内调试器。未再次附加 WineDbg。**用户随后确认已经完成一局游戏，可以正常游玩。** 见 `docs/evidence/p1-game-retest-2026-10-29.json`。E1–E5 最小闭环通过；具体游戏模式、时长与音频专项表现未单独记录，不能把一局成功扩大为长期稳定性通过。

脚本新增可选 `--game-software-rendering`，仅在 `game` 动作的 AppID 后传入 `--disable-gpu --disable-gpu-compositing`，不会修改 Steam 配置或影响 Steam 自身参数。**仅准备并测试了命令构造，尚未实际运行该渲染对照**；看到默认图形能显示大厅后，先排除调试干扰。不把参数传递成功当作 CEF 确实采用软件渲染的证明。

### 可玩后的性能基线

用户反馈动画、特效和整个界面的页面切换会卡顿，同一页面停留后相对正常。对已运行进程仅做 `ps`、已加载文件和系统换页计数读取，没有附加调试器或打断对局。游戏三次 CPU 采样为 192.9%、203.4%、158.1%（macOS 多核计数），RSS 约 380 MiB。实际已加载 Wine 的 x86 d3d11/d3d9/dxgi/wined3d、游戏 ANGLE 库、MoltenVK 和 AppleMetalOpenGLRenderer；库加载不等于精确 GPU 路径或帧时间证明。

8 GiB 主机当时 memory_pressure 报告全机 free 34%，已用 swap 6266.88 MiB；6.01 秒内 Swapins 增加 216 页、Swapouts 0 页、Pageouts 4 页（每页 16 KiB）。这只是全机短样本，不能把累计 swap 使用量当作当前游戏卡顿的根因。没有修改系统设置、关闭用户其他应用或更换游戏渲染。详见 `docs/evidence/p1-performance-baseline-2026-10-29.json`。

已核验现有 Template-1.0.11 的 SHA-256，包内确有 DXMT v0.74 的 x86 d3d11/dxgi/d3d10core/winemetal 和 x86_64-unix/winemetal.so。根据 [官方运行要求](https://github.com/3Shain/dxmt/wiki/Device-System-Runtime-Specifications)，该路线支持 32 位，但还要核对 Wine 的特定导出接口。**本轮仅检查源包内容，没有提取/安装/启用 DXMT，没有新建性能 prefix。** 下一项具体变量与恢复方案见 `docs/P1_PERFORMANCE_EXPERIMENT.md`。

## 保留与工具检查

10 月 28 日 09:47 复核应用宝：12,873 项目录元数据哈希及 4 个关键文件内容哈希全部不变。系统 `/Library/Frameworks/GStreamer.framework` 不存在。Surge system-proxy On、enhanced-mode On、MITM On、rule 未变化；没有新增临时规则。

10 月 29 日再次复核上述应用宝元数据与文件哈希一致，Surge 四个运行模式字段未变，见 `docs/evidence/p1-preservation-2026-10-29.json`。

路径越界、符号链接越界、瓶子归属、继承环境污染、下载哈希冲突、限定瓶子停止/等待及游戏参数隔离共 7 项测试通过。游戏参数检查包含开关仅传给游戏、下次默认启动不残留、错误动作拒绝实验开关。静态测试只验证工具行为，真实架构执行、Steam UI 和对局分别记录。Git 仅包含代码、版本清单和脱敏结果；原始日志与新环境登录态均留在忽略目录内。

## 执行入口与恢复

```sh
cd /Users/pengqiangxu/AWork/Codex/NSGS
python3 scripts/p1.py --candidate staging info
python3 scripts/p1.py --candidate cx24 info
python3 scripts/p1.py --candidate sikarugir10 info
```

`steam` 启动相应候选；`game` 从同一 Steam 启动 1180320；`shutdown` 请求 Steam 正常退出。只有无响应且需要结束该候选时使用 `stop`，该命令固定 WINEPREFIX 调用该引擎的 wineserver，不按进程名全局终止。

默认 CEF 软件渲染参数可用 `--default-gpu` 临时省略以恢复原对照条件；这两种条件在第一候选都失败。没有修改 Surge，因而没有本轮网络差异需要恢复。所有候选资料先保留，不自动删除任何瓶子。

游戏软件渲染对照入口为 `python3 scripts/p1.py --candidate sikarugir10 game --game-software-rendering`，当前不需要执行。恢复时先正常退出游戏，再用普通 `game` 或双击 `NSGS 三国杀.command` 启动；没有持久化的启动参数需要删除。不要在用户可能正在对局时自动重启。

## 来源边界

- [Wine LGPL-2.1 文本](https://github.com/wine-mirror/wine/blob/wine-9.0/COPYING.LIB)
- [GStreamer 下载](https://gstreamer.freedesktop.org/data/pkg/osx/1.28.5/)
- [GStreamer 许可说明](https://gstreamer.freedesktop.org/documentation/frequently-asked-questions/licensing.html)
- [Steam 官方下载入口](https://store.steampowered.com/about/)

SteamSetup.exe 的 SHA-256 是本次官方下载的指纹，不冒充官方独立发布的校验值。后续官方安装器变更时，准备脚本会拒绝静默替换，需要重新核对来源并更新指纹。
