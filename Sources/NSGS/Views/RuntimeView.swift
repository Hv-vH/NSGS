import SwiftUI
import NSGSCore

struct RuntimeView: View {
    @Bindable var store: LauncherStore
    var body: some View {
        VStack(alignment: .leading, spacing: 22) {
            PageHeading(title: "运行环境", subtitle: "选择已验证的组合。切换只影响下次启动，游戏与账号文件各自保留。")
            ForEach(ProfileID.allCases) { id in
                Surface {
                    VStack(alignment: .leading, spacing: 14) {
                        HStack {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(id.title).font(.headline)
                                Text(store.snapshot?.profile(id)?.checks["ownership"] == false ? "这台 Mac 尚未准备这套配置" : id.detail).font(.caption).foregroundStyle(.secondary)
                            }
                            Spacer()
                            Button(store.selected == id ? "当前版本" : "使用此版本") { store.selectProfile(id) }
                                .disabled(store.selected == id || !store.canSelect(id))
                        }
                        HStack {
                            Text(id == .smooth ? "Wine 10.0 + DXMT 0.74" : "Wine 10.0 · 原图形路径")
                            Spacer()
                            Text(store.snapshot?.profile(id)?.issues.isEmpty == false ? "需要处理" : store.snapshot?.profile(id)?.phase.title ?? "尚未检查")
                        }.font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
            if store.snapshot?.anyActive == true {
                Label("结束当前运行后才能切换版本。", systemImage: "lock.circle").font(.callout).foregroundStyle(.secondary)
            }
            Surface {
                VStack(alignment: .leading, spacing: 12) {
                    Text("环境检查").font(.headline)
                    ForEach([("ownership", "独立环境标记"), ("engine", "运行引擎"), ("steam", "64 位 Steam"), ("game", "32 位三国杀"), ("integrity", "运行组件完整性")], id: \.0) { key, title in
                        let passed = (key == "integrity" ? store.inspection : store.snapshot)?.profile(store.selected)?.checks[key]
                        HStack {
                            Text(title)
                            Spacer()
                            Label(passed == true ? "通过" : passed == false ? "需要处理" : "未检查",
                                  systemImage: passed == true ? "checkmark.circle.fill" : "circle")
                                .foregroundStyle(passed == true ? .green : .secondary)
                        }.font(.callout)
                    }
                }
            }
            SettingsLink { Label("运行目录设置", systemImage: "folder") }
        }.padding(30)
    }
}
