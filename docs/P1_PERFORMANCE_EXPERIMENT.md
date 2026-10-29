# P1 后续：页面切换与特效性能对照

日期：2026-10-29。状态：DXMT 副本获用户确认切页和特效明显更流畅、完成一局；正常退出及重启回到大厅通过，已选为日常入口。帧时间和长期稳定性未验收。

## 已通过与待解决

用户已在 Wine10 的无调试器、默认游戏参数下完成一局。最小可玩闭环通过；当前问题是点击按钮切换页面时短暂停顿，动画和特效明显卡顿，停留在同一页面后相对正常。不能由这个描述直接确定 GPU、网络、着色器编译或内存中的哪项是根因。

可玩基线为 `p1-playable-2026-10-29` 所记录的代码与配置：

- 引擎 `wine-10.0 (Sikarugir)` revision 6；现有 `config/p1-engine-sikarugir10.json` 中固定来源与 SHA-256。
- prefix：`prefixes/p1-steam-sikarugir10`。
- x64 Steam manifest 1792618285，Steam 参数 `-cef-disable-gpu`。
- x86 三国杀 AppID 1180320 / BuildID 16156974 / CEF 87.0.4280.141；游戏启动参数仅 `-applaunch 1180320`。
- 无游戏软件渲染参数，无调试器附加；没有为本次成功对局安装额外运行库。
- Surge system-proxy、enhanced-mode、MITM 为 On，模式 rule，保持原样。

此标签保存代码和配置，不包含账号数据、运行时或完整 prefix 快照；Steam/游戏外部更新仍可能改变实际组合。

## 已有性能证据与边界

见 `docs/evidence/p1-performance-baseline-2026-10-29.json`。游戏 CPU 三次约 158%–203%，RSS 约 380 MiB；已加载 Wine 内置 D3D、wined3d 与 AppleMetalOpenGLRenderer。全机 swap 占用约 6.1 GiB，短时存在少量换入。尚无 FPS、帧时间或 CPU/GPU 分段耗时，已加载库不能证明唯一活动后端，累计 swap 不等于换页根因。

下一轮不重复 WineDbg 附加：先前附加期间出现新线程执行访问异常，存在诊断干扰。性能比较中也不打开高频图形调用日志，以免日志本身造成卡顿。

## 最小实验顺序

| 步骤 | 动作和唯一主要变量 | 记录与判定 |
| --- | --- | --- |
| F0：重复性 | 同一窗口大小、相同 Steam 界面状态，固定“大厅→同一活动页面→返回大厅”，连续 5 次 | 分别记录首次与后续切换的等待感、操作响应、是否出现错误。若能可靠测得帧时间再记录；不能用 CPU 百分比冒充 FPS |
| F1：副本准备 | 用户结束当前对局并正常退出 NSGS 后，核验本 prefix 无进程，复制到新性能 prefix | 原 prefix 与引擎文件保留；副本保持私有权限，不共享可写的游戏/用户文件，不复制应用宝内容；核对源/副本关键文件一致 |
| F2：一个图形候选 | 同一 Wine10、相同游戏、相同网络，仅将副本的 x86 D3D10/11 路径改为 DXMT 0.74 | 首先确认实际加载新模块并进入大厅；不同时改分辨率、同步选项、软件渲染和网络。不把文件放进去当作生效证明 |
| F3：体验对照 | 在副本中重复 F0，再完成一局 | 确认切页停顿与特效是否改善，鼠标、中文、音频与游戏逻辑无回归。无可靠数值时明确仅为用户主观比较 |
| F4：保留或恢复 | 有改善才记录候选为下一基线；未改善/黑屏/崩溃则停止副本 | 使用原来的启动入口恢复已可玩组合，不在原瓶子连续叠加改动 |

原计划先完成 F0。实际用户已关闭原窗口且程序坞无响应，后台游戏进程仍在运行，因而该窗口的 F0 未取得。清理后先建立独立副本验证加载，不将此次结果写成严格的帧时间 A/B 对照。如果后续需要量化，必须在可操作的两个组合分别重建相同场景。若重复切换明显改善，应调查首次资源/图形初始化；未经确认不关闭用户其他应用，不更改系统内存或网络设置。

## 图形候选的具体来源和待核验条件

现有 `downloads/Template-1.0.11.tar.xz` 已重新核对 SHA-256：`9fa15479e7ff6abd99c1d07be285fb95f41fc6991586502427152b1f7d6ccb8a`。包内 `Contents/Frameworks/renderer/dxmt/version` 为 `v0.74`，包含：

- `wine/i386-windows/{d3d11,dxgi,d3d10core,winemetal}.dll`
- `wine/x86_64-unix/winemetal.so`
- LICENSE 与版本文件

