import SwiftUI

enum Destination: String, CaseIterable, Identifiable {
    case play = "开始游戏", runtime = "运行环境", diagnostics = "诊断与恢复"
    var id: String { rawValue }
    var symbol: String {
        switch self { case .play: "play.circle"; case .runtime: "shippingbox"; case .diagnostics: "stethoscope" }
    }
}

struct ContentView: View {
    @Bindable var store: LauncherStore
    @State private var destination: Destination? = .play

    var body: some View {
        NavigationSplitView {
            List(Destination.allCases, selection: $destination) { item in
                Label(item.rawValue, systemImage: item.symbol).tag(item)
            }
            .listStyle(.sidebar)
            .navigationSplitViewColumnWidth(min: 165, ideal: 180, max: 220)
            .safeAreaInset(edge: .bottom) {
                VStack(alignment: .leading, spacing: 5) {
                    Text("NSGS").font(.headline)
                    Text("在 Mac 上玩三国杀").font(.caption).foregroundStyle(.secondary)
                    Text("\(Bundle.main.object(forInfoDictionaryKey: "NSGSChannelTitle") as? String ?? "开发版") · \(Bundle.main.object(forInfoDictionaryKey: "NSGSReleaseIdentifier") as? String ?? "development")")
                        .font(.caption2).foregroundStyle(.tertiary)
                }.frame(maxWidth: .infinity, alignment: .leading).padding(18)
            }
        } detail: {
            VStack(spacing: 0) {
                if let problem = store.problem {
                    Label(problem, systemImage: "exclamationmark.triangle.fill")
                        .font(.callout).foregroundStyle(.orange)
                        .frame(maxWidth: .infinity, alignment: .leading).padding(16)
                        .background(.orange.opacity(0.07))
                }
                ScrollView {
                    switch destination ?? .play {
                    case .play: PlayView(store: store)
                    case .runtime: RuntimeView(store: store)
                    case .diagnostics: DiagnosticsView(store: store)
                    }
                }
            }
            .toolbar {
                ToolbarItem {
                    Button { Task { await store.refresh(full: true) } } label: {
                        Label("检查环境", systemImage: "arrow.clockwise")
                    }.disabled(store.isBusy || store.refreshing).help("重新检查运行环境和进程状态")
                }
            }
        }
        .alert("结束本次运行？", isPresented: $store.confirmExit) {
            Button("取消", role: .cancel) {}
            Button("结束运行", role: .destructive) { Task { await store.perform(.quit) } }
        } message: {
            Text("请先结束对局。这会退出“\(store.selected.title)”中的三国杀和 Steam；无响应时会清理这套环境的残留进程。")
        }
    }
}

struct Surface<Content: View>: View {
    @ViewBuilder var content: () -> Content
    var body: some View {
        content().padding(22).frame(maxWidth: .infinity, alignment: .leading)
            .background(.quaternary.opacity(0.3), in: RoundedRectangle(cornerRadius: 18))
    }
}

struct PageHeading: View {
    let title: String
    let subtitle: String
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.system(size: 28, weight: .bold))
            Text(subtitle).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}
