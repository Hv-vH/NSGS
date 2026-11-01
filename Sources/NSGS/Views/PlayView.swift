import SwiftUI
import NSGSCore

struct PlayView: View {
    @Bindable var store: LauncherStore
    var body: some View {
        VStack(alignment: .leading, spacing: 24) {
            PageHeading(title: "三国杀", subtitle: "你的独立游戏环境，随时准备开局。")
            Surface {
                VStack(alignment: .leading, spacing: 22) {
                    HStack(spacing: 14) {
                        Image(systemName: "suit.spade.fill")
                            .font(.system(size: 32)).foregroundStyle(.orange)
                            .frame(width: 66, height: 66)
                            .background(.orange.opacity(0.1), in: RoundedRectangle(cornerRadius: 14))
                        VStack(alignment: .leading, spacing: 5) {
                            Text("三国杀 · Steam 版").font(.title2.bold())
                            Text(store.selected.title).font(.subheadline).foregroundStyle(.secondary)
                        }
                        Spacer()
                        if store.isBusy || store.current?.phase == .starting { ProgressView().controlSize(.small) }
                    }
                    Divider()
                    VStack(alignment: .leading, spacing: 8) {
                        Label(store.phaseTitle, systemImage: store.current?.issues.isEmpty == false ? "exclamationmark.triangle" : store.current?.isActive == true ? "circle.inset.filled" : "checkmark.circle")
                            .font(.headline).foregroundStyle(store.problem == nil ? .primary : .secondary)
                        Text(store.explanation).font(.callout).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    HStack(spacing: 12) {
                        Button { Task { await store.perform(.game) } } label: {
                            Label("开始游戏", systemImage: "play.fill").frame(minWidth: 116)
                        }.buttonStyle(.borderedProminent).controlSize(.large).disabled(!store.canStart)
                            .accessibilityIdentifier("start-game")
                        Button("打开 Steam") { Task { await store.perform(.steam) } }
                            .controlSize(.large).disabled(!store.canOpenSteam)
                        Spacer(minLength: 0)
                        Button("结束运行…") { store.confirmExit = true }
                            .controlSize(.large).disabled(!store.canExit).accessibilityIdentifier("end-session")
                    }
                }
            }
            if store.snapshot?.hasOtherActive(store.selected) == true {
                Label("另一套环境正在运行，请先在“运行环境”中管理并退出。", systemImage: "exclamationmark.circle")
                    .font(.callout).foregroundStyle(.orange)
            }
            if let notice = store.notice {
                Label(notice, systemImage: "info.circle").font(.callout).foregroundStyle(.secondary)
            }
            if store.snapshot == nil || store.current?.checks["ownership"] != true {
                SettingsLink { Label("选择运行目录", systemImage: "folder") }
            }
            VStack(alignment: .leading, spacing: 8) {
                Label("结束对局后使用“结束运行”", systemImage: "power")
                Text("关闭这个启动器会保留游戏。只关闭游戏窗口，也可能留下后台进程。")
                    .font(.caption).foregroundStyle(.secondary)
            }.font(.callout)
            HStack {
                Label("沿用当前网络设置", systemImage: "network")
                Spacer()
                if let date = store.lastUpdated { Text(date, format: .dateTime.hour().minute().second()) }
            }.font(.caption).foregroundStyle(.tertiary)
        }.padding(30)
    }
}
