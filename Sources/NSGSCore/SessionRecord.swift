import Foundation

public enum UserCheck: String, Codable, CaseIterable, Sendable {
    case unknown, ok, problem
    public var title: String {
        switch self { case .unknown: "未检查"; case .ok: "正常"; case .problem: "有问题" }
    }
}

public enum ExitMethod: String, Codable, Sendable {
    case normal = "normal_shutdown", forced = "forced_prefix_stop", idle = "already_stopped"
    case observed = "observed_stopped", notObserved = "not_observed"
    public var title: String {
        switch self {
        case .normal: "正常退出"
        case .forced: "已清理本环境残留"
        case .idle: "退出时已无活动进程"
        case .observed: "已观察到停止，原因待确认"
        case .notObserved: "未观察到启动进程"
        }
    }
}

public enum UserObservation: String, Sendable {
    case steam = "steam_usable", hall, match, startupProblem = "startup_problem", disconnect
}

public struct SessionRecord: Codable, Sendable, Identifiable {
    public let id: String
    public let profile: ProfileID
    public let requestedAt: String
    public let coldStart: Bool
    public let steamSeenAt: String?
    public let gameSeenAt: String?
    public let endedAt: String?
    public let exitMethod: ExitMethod?
    public let commandMS: Int?
    public let steamAfterMS: Int?
    public let gameAfterMS: Int?
    public let userSteam: Bool
    public let userHall: Bool
    public let matches: Int
    public let confirmedMinutes: Int
    public let unmeasuredMatches: Int
    public let audio: UserCheck
    public let input: UserCheck
    public let startupProblem: Bool
    public let disconnect: Bool
    enum CodingKeys: String, CodingKey {
        case id, profile, matches, audio, input, disconnect
        case requestedAt = "requested_at", coldStart = "cold_start", steamSeenAt = "steam_seen_at"
        case gameSeenAt = "game_seen_at", endedAt = "ended_at", exitMethod = "exit_method"
        case commandMS = "command_ms", steamAfterMS = "steam_after_ms", gameAfterMS = "game_after_ms"
        case userSteam = "user_steam", userHall = "user_hall", confirmedMinutes = "confirmed_minutes"
        case unmeasuredMatches = "unmeasured_matches", startupProblem = "startup_problem"
    }
    public var confirmedStart: Bool { (userSteam || userHall) && !startupProblem }
    public var requestedDate: Date? {
        let parser = ISO8601DateFormatter()
        parser.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return parser.date(from: requestedAt)
    }
}
