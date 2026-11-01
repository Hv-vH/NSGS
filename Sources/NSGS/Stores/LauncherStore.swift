import Foundation
import Observation
import NSGSCore
import OSLog

@MainActor @Observable
final class LauncherStore {
    var root: URL
    var selected: ProfileID
    var snapshot: RuntimeSnapshot?
    var inspection: RuntimeSnapshot?
    var isBusy = false
    var refreshing = false
    var problem: String?
    var notice: String?
    var confirmExit = false
    var lastUpdated: Date?
    private var generation = 0
    private var started = false
    private var monitor: Task<Void, Never>?
    private let client: RuntimeClient
    private let logger = Logger(subsystem: "io.github.Hv-vH.NSGS", category: "Runtime")

    init(bundle: Bundle = .main, preferences: UserDefaults = .standard) {
        let resources = bundle.resourceURL ?? bundle.bundleURL
        client = RuntimeClient(service: resources.appendingPathComponent("scripts/launcher_service.py"))
        let installation = resources.appendingPathComponent("installation.json")
        let configuration = (try? Data(contentsOf: installation)).flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: String] }
        let home = URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true)
        let managed = home.appendingPathComponent("Library/Application Support/NSGS", isDirectory: true)
        root = RuntimeLocation.resolve(saved: preferences.string(forKey: "runtimeDirectory"),
                                       bundled: configuration?["root"], managed: managed, home: home)
        selected = ProfileID(rawValue: preferences.string(forKey: "profile") ?? "") ?? .smooth
    }

    var current: ProfileSnapshot? { snapshot?.profile(selected) }
    var canStart: Bool { ActionPolicy.canStart(snapshot, profile: selected, busy: isBusy) && inspection?.profile(selected)?.checks["integrity"] != false }
    var canExit: Bool { !isBusy && current?.isActive == true }
    var canOpenSteam: Bool { ActionPolicy.canOpenSteam(snapshot, profile: selected, busy: isBusy) && inspection?.profile(selected)?.checks["integrity"] != false }
    var recentSession: SessionRecord? { snapshot?.sessions?.first { $0.profile == selected } }
    var canChangeDirectory: Bool { !isBusy && snapshot?.anyActive != true }
    var phaseTitle: String {
        if isBusy { return "正在处理" }
        guard let current else { return refreshing ? "正在检查" : "需要检查环境" }
        if (!current.issues.isEmpty || inspection?.profile(selected)?.checks["integrity"] == false) && !current.isActive { return "环境需要处理" }
        return current.phase.title
    }
    var explanation: String {
        guard let current else { return "选择已经准备好的 NSGS 目录，然后检查环境。" }
        if let issue = current.issues.first { return RuntimeFailure.message(for: issue) }
        if inspection?.profile(selected)?.checks["integrity"] == false { return RuntimeFailure.message(for: "integrity_failed") }
        switch current.phase {
        case .idle: return "从这套独立的 Steam 环境启动三国杀。账号验证在 Steam 窗口中完成。"
        case .starting: return "Steam 可能正在更新或恢复登录。请查看 Steam 窗口，启动期间不重复提交。"
        case .game: return "已检测到三国杀进程。若没有游戏窗口，可在结束对局后点击“结束运行”清理。"
        case .steam: return "Steam 进程正在运行，可以继续启动三国杀。"
        case .background: return "仍有本环境的后台进程。可以继续启动，或结束运行后重试。"
        }
    }

    func startMonitoring() async {
        guard !started else { return }
        started = true
        await refresh(full: true)
        monitor = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(5))
                guard !Task.isCancelled, let self else { return }
                await self.refresh()
            }
        }
    }

    func refresh(full: Bool = false) async {
        guard !isBusy, !refreshing else { return }
        refreshing = true
        let revision = generation
        defer { refreshing = false }
        do {
            let result = try await client.perform(full ? .inspect : .status, root: root, profile: selected)
            guard revision == generation, !isBusy else { return }
            apply(result, full: full)
        } catch {
            guard revision == generation, !isBusy else { return }
            snapshot = nil
            problem = error.localizedDescription
        }
    }

    private func apply(_ result: RuntimeSnapshot, full: Bool = false) {
        snapshot = result; lastUpdated = Date(); problem = nil
        if full { inspection = result }
        // Adopt an already-running session for management; never start it here.
        let active = result.profiles?.filter(\.isActive) ?? []
        if active.count == 1 && current?.isActive != true { setProfile(active[0].id) }
    }

    func perform(_ action: RuntimeAction) async {
        guard !isBusy else { return }
        if action == .game && !canStart { return }
        if action == .steam && !canOpenSteam { return }
        if action == .quit && !canExit { return }
        generation += 1; isBusy = true; problem = nil; notice = nil
        logger.info("action_started action=\(action.rawValue, privacy: .public) profile=\(self.selected.rawValue, privacy: .public)")
        do {
            let result = try await client.perform(action, root: root, profile: selected)
            apply(result)
            notice = action == .quit ? "本环境已退出。" : result.outcome == "already_running" ? "已在运行，未重复启动。" : nil
            logger.info("action_completed action=\(action.rawValue, privacy: .public)")
        } catch {
            problem = error.localizedDescription
            logger.error("action_failed action=\(action.rawValue, privacy: .public)")
        }
        isBusy = false
    }

    func record(_ observation: UserObservation, session: SessionRecord, eventID: UUID = UUID(),
                minutes: Int? = nil, audio: UserCheck = .unknown, input: UserCheck = .unknown) async -> Bool {
        guard !isBusy else { return false }
        generation += 1; isBusy = true
        defer { isBusy = false }
        do {
            let result = try await client.record(observation, sessionID: session.id, eventID: eventID,
                                                 root: root, profile: session.profile, minutes: minutes, audio: audio, input: input)
            apply(result)
            notice = "体验记录已保存在本机。"
            logger.info("user_observation_saved kind=\(observation.rawValue, privacy: .public)")
            return true
        } catch {
            problem = error.localizedDescription
            logger.error("user_observation_failed")
            return false
        }
    }

    func canSelect(_ id: ProfileID) -> Bool {
        guard !isBusy, let snapshot else { return false }
        return id == selected || ActionPolicy.canSwitch(snapshot, busy: false) || snapshot.profile(id)?.isActive == true
    }

    func selectProfile(_ id: ProfileID) {
        guard canSelect(id) else { return }
        setProfile(id)
        notice = "下次启动使用“\(id.title)”。没有修改运行文件。"
    }

    private func setProfile(_ id: ProfileID) {
        selected = id
        UserDefaults.standard.set(id.rawValue, forKey: "profile")
    }

    func chooseDirectory(_ url: URL) async {
        guard canChangeDirectory else { return }
        generation += 1; root = url.standardizedFileURL.resolvingSymlinksInPath()
        snapshot = nil; inspection = nil; problem = nil; notice = nil
        UserDefaults.standard.set(root.path, forKey: "runtimeDirectory")
        // An in-flight old-directory read is discarded by its generation check.
        while refreshing { try? await Task.sleep(for: .milliseconds(100)) }
        await refresh(full: true)
    }

    func diagnosticData() async throws -> Data {
        guard !isBusy else { throw RuntimeFailure.rejected("action_in_progress") }
        generation += 1; isBusy = true
        defer { isBusy = false }
        let result = try await client.perform(.inspect, root: root, profile: selected)
        apply(result, full: true)
        return try DiagnosticReport(snapshot: result, selected: selected,
                                    appVersion: Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "development",
                                    systemVersion: ProcessInfo.processInfo.operatingSystemVersionString).data()
    }
}