官方说明 DXMT 支持 32/64 位、Wine 8+，但要求 `winemac.so` 暴露特定 API。本机已确认 `macdrv_functions` 导出表存在；[v0.74 源码](https://github.com/3Shain/dxmt/blob/v0.74/src/winemetal/unix/winemetal_unix.c) 优先读取该表，再回退到单项函数导出，故不能仅因单项符号隐藏就判定不兼容。桥接库为 x86_64 Mach-O，最低 macOS 15.0，本机满足。参考 [运行要求](https://github.com/3Shain/dxmt/wiki/Device-System-Runtime-Specifications)、[安装方式](https://github.com/3Shain/dxmt/wiki/DXMT-Installation-Guide-for-Geeks) 与 [v0.74 发布记录](https://github.com/3Shain/dxmt/releases/tag/v0.74)。

已仅提取上述候选文件到新的 `runtime/renderers/dxmt-v0.74/`，逐文件记录源与处理后哈希。`WINEDLLPATH_PREPEND` 仅设置在副本进程环境，未修改全局设置，也未添加 native DLL override。真实游戏映射已确认来自该目录；x64 Steam 的 DXGI 仍来自原引擎。原引擎文件保留，未提取 x64 Windows DXMT DLL。

桥接库中包含发布构建机路径，经 `otool -D/-l` 确认为 **LC_ID_DYLIB 标识而非依赖**。准备脚本用 `install_name_tool -id @rpath/winemetal.so` 修正该标识，把 ntdll 依赖改为 `@loader_path/ntdll.so`，通过仅指向本项目已校验引擎的链接解析，然后重新 ad-hoc 签名并校验。这属于本地装载准备，不是已证明的游戏卡顿根因。首次使用 `-change` 处理标识未通过检查，旧内容保留在私有日志目录；复制保护在校验失败时阻止了复制，修正后才继续。

## 本轮实际结果

| 项目 | 结果与证据 |
| --- | --- |
| 原瓶子状态 | 用户已关闭窗口，图标无响应；游戏进程累计运行约 10 小时且仍在后台。关闭窗口时间未知；仅停止对应 NSGS 瓶子；F0 未取得 |
| 复制 | 13,348 项内容/目录/链接一致；源在复制期间未变化；新目录权限 0700。见 `evidence/p1-performance-clone.json` |
| x86 / x64 执行 | 两个 cmd.exe 的 PE 架构、退出码、架构输出均通过。见 `evidence/p1-smoke-sikarugir10-dxmt.json` |
| x86 装载探针 | regsvr32 装入 d3d11、DXGI、winemetal；源 DLL 无 DllRegisterServer，未执行注册。这只是装载探针，不是渲染功能验收 |
| 真实游戏 | 10:56:47 Steam 启动 AppID 1180320，进程工作目录为性能副本；DXMT DLL 与 Unix Metal 桥接均实际映射。见 `evidence/p1-performance-dxmt-2026-10-29.json` |
| 体验与一局验收 | 用户确认切页和特效明显更流畅、完成一局；首次/重复切页未分别量化，无 FPS 或帧时间实测 |
| 退出与重启 | shutdown 返回 0、瓶子正常退出、旧游戏及 Steam PID 消失，无需强制停止；重启游戏的 DXMT 映射仍在，用户确认正常回到大厅且页面仍流畅 |
| 外部环境 | 应用宝元数据及关键内容均不变；Surge 四项运行模式不变。见 `evidence/p1-preservation-performance-2026-10-29.json` |

Wine wined3d 也仍有映射，不能以部分库映射断言整个游戏渲染路径，更不能将进程 CPU 降低等同于 FPS 提高。用户对局与重启反馈通过后，F4 选择 DXMT 组合作为日常入口，原可玩组合保留为回退。旧 DXVK、其他 Vulkan 驱动及新引擎未加入比较。

本机准备入口为 `python3 scripts/prepare_p1_performance.py renderer`，随后在原 prefix 已退出时执行 `clone`；已有性能 prefix 时拒绝覆盖。此脚本依赖已完成的 Wine10 P1 基线，不是从空仓库安装所有组件的入口。

## 恢复与交接

结束当前对局后，副本测试失败或需要恢复原版时，先退出该副本，保留日志；再用原入口启动：

```sh
cd /Users/pengqiangxu/AWork/Codex/NSGS
python3 scripts/p1.py --candidate sikarugir10-dxmt quit
python3 scripts/p1.py --candidate sikarugir10 game
```

如果尚有当前对局，先由用户正常结束；不强制终止正在玩的游戏来做性能实验。图形、网络与账号数据不写入 Git；只提交配置清单、工具代码及脱敏结果。长期稳定性还需多场对局、重启恢复和后续更新验证。

日常双击 `NSGS 三国杀.command` / `NSGS 退出.command`，现在指向 DXMT 组合；原版回退入口为 `NSGS 原版三国杀.command` / `NSGS 原版退出.command`。原来的 `NSGS 性能实验.command` / `NSGS 性能实验退出.command` 保留为同一 DXMT 组合的别名。

`quit` 检查所选 prefix 归属和真实 Steam 主进程；存在时请求正常退出、等待并按需停止该 prefix；只有残留助手时不重新启动 Steam。已停止原瓶子的真实测试返回 `prefix_already_stopped`。15 项保护测试通过；本次结束对局后的实际正常退出也已验证，没有使用强制停止。这仍只是一个退出/重启样本。
