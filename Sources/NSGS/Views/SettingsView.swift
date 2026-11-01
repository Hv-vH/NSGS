import SwiftUI
import AppKit

struct SettingsView: View {
    @Bindable var store: LauncherStore
    @State private var choosingDirectory = false
    var body: some View {
        Form {
            Section("运行目录") {
                Text("选择这台 Mac 上已经准备好的 NSGS 运行目录。").foregroundStyle(.secondary)
                Text(store.root.path).font(.caption.monospaced()).textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                Button("选择目录…", action: chooseDirectory)
                    .disabled(choosingDirectory || !store.canChangeDirectory)
                if !store.canChangeDirectory { Text("结束运行后才能更改目录。").font(.caption).foregroundStyle(.secondary) }
            }
            Section {
                Text("已准备的标准运行目录可自动识别。这里仅切换使用位置，不搬动文件；请保留所选目录中的游戏和运行数据。")
                    .font(.callout).foregroundStyle(.secondary)
            }
        }.formStyle(.grouped).padding(12)
    }

    @MainActor
    private func chooseDirectory() {
        guard !choosingDirectory, store.canChangeDirectory else { return }
        let panel = NSOpenPanel()
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.canCreateDirectories = false
        panel.allowsMultipleSelection = false
        panel.directoryURL = store.root
        panel.prompt = "选择运行目录"
        choosingDirectory = true
        let completion: (NSApplication.ModalResponse) -> Void = { response in
            Task { @MainActor in
                choosingDirectory = false
                guard response == .OK, let url = panel.url else { return }
                await store.chooseDirectory(url)
            }
        }
        if let window = NSApp.keyWindow {
            panel.beginSheetModal(for: window, completionHandler: completion)
        } else {
            panel.begin(completionHandler: completion)
        }
    }
}
