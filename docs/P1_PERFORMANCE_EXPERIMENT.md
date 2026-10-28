# P1 后续：页面切换与特效性能对照

日期：2026-10-29。状态：基线记录完成，候选来源已核查，图形切换尚未实施。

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

先完成 F0；若重复切换明显改善，应优先调查首次资源/图形初始化，不直接宣布持续渲染性能不足。若主机资源状态变化过大，重新建立可比条件。未经确认不关闭用户其他应用，不更改系统内存或网络设置。

## 图形候选的具体来源和待核验条件

现有 `downloads/Template-1.0.11.tar.xz` 已重新核对 SHA-256：`9fa15479e7ff6abd99c1d07be285fb95f41fc6991586502427152b1f7d6ccb8a`。包内 `Contents/Frameworks/renderer/dxmt/version` 为 `v0.74`，包含：

- `wine/i386-windows/{d3d11,dxgi,d3d10core,winemetal}.dll`
- `wine/x86_64-unix/winemetal.so`
- LICENSE 与版本文件

官方说明 DXMT 支持 32/64 位、Wine 8+，但要求 `winemac.so` 暴露特定 API。下一轮先核对这些导出符号、Mach-O 依赖与 PE 架构；缺失时不把它当作直接可用组件。参考 [运行要求](https://github.com/3Shain/dxmt/wiki/Device-System-Runtime-Specifications)、[安装方式](https://github.com/3Shain/dxmt/wiki/DXMT-Installation-Guide-for-Geeks) 与 [v0.74 发布记录](https://github.com/3Shain/dxmt/releases/tag/v0.74)。

计划仅提取上述候选文件到新的 `runtime/renderers/dxmt-v0.74/`，逐文件记录哈希与来源。当前引擎中可找到 `WINEDLLPATH_PREPEND` 支持标记，但仍需验证其加载行为；不能仅凭标记宣布生效。优先用副本会话的局部查找路径装载，保留现有引擎文件。builtin 构建按其文档处理，不机械配置 native override。只有 x86 游戏所需组件进入实验，不顺便切换 x64 Steam 图形路径。

**本轮尚未提取/启用 DXMT、修改 DLL override、创建副本或运行 F0–F3。** 原运行组合继续可用。旧 DXVK-macOS、另一套 Vulkan 驱动及其他引擎不同时加入这一比较。

## 恢复与交接

副本测试失败时只停止该副本，保留失败日志；再用原入口启动：

```sh
cd /Users/pengqiangxu/AWork/Codex/NSGS
python3 scripts/p1.py --candidate sikarugir10 game
```

如果尚有当前对局，先由用户正常结束；不强制终止正在玩的游戏来做性能实验。图形、网络与账号数据不写入 Git；只提交配置清单、工具代码及脱敏结果。长期稳定性还需多场对局、重启恢复和后续更新验证。
