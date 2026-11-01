import Foundation

public struct DiagnosticReport: Encodable, Sendable {
    public struct Usage: Encodable, Sendable {
        let profile: ProfileID
        let recordedColdStarts: Int
        let userConfirmedColdStarts: Int
        let userConfirmedMatches: Int
        let userConfirmedMinutes: Int
        let matchesWithoutDuration: Int
        let reportedStartupProblems: Int
        let reportedDisconnects: Int
    }
    public struct Profile: Encodable, Sendable {
        let id: ProfileID
        let phase: SessionPhase
        let processCount: Int
        let checks: [String: Bool]
        let issueCodes: [String]
    }
    let format = "NSGS diagnostic summary v1"
    let exportedAt: Date
    let applicationVersion: String
    let systemVersion: String
    let selectedProfile: ProfileID
    let profiles: [Profile]
    let surgeModes: [String: String]
    let recentUsage: [Usage]
    let trackingAvailable: Bool
    let privacy = "No account data, filesystem paths, raw logs, proxy nodes or subscription URLs are included."

    public init(snapshot: RuntimeSnapshot, selected: ProfileID, appVersion: String, systemVersion: String) {
        exportedAt = Date(); applicationVersion = appVersion; self.systemVersion = systemVersion; selectedProfile = selected
        let allowedChecks: Set<String> = ["ownership", "engine", "steam", "game", "integrity"]
        let allowedIssues: Set<String> = ["configuration_changed", "configuration_missing", "migration_incomplete", "ownership_invalid", "engine_missing", "integrity_failed", "steam_missing_or_architecture", "game_missing_or_architecture"]
        profiles = (snapshot.profiles ?? []).map {
            Profile(id: $0.id, phase: $0.phase, processCount: $0.processCount,
                    checks: $0.checks.filter { allowedChecks.contains($0.key) },
                    issueCodes: $0.issues.map { allowedIssues.contains($0) ? $0 : "unclassified" })
        }
        let allowedKeys: Set<String> = ["system_proxy", "enhanced_mode", "mode"]
        let allowedValues: Set<String> = ["On", "Off", "rule", "direct", "global", "unknown"]
        surgeModes = (snapshot.surge ?? [:]).filter { allowedKeys.contains($0.key) && allowedValues.contains($0.value) }
        trackingAvailable = snapshot.trackingError != true
        recentUsage = ProfileID.allCases.map { id in
            let records = (snapshot.sessions ?? []).filter { $0.profile == id }
            return Usage(profile: id, recordedColdStarts: records.filter(\.coldStart).count,
                         userConfirmedColdStarts: records.filter { $0.coldStart && $0.confirmedStart }.count,
                         userConfirmedMatches: records.reduce(0) { $0 + $1.matches },
                         userConfirmedMinutes: records.reduce(0) { $0 + $1.confirmedMinutes },
                         matchesWithoutDuration: records.reduce(0) { $0 + $1.unmeasuredMatches },
                         reportedStartupProblems: records.filter(\.startupProblem).count,
                         reportedDisconnects: records.filter(\.disconnect).count)
        }
    }
    public func data() throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        encoder.dateEncodingStrategy = .iso8601
        return try encoder.encode(self)
    }
}
