import SwiftUI
import NSGSCore

struct SessionHistoryView: View {
    @Bindable var store: LauncherStore
    @State private var recordingMatch = false
    var body: some View {
        Surface {
            VStack(alignment: .leading, spacing: 12) {
                Label("使用记录", systemImage: "clock.arrow.circlepath").font(.headline)
                Text("进程状态由程序记录；大厅、对局和体验由你确认。记录只保存在本机。")
                    .font(.callout).foregroundStyle(.secondary)
                if store.snapshot?.trackingError == true {
                    Label("本地记录暂不可用，游戏操作仍可继续。请保留原记录并检查目录权限。", systemImage: "exclamationmark.triangle")
                        .font(.callout).foregroundStyle(.orange)
                }
                if let session = store.recentSession {
                    if let date = session.requestedDate {
                        Text("最近启动：\(date.formatted(date: .abbreviated, time: .shortened))")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Text(session.userHall ? "已确认进入大厅" : session.gameSeenAt != nil ? "已检测到游戏，等待实际体验确认" : "尚未确认游戏可用")
                    HStack {
                        Button(session.userSteam ? "Steam 已确认可用" : "确认 Steam 可用") {
                            Task { await store.record(.steam, session: session) }
                        }.disabled(store.isBusy || session.userSteam || session.steamSeenAt == nil)
                        Button(session.userHall ? "大厅已确认" : "确认进入大厅") {
                            Task { await store.record(.hall, session: session) }
                        }.disabled(store.isBusy || session.userHall || session.gameSeenAt == nil)
                        Button("记录完成一局…") { recordingMatch = true }
                            .disabled(store.isBusy || session.gameSeenAt == nil)
                    }
                    Text("本次：\(session.matches) 局，已确认时长 \(session.confirmedMinutes) 分钟；另有 \(session.unmeasuredMatches) 局未记时长。")
                        .font(.caption).foregroundStyle(.secondary)
                    Text("声音：\(session.audio.title) · 中文输入：\(session.input.title)")
                        .font(.caption).foregroundStyle(.secondary)
                    if let exit = session.exitMethod { Text(exit.title).font(.caption).foregroundStyle(.secondary) }
                    HStack {
                        Button("记录启动异常") { Task { await store.record(.startupProblem, session: session) } }
                        Button("记录掉线") { Task { await store.record(.disconnect, session: session) } }
                    }.font(.caption).disabled(store.isBusy)
                } else {
                    Text("下次通过 NSGS 启动后开始记录。以往未计时的对局不会自动补入。")
                        .font(.callout).foregroundStyle(.secondary)
                }
            }
        }
        .sheet(isPresented: $recordingMatch) {
            if let session = store.recentSession { MatchRecordView(store: store, session: session) }
        }
    }
}

private struct MatchRecordView: View {
    @Bindable var store: LauncherStore
    let session: SessionRecord
    @Environment(\.dismiss) private var dismiss
    @State private var minutes = ""
    @State private var audio = UserCheck.unknown
    @State private var input = UserCheck.unknown
    @State private var eventID = UUID()
    private var durationValid: Bool { minutes.isEmpty || Int(minutes).map { (1...240).contains($0) } == true }
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("记录刚完成的一局").font(.title2.bold())
            Text("填写这局实际游玩的大约分钟数。不确定时留空，不会用启动器运行时间代替。")
                .font(.callout).foregroundStyle(.secondary)
            Form {
                TextField("游玩分钟数（可留空）", text: $minutes)
                Picker("声音", selection: $audio) {
                    ForEach(UserCheck.allCases, id: \.self) { Text($0.title).tag($0) }
                }
                Picker("中文输入", selection: $input) {
                    ForEach(UserCheck.allCases, id: \.self) { Text($0.title).tag($0) }
                }
            }
            if !durationValid { Text("请输入 1–240 的整数，或留空。").foregroundStyle(.orange).font(.caption) }
            HStack {
                Button("取消") { dismiss() }.keyboardShortcut(.cancelAction)
                Spacer()
                Button("保存本局记录") {
                    Task {
                        if await store.record(.match, session: session, eventID: eventID,
                                              minutes: Int(minutes), audio: audio, input: input) { dismiss() }
                    }
                }.buttonStyle(.borderedProminent).disabled(store.isBusy || !durationValid)
            }
        }.padding(24).frame(width: 460).interactiveDismissDisabled(store.isBusy)
    }
}
