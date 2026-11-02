import SwiftUI
import NSGSCore

struct DiagnosticsView: View {
    @Bindable var store: LauncherStore
    @State private var exporting = false
    @State private var exported = false
    @Environment(\.openWindow) private var openWindow
    var body: some View {
        VStack(alignment: .leading, spacing: 22) {
            PageHeading(title: "诊断与恢复", subtitle: "先确认发生在哪一步，再决定如何处理。")
            SessionHistoryView(store: store)
            Surface {
                VStack(alignment: .leading, spacing: 12) {
                    Label("没有窗口，或点击没有响应", systemImage: "window.badge.ellipsis").font(.headline)
                    Text("先结束对局，使用“结束三国杀”退出当前环境，再启动一次。原版回退在“运行环境”中选择。")
                        .font(.callout).foregroundStyle(.secondary)
                    Button("结束三国杀…") { openWindow(id: "main"); store.confirmExit = true }.disabled(!store.canExit)
                }
            }
            Surface {
                VStack(alignment: .leading, spacing: 12) {
                    Label("导出诊断摘要", systemImage: "doc.text.magnifyingglass").font(.headline)
                    Text("包含版本、检查结果、进程数量、网络运行模式与已确认的使用记录统计。账号、登录态、原始日志及代理配置不会加入摘要。")
                        .font(.callout).foregroundStyle(.secondary)
                    Button("检查并导出…") {
                        Task {
                            exporting = true
                            defer { exporting = false }
                            do { exported = try await DiagnosticSavePanel.save(store.diagnosticData()) }
                            catch { store.problem = error.localizedDescription }
                        }
                    }.disabled(store.isBusy || exporting).accessibilityIdentifier("export-diagnostic")
                    if exported { Label("摘要已保存到你选择的位置。", systemImage: "checkmark.circle").font(.caption).foregroundStyle(.secondary) }
                }
            }
            Surface {
                VStack(alignment: .leading, spacing: 10) {
                    Text("当前验证范围").font(.headline)
                    Text("当前 Mac 已完成多次启动与对局验证，声音和中文输入正常。用户已验收多账号登录、账号切换及网络切换和中断；其他 Mac 尚未实测。")
                        .font(.callout).foregroundStyle(.secondary)
                    Text("此应用不会修改 Surge 设置，也不会操作应用宝环境。")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
        }.padding(30)
    }
}
