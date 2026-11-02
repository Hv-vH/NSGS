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
                .frame(width: 580, height: 420)
                .onAppear { delegate.store = store }
                .task { await store.startMonitoring() }
        }
        .windowStyle(.hiddenTitleBar)
        .windowResizability(.contentSize)
        .defaultSize(width: 580, height: 420)
        .commands { LauncherCommands(store: store) }
        Window("运行环境", id: "runtime") {
            AuxiliaryView(store: store) { RuntimeView(store: store) }
        }.defaultSize(width: 680, height: 620)
        Window("诊断与恢复", id: "diagnostics") {
            AuxiliaryView(store: store) { DiagnosticsView(store: store) }
        }.defaultSize(width: 720, height: 680)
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
            Button("开始三国杀") { Task { await store.startGame() } }
                .keyboardShortcut(.return).disabled(!store.canPressStart)
            Button("打开 Steam") { Task { await store.perform(.steam) } }.disabled(!store.canOpenSteam)
            Divider()
            Button("结束三国杀…") { openWindow(id: "main"); store.confirmExit = true }
                .keyboardShortcut("e", modifiers: [.command, .shift]).disabled(!store.canExit)
        }
        CommandMenu("工具") {
            Button("运行环境…") { openWindow(id: "runtime") }
            Button("诊断与使用记录…") { openWindow(id: "diagnostics") }
            Divider()
            Button("重新检查环境") { Task { await store.refresh(full: true) } }.disabled(store.isBusy)
        }
    }
}
