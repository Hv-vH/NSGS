# 个人测试包的组件、来源与范围

NSGS 的 Swift/SwiftUI 启动器及 Python 管理脚本来自本私有仓库。源码暂未另行选择公开开源许可。以下说明不改变各第三方组件原有许可；本包用于所有者自己的 Mac 测试，不是已完成公开再分发审查的产品。

| 组件 | 固定来源和处理 |
| --- | --- |
| CPython 3.13.18 / 20261026 arm64 | [Astral python-build-standalone](https://github.com/astral-sh/python-build-standalone/releases/tag/20261026) 的 install_only_stripped；官方 SHA-256 固定在 `config/distribution-python.json`。保留标准库及依赖，只对 Mach-O 做 ad-hoc 签名；完整发行归档的 `PYTHON.json` 与 20 份依赖许可随应用放在 `Resources/python-licenses`。 |
| Wine 10.0 Sikarugir revision 6 | [Engines v1.0](https://github.com/Sikarugir-App/Engines/releases/tag/v1.0)，归档 SHA-256 `9da7ee0cbf386522f3a9906943726d9c3c125dbbd9ab120e3cde80e88d6091b2`。使用此前本机已验证的引擎及其自带组件，不包含 Sikarugir 启动器。 |
| Wine 所需 dylib | [Template 1.0.11](https://github.com/Sikarugir-App/Template/releases/tag/v1.0)，SHA-256 `9fa15479e7ff6abd99c1d07be285fb95f41fc6991586502427152b1f7d6ccb8a`；只取顶层 Frameworks dylib，不运行 Template 的应用或脚本。 |
| DXMT 0.74 x86 | 同一 Template 中的 MIT 许可组件；保留原 LICENSE。只调整 Unix bridge 的动态库相对路径并 ad-hoc 签名，操作与文件哈希见性能实验记录及固定配置。 |
| GStreamer 1.28.5 | [官方 macOS 包](https://gstreamer.freedesktop.org/data/pkg/osx/1.28.5/gstreamer-1.0-1.28.5-universal.pkg)，SHA-256 `0a8fc7a1cf8d7bac833ca0ebe2fd196a199c2465e810cd5b1e4b4f720c258f43`；仅提取并合并应用内 Framework，不运行系统安装脚本。包内许可说明随应用保存。 |
| Steam / 三国杀 | 不内置当前客户端、游戏资源、账号或 prefix。首次从 [Steam 官方安装地址](https://cdn.fastly.steamstatic.com/client/installer/SteamSetup.exe) 下载，校验已记录指纹后安装；后续由 Steam 自更新和用户下载游戏。该安装器哈希是已观察指纹，不是 Valve 独立公布的校验值。 |
| Rosetta | Apple 系统组件，由用户通过 Apple 流程安装；不随包分发。 |
| Surge | 用户可沿用自己的网络工具；本包不分发其软件、配置、节点或订阅。 |

应用 `Resources/third-party` 保存 DXMT 原许可、GStreamer 安装包许可说明、Wine LGPL 文本及 Wine 源仓库的 notices 参考。Wine notices 取自 `Sikarugir-App/wine@2528aff26208257fdbf980666a4f0e66d47563ce`，**尚未证明该源码提交就是 10.0_6 二进制的对应源码**，不能将 notices 的存在解读为公开再分发已审查通过。公开分享给其他人之前，仍需补齐该固定 Wine 构建、Template 依赖及 GStreamer 全部组件的对应源码/构建材料和适用许可；本轮不向第三方项目发布询问或 issue。

运行载荷只由 `runtime/engines/winesikarugir-10.0_6`、`runtime/deps/GStreamer.framework`、`runtime/renderers/dxmt-v0.74` 三个固定子树组成。逐文件清单与压缩包 SHA-256 固定在发布资料中。所有 prefix、Steam 登录态、代理资料、原始日志和本机使用记录均在安装包及 GitHub 附件范围之外。
