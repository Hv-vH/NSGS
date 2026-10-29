import SwiftUI
import AppKit
import NSGSCore

@main
struct NSGSApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @State private var store = LauncherStore()

    var body: some Scene {
        Window("NSGS", id: "main") {
            ContentView(store: store)
                .frame(minWidth: 800, minHeight: 560)
                .onAppear { delegate.store = store }
                .task { await store.startMonitoring() }
        }
        .defaultSize(width: 900, height: 620)
        .commands { LauncherCommands(store: store) }
        Settings { SettingsView(store: store).frame(width: 540) }
    }
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate {
    weak var store: LauncherStore?
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag { sender.windows.first { $0.title == "NSGS" }?.makeKeyAndOrderFront(nil) }
        return true
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if store?.isBusy == true {
            store?.problem = "正在处理启动或退出，请等待完成后关闭 NSGS。"
            return .terminateCancel
        }
        return .terminateNow
    }
}

struct LauncherCommands: Commands {
    @Bindable var store: LauncherStore
    @Environment(\.openWindow) private var openWindow
    var body: some Commands {
        CommandGroup(replacing: .newItem) {
            Button("显示 NSGS") { openWindow(id: "main") }.keyboardShortcut("0")
        }
        CommandMenu("游戏") {
            Button("开始游戏") { Task { await store.perform(.game) } }
                .keyboardShortcut(.return).disabled(!store.canStart)
            Button("打开 Steam") { Task { await store.perform(.steam) } }.disabled(!store.canOpenSteam)
            Divider()
            Button("结束运行…") { store.confirmExit = true }
                .keyboardShortcut("e", modifiers: [.command, .shift]).disabled(!store.canExit)
            Button("重新检查环境") { Task { await store.refresh(full: true) } }.disabled(store.isBusy)
        }
    }
}
