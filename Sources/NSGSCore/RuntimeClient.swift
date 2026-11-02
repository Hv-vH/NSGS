import Foundation
import Darwin

public struct ProcessCommand: Sendable {
    public let executable: URL
    public let arguments: [String]
    public let timeout: TimeInterval
    public init(executable: URL, arguments: [String], timeout: TimeInterval) {
        self.executable = executable; self.arguments = arguments; self.timeout = timeout
    }
}

public enum ProcessExecutor {
    /// Regular files avoid pipe backpressure. Output is private, bounded and deleted.
    public static func run(_ command: ProcessCommand) throws -> Data {
        let manager = FileManager.default
        let folder = manager.temporaryDirectory.appendingPathComponent("NSGS-" + UUID().uuidString)
        try manager.createDirectory(at: folder, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
        defer { try? manager.removeItem(at: folder) }
        let out = folder.appendingPathComponent("stdout")
        let err = folder.appendingPathComponent("stderr")
        for file in [out, err] { manager.createFile(atPath: file.path, contents: nil, attributes: [.posixPermissions: 0o600]) }
        let stdout = try FileHandle(forWritingTo: out)
        let stderr = try FileHandle(forWritingTo: err)
        defer { try? stdout.close(); try? stderr.close() }
        let process = Process()
        process.executableURL = command.executable
        process.arguments = command.arguments
        // Never inherit injection variables into the interpreter.
        process.environment = ["PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": NSHomeDirectory(),
                               "TMPDIR": NSTemporaryDirectory(), "LANG": "en_US.UTF-8"]
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = stdout
        process.standardError = stderr
        do { try process.run() } catch { throw RuntimeFailure.unavailable }
        let deadline = Date().addingTimeInterval(command.timeout)
        while process.isRunning && Date() < deadline { Thread.sleep(forTimeInterval: 0.05) }
        if process.isRunning {
            process.terminate()
            let grace = Date().addingTimeInterval(1)
            while process.isRunning && Date() < grace { Thread.sleep(forTimeInterval: 0.05) }
            if process.isRunning { kill(process.processIdentifier, SIGKILL) }
            throw RuntimeFailure.timeout
        }
        process.waitUntilExit()
        let size = (try manager.attributesOfItem(atPath: out.path)[.size] as? NSNumber)?.intValue ?? 0
        guard size <= 512 * 1024 else { throw RuntimeFailure.invalidReply }
        return try Data(contentsOf: out)
    }
}

public actor RuntimeClient {
    private let service: URL
    private let interpreter: URL
    public init(service: URL, interpreter: URL = URL(fileURLWithPath: "/usr/bin/python3")) {
        self.service = service; self.interpreter = interpreter
    }

    public func perform(_ action: RuntimeAction, root: URL, profile: ProfileID) async throws -> RuntimeSnapshot {
        let command = ProcessCommand(executable: interpreter,
                                     arguments: ["-E", "-s", "-B", service.path, "--root", root.path, "--candidate", profile.rawValue, action.rawValue],
                                     timeout: action == .quit ? 55 : 30)
        let data = try await Task.detached(priority: .utility) { try ProcessExecutor.run(command) }.value
        return try Self.decode(data)
    }

    public func record(_ observation: UserObservation, sessionID: String, eventID: UUID, root: URL,
                       profile: ProfileID, minutes: Int?, audio: UserCheck, input: UserCheck) async throws -> RuntimeSnapshot {
        var arguments = ["-E", "-s", "-B", service.path, "--root", root.path, "--candidate", profile.rawValue,
                         "--session-id", sessionID, "--event-id", eventID.uuidString.lowercased().replacingOccurrences(of: "-", with: ""),
                         "--observation", observation.rawValue]
        if let minutes { arguments += ["--minutes", String(minutes)] }
        if observation == .match { arguments += ["--audio", audio.rawValue, "--input-state", input.rawValue] }
        arguments.append("report")
        let command = ProcessCommand(executable: interpreter, arguments: arguments, timeout: 30)
        let data = try await Task.detached(priority: .utility) { try ProcessExecutor.run(command) }.value
        return try Self.decode(data)
    }

    public nonisolated static func decode(_ data: Data) throws -> RuntimeSnapshot {
        guard let reply = try? JSONDecoder().decode(RuntimeSnapshot.self, from: data), reply.schema == 1 else {
            throw RuntimeFailure.invalidReply
        }
        guard reply.ok else { throw RuntimeFailure.rejected(reply.error ?? "inspection_failed") }
        guard let profiles = reply.profiles, Set(profiles.map(\.id)) == Set(ProfileID.allCases), profiles.count == 2 else {
            throw RuntimeFailure.invalidReply
        }
        if let sessions = reply.sessions {
            guard sessions.count <= 100, Set(sessions.map(\.id)).count == sessions.count,
                  sessions.allSatisfy({ record in
                      record.id.count == 32 && record.id.allSatisfy { "0123456789abcdef".contains($0) } &&
                      record.requestedDate != nil && (0...100000).contains(record.matches) &&
                      (0...record.matches).contains(record.unmeasuredMatches) &&
                      (0...(record.matches * 240)).contains(record.confirmedMinutes)
                  }) else { throw RuntimeFailure.invalidReply }
        }
        return reply
    }
}
