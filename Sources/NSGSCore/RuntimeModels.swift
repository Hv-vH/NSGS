import Foundation

public enum ProfileID: String, Codable, CaseIterable, Sendable, Identifiable {
    case smooth = "sikarugir10-dxmt"
    case original = "sikarugir10"
    public var id: String { rawValue }
    public var title: String { self == .smooth ? "流畅版" : "原版回退" }
    public var detail: String { self == .smooth ? "已验证的日常配置" : "保留的原图形配置" }
}

public enum RuntimeAction: String, Sendable { case game, steam, quit, status, inspect; case bootstrapSteam = "bootstrap-steam" }
public enum SessionPhase: String, Codable, Sendable {
    case idle, starting, steam, game, background
    public var title: String {
        switch self {
        case .idle: "已就绪"
        case .starting: "正在启动"
        case .steam: "Steam 已启动"
        case .game: "三国杀进程运行中"
        case .background: "仍有后台进程"
        }
    }
}

public struct ProfileSnapshot: Codable, Sendable, Equatable, Identifiable {
    public let id: ProfileID
    public let issues: [String]
    public let checks: [String: Bool]
    public let gamePids: [Int]
    public let steamPids: [Int]
    public let serverPids: [Int]
    public let helperPids: [Int]
    public let launchPending: Bool

    enum CodingKeys: String, CodingKey {
        case id, issues, checks
        case gamePids = "game_pids", steamPids = "steam_pids"
        case serverPids = "server_pids", helperPids = "helper_pids", launchPending = "launch_pending"
    }
    public var phase: SessionPhase {
        if !gamePids.isEmpty { return .game }
        if launchPending { return .starting }
        if !steamPids.isEmpty { return .steam }
        if !serverPids.isEmpty || !helperPids.isEmpty { return .background }
        return .idle
    }
    public var isActive: Bool { phase != .idle }
    public var processCount: Int { Set(gamePids + steamPids + serverPids + helperPids).count }
}

public struct RuntimeSnapshot: Codable, Sendable {
    public let schema: Int
    public let ok: Bool
    public let checkedAt: String?
    public let profiles: [ProfileSnapshot]?
    public let error: String?
    public let outcome: String?
    public let surge: [String: String]?
    public let sessions: [SessionRecord]?
    public let trackingError: Bool?
    enum CodingKeys: String, CodingKey {
        case schema, ok, profiles, error, outcome, surge
        case checkedAt = "checked_at"
        case sessions, trackingError = "tracking_error"
    }
    public func profile(_ id: ProfileID) -> ProfileSnapshot? { profiles?.first { $0.id == id } }
    public var anyActive: Bool { profiles?.contains(where: \.isActive) ?? false }
    public func hasOtherActive(_ id: ProfileID) -> Bool {
        profiles?.contains { $0.id != id && $0.isActive } ?? false
    }
}

public enum RuntimeFailure: Error, LocalizedError, Sendable {
    case unavailable, timeout, invalidReply, rejected(String)
    public var errorDescription: String? {
        switch self {
        case .unavailable: "无法打开运行服务。请重新构建 NSGS，或检查已选择的运行目录。"
        case .timeout: "本次操作超时。游戏可能仍在运行，请刷新状态后再操作。"
        case .invalidReply: "无法确认运行状态。请重新检查环境，暂不进行启动或切换。"
        case .rejected(let code): Self.message(for: code)
        }
    }
    public static func message(for code: String) -> String {
        switch code {
        case "configuration_changed", "configuration_missing": "目录中的配置与此版本不一致。请选择已准备的 NSGS 目录；更新配置后需要重新构建应用。"
        case "ownership_invalid": "未找到有效的 NSGS 环境标记。不会操作这个运行环境。"
        case "migration_incomplete": "运行目录的复制尚未完成。请先选择原来的可用目录，完成校验后再切换。"
        case "engine_missing": "运行引擎尚未准备完成。请按项目中的准备流程完成安装。"
        case "integrity_failed": "运行组件校验未通过。请检查或恢复已验证的组件，再重新启动。"
        case "steam_missing_or_architecture": "未找到所需的 64 位 Windows Steam。请先完成环境准备。"
        case "game_missing_or_architecture": "未找到所需的 32 位三国杀。请在这套 Steam 中完成安装。"
        case "other_profile_active": "另一套环境仍在运行。请先结束对局并退出，再切换。"
        case "action_in_progress": "另一个启动或退出操作正在进行，请稍后刷新。"
        case "unsafe_path": "运行路径不在允许的目录内，已停止操作。"
        case "observation_failed": "体验记录未保存。请检查所选会话和时长后重试，原记录会保留。"
        default: "无法完成环境检查。请检查目录是否可用，再重试。"
        }
    }
}

public enum ActionPolicy {
    public static func canContinueSetup(_ snapshot: RuntimeSnapshot?, profile: ProfileID, busy: Bool) -> Bool {
        guard !busy, let snapshot, snapshot.ok, let current = snapshot.profile(profile),
              !current.isActive, !snapshot.hasOtherActive(profile), current.checks["bootstrap_steam"] == true else { return false }
        return current.issues.allSatisfy { ["game_missing_or_architecture", "steam_missing_or_architecture"].contains($0) }
    }
    public static func canOpenSteam(_ snapshot: RuntimeSnapshot?, profile: ProfileID, busy: Bool) -> Bool {
        guard !busy, let snapshot, snapshot.ok, let current = snapshot.profile(profile),
              !current.isActive, !snapshot.hasOtherActive(profile) else { return false }
        return current.issues.allSatisfy { $0 == "game_missing_or_architecture" }
    }
    public static func canStart(_ snapshot: RuntimeSnapshot?, profile: ProfileID, busy: Bool) -> Bool {
        guard !busy, let snapshot, snapshot.ok, let current = snapshot.profile(profile),
              current.issues.isEmpty, !snapshot.hasOtherActive(profile) else { return false }
        return current.phase != .game && current.phase != .starting
    }
    public static func canSwitch(_ snapshot: RuntimeSnapshot?, busy: Bool) -> Bool {
        guard !busy, let snapshot, snapshot.ok, snapshot.profiles?.count == ProfileID.allCases.count else { return false }
        return !snapshot.anyActive
    }
}
