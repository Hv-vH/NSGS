# 包内组件与外部依赖

安装包包含 NSGS 的 Swift/SwiftUI 启动器、本项目 Python 服务与固定配置、代码生成的图标。Swift Package 没有外部包依赖；系统框架和 Swift 运行库由 macOS 提供。当前包用于用户自己的私有项目，未在本轮为源码另行选择公开开源许可。

以下运行组件仅为外部依赖，没有放入 ZIP，也没有在本轮重新分发：

| 组件 | 用途与来源记录 |
| --- | --- |
| Sikarugir Wine 10.0 revision 6 | Windows 兼容层，来源和哈希见仓库 `config/p1-engine-sikarugir10.json` |
| DXMT 0.74 x86 组件 | 已验证的图形转换组件，来源及调整记录见仓库性能实验文档和 `config/p1-engine-sikarugir10-dxmt.json` |
| Steam 与三国杀 AppID 1180320 | 由用户通过现有 Steam 环境安装，账号与资源留在本机 |
| Surge | 用户已有的网络工具，本包只读检查状态，不分发其软件、配置、节点或订阅 |
| Xcode Python | 本机 `/usr/bin/python3`，未随包复制 |

若以后把运行引擎一起分发，应另行核验对应构建的许可、修改和源码提供要求；本次仅启动器打包不构成引擎再分发许可结论。
