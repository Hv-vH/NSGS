import Foundation

public struct SetupClient: Sendable {
    public let resources: URL
    public var isAvailable: Bool {
        FileManager.default.fileExists(atPath: resources.appendingPathComponent("payload/runtime-manifest.json").path)
    }
    public var interpreter: URL { resources.appendingPathComponent("python/bin/python3.13") }
    public init(resources: URL) { self.resources = resources }

    public func prepare(root: URL) async throws {
        let command = ProcessCommand(executable: interpreter,
                                     arguments: ["-E", "-s", "-B", resources.appendingPathComponent("scripts/bootstrap_runtime.py").path,
                                                 "--root", root.path], timeout: 900)
        let data = try await Task.detached(priority: .utility) { try ProcessExecutor.run(command) }.value
        guard let reply = try? JSONDecoder().decode(SetupReply.self, from: data), reply.schema == 1 else {
            throw RuntimeFailure.invalidReply
        }
        guard reply.ok else { throw SetupFailure(code: reply.error ?? "setup_failed") }
    }

    public static func progress(root: URL) -> String? {
        let path = root.appendingPathComponent(".nsgs-runtime.json")
        guard let attributes = try? path.resourceValues(forKeys: [.isSymbolicLinkKey, .fileSizeKey]),
              attributes.isSymbolicLink != true, (attributes.fileSize ?? Int.max) < 16384,
              let data = try? Data(contentsOf: path),
              let value = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              value["created_by"] as? String == "nsgs-bootstrap-v1",
              value["status"] as? String == "preparing" else { return nil }
        switch value["stage"] as? String {
        case "extracting": return "首次准备：正在展开运行环境…"
        case "initializing": return "首次准备：正在配置游戏环境…"
        case "downloading_steam": return "首次准备：正在下载 Steam…"
        case "installing_steam": return "首次准备：正在安装 Steam…"
        case "updating_steam": return "首次准备：Steam 正在更新，请稍候…"
        default: return nil
        }
    }
}

private struct SetupReply: Decodable {
    let schema: Int
    let ok: Bool
    let error: String?
}

public struct SetupFailure: Error, LocalizedError, Sendable {
    public let code: String
    public var errorDescription: String? {
        switch code {
        case "rosetta_required": "这台 Mac 需要先安装 Rosetta。请按安装说明完成 Apple 的系统安装提示，再点击开始。"
        case "apple_silicon_required": "这个个人测试包适用于 Apple Silicon Mac。"
        case "existing_directory", "unsafe_path": "目标目录已有其他数据，已保留原文件。请从设置选择已有可用环境，或查看安装说明。"
        case "already_prepared": "运行环境已经准备完成，请重新检查环境。"
        case "insufficient_space": "磁盘可用空间不足。请至少预留 7 GB 用于环境准备，并为游戏另留下载空间。"
        case "steam_download_failed": "Steam 下载未完成。请检查当前网络后再次点击开始。"
        case "steam_installer_changed": "Steam 官方安装程序已更新，与此包的校验值不同。请使用更新后的 NSGS 安装包。"
        case "payload_checksum_failed", "invalid_payload": "安装包中的运行文件校验未通过，请重新获取安装包。"
        case "setup_in_progress": "另一个 NSGS 正在准备环境，请等待它完成。"
        default: "首次准备未完成，已保留进度。可以再次点击开始重试，详细信息请查看诊断窗口。"
        }
    }
}
