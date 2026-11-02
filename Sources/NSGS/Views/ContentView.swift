import SwiftUI

struct ContentView: View {
    @Bindable var store: LauncherStore

    var body: some View {
        PlayView(store: store)
            .alert("结束三国杀？", isPresented: $store.confirmExit) {
                Button("继续游玩", role: .cancel) {}
                Button("结束三国杀", role: .destructive) { Task { await store.perform(.quit) } }
            } message: {
                Text("请先完成当前对局。确认后将关闭本次游戏和 Steam；无响应时仅清理这套 NSGS 环境的残留进程。")
            }
    }
}

struct AuxiliaryView<Content: View>: View {
    @Bindable var store: LauncherStore
    @ViewBuilder var content: () -> Content

    var body: some View {
        VStack(spacing: 0) {
            if let problem = store.problem {
                Label(problem, systemImage: "exclamationmark.triangle")
                    .font(.callout).frame(maxWidth: .infinity, alignment: .leading)
                    .padding(16).background(.quaternary)
            }
            ScrollView { content() }
        }
        .frame(minWidth: 580, minHeight: 480)
        .toolbar {
            Button { Task { await store.refresh(full: true) } } label: {
                Label("检查环境", systemImage: "arrow.clockwise")
            }.disabled(store.isBusy || store.refreshing)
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
