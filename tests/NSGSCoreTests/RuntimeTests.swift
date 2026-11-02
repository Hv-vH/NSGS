import XCTest
@testable import NSGSCore

final class RuntimeTests: XCTestCase {
    func fixture(game: [Int] = [], server: [Int] = [], otherGame: [Int] = [], pending: Bool = false,
                 issues: [String] = [], extra: [String: Any] = [:], sessions: [[String: Any]] = []) throws -> RuntimeSnapshot {
        var first: [String: Any] = ["id": ProfileID.smooth.rawValue, "issues": issues,
                                    "checks": ["integrity": true], "game_pids": game, "steam_pids": [],
                                    "server_pids": server, "helper_pids": [], "launch_pending": pending]
        for (key, value) in extra { first[key] = value }
        let second: [String: Any] = ["id": ProfileID.original.rawValue, "issues": [], "checks": [:],
                                     "game_pids": otherGame, "steam_pids": [], "server_pids": [],
                                     "helper_pids": [], "launch_pending": false]
        return try RuntimeClient.decode(JSONSerialization.data(withJSONObject: ["schema": 1, "ok": true, "profiles": [first, second], "sessions": sessions,
            "surge": ["mode": "rule", "node": "private-node", "system_proxy": "https://secret.invalid"]]))
    }

    func testChildGameAndBackgroundAreNotReportedAsIdle() throws {
        XCTAssertEqual(try fixture(game: [12]).profile(.smooth)?.phase, .game)
        XCTAssertEqual(try fixture(server: [13]).profile(.smooth)?.phase, .background)
        XCTAssertEqual(try fixture(pending: true).profile(.smooth)?.phase, .starting)
    }

    func testDuplicateLaunchAndSwitchWhileRunningAreRejected() throws {
        let active = try fixture(game: [12])
        XCTAssertFalse(ActionPolicy.canStart(active, profile: .smooth, busy: false))
        XCTAssertFalse(ActionPolicy.canStart(active, profile: .original, busy: false))
        XCTAssertFalse(ActionPolicy.canSwitch(active, busy: false))
        XCTAssertFalse(ActionPolicy.canStart(nil, profile: .smooth, busy: false))
        XCTAssertTrue(ActionPolicy.canSwitch(try fixture(), busy: false))
    }

    func testMissingGameAllowsOpeningSteamButNotLaunchingGame() throws {
        let missing = try fixture(issues: ["game_missing_or_architecture"])
        XCTAssertTrue(ActionPolicy.canOpenSteam(missing, profile: .smooth, busy: false))
        XCTAssertFalse(ActionPolicy.canStart(missing, profile: .smooth, busy: false))
    }

    func testInitialX86UpdaterCannotBypassNormalGameOrIntegrityGuards() throws {
        let issues = ["steam_missing_or_architecture", "game_missing_or_architecture"]
        let verified = try fixture(issues: issues, extra: ["checks": ["bootstrap_steam": true, "integrity": true]])
        XCTAssertTrue(ActionPolicy.canContinueSetup(verified, profile: .smooth, busy: false))
        XCTAssertFalse(ActionPolicy.canStart(verified, profile: .smooth, busy: false))
        XCTAssertFalse(ActionPolicy.canOpenSteam(verified, profile: .smooth, busy: false))
        XCTAssertFalse(ActionPolicy.canContinueSetup(try fixture(issues: issues), profile: .smooth, busy: false))
        XCTAssertFalse(ActionPolicy.canContinueSetup(try fixture(issues: issues + ["integrity_failed"], extra: ["checks": ["bootstrap_steam": true]]), profile: .smooth, busy: false))
        XCTAssertFalse(ActionPolicy.canContinueSetup(verified, profile: .smooth, busy: true))
        XCTAssertFalse(ActionPolicy.canContinueSetup(try fixture(otherGame: [20], issues: issues, extra: ["checks": ["bootstrap_steam": true]]), profile: .smooth, busy: false))
    }

    func testUnknownProtocolOrMissingProfileIsRejected() {
        for text in ["{}", "{\"schema\":2,\"ok\":true}", "{\"schema\":1,\"ok\":true,\"profiles\":[]}"] {
            XCTAssertThrowsError(try RuntimeClient.decode(Data(text.utf8)))
        }
    }

    func testDiagnosticExportUsesAllowlistRatherThanRawReply() throws {
        let snapshot = try fixture(issues: ["private-account-data"], extra: ["raw_log": "private-account-data", "path": "/Users/private-account-data",
            "checks": ["integrity": true, "private-account-data": true]])
        let report = DiagnosticReport(snapshot: snapshot, selected: .smooth, appVersion: "0.2.0", systemVersion: "macOS test")
        let text = String(decoding: try report.data(), as: UTF8.self)
        for secret in ["private-account-data", "private-node", "secret.invalid", "/Users/"] { XCTAssertFalse(text.contains(secret)) }
        XCTAssertTrue(text.contains("integrity")); XCTAssertTrue(text.contains("rule"))
    }

    func testProcessArgumentsAreNotInterpretedByShell() throws {
        let text = "中文 路径; $(echo must-not-run) `id`"
        let command = ProcessCommand(executable: URL(fileURLWithPath: "/usr/bin/printf"), arguments: ["%s", text], timeout: 3)
        XCTAssertEqual(String(decoding: try ProcessExecutor.run(command), as: UTF8.self), text)
    }

    func testHelperTimeoutIsBounded() {
        let start = Date()
        XCTAssertThrowsError(try ProcessExecutor.run(ProcessCommand(executable: URL(fileURLWithPath: "/bin/sleep"), arguments: ["3"], timeout: 0.1))) { error in
            guard case RuntimeFailure.timeout = error else { return XCTFail("Expected timeout") }
        }
        XCTAssertLessThan(Date().timeIntervalSince(start), 2.5)
    }

    func session() -> [String: Any] {
        ["id": String(repeating: "a", count: 32), "profile": ProfileID.smooth.rawValue,
         "requested_at": "2026-10-29T13:00:00.123456+00:00", "cold_start": true,
         "game_seen_at": "2026-10-29T13:00:05.123456+00:00", "user_steam": false, "user_hall": false,
         "matches": 0, "confirmed_minutes": 0, "unmeasured_matches": 0, "audio": "unknown", "input": "unknown",
         "startup_problem": false, "disconnect": false, "unexpected_secret": "private-session-data"]
    }

    func testProcessEvidenceDoesNotBecomeConfirmedUsageOrLeakExtraFields() throws {
        let snapshot = try fixture(sessions: [session()])
        XCTAssertFalse(try XCTUnwrap(snapshot.sessions?.first).confirmedStart)
        let text = String(decoding: try DiagnosticReport(snapshot: snapshot, selected: .smooth,
                          appVersion: "test", systemVersion: "test").data(), as: UTF8.self)
        XCTAssertFalse(text.contains("private-session-data"))
        XCTAssertTrue(text.contains("userConfirmedColdStarts"))
    }

    func testMalformedOrDuplicatedSessionCannotInflateSummary() throws {
        var invalid = session(); invalid["matches"] = -1
        XCTAssertThrowsError(try fixture(sessions: [invalid]))
        invalid = session(); invalid["confirmed_minutes"] = 5
        XCTAssertThrowsError(try fixture(sessions: [invalid]))
        XCTAssertThrowsError(try fixture(sessions: [session(), session()]))
    }
}
