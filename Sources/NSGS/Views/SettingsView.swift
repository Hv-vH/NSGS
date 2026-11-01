import SwiftUI
import UniformTypeIdentifiers

struct SettingsView: View {
    @Bindable var store: LauncherStore
    @State private var choosingDirectory = false
    var body: some View {
        Form {
            Section("运行目录") {
                Text("选择这台 Mac 上已经准备好的 NSGS 项目目录。").foregroundStyle(.secondary)
                Text(store.root.path).font(.caption.monospaced()).textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                Button("选择目录…") { choosingDirectory = true }.disabled(!store.canChangeDirectory)
                if !store.canChangeDirectory { Text("结束运行后才能更改目录。").font(.caption).foregroundStyle(.secondary) }
            }
            Section {
                Text("首次使用安装包时，请选择已有 NSGS 目录。应用使用其中的引擎和游戏文件；移动或删除该目录会影响启动。")
                    .font(.callout).foregroundStyle(.secondary)
            }
        }.formStyle(.grouped).padding(12)
        .fileImporter(isPresented: $choosingDirectory, allowedContentTypes: [.folder]) { result in
            switch result {
            case .success(let url): Task { await store.chooseDirectory(url) }
            case .failure(let error): store.problem = error.localizedDescription
            }
        }
    }
}
