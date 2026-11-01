import Foundation

public enum RuntimeLocation {
    /// A saved choice remains authoritative, even when missing, so a moved
    /// directory is reported rather than silently selecting another account.
    public static func resolve(saved: String?, bundled: String?, managed: URL, home: URL,
                               isPrepared: (URL) -> Bool = isPrepared) -> URL {
        if let saved, !saved.isEmpty { return URL(fileURLWithPath: saved, isDirectory: true) }
        if let bundled, !bundled.isEmpty { return URL(fileURLWithPath: bundled, isDirectory: true) }
        return isPrepared(managed) ? managed : home
    }

    public static func isPrepared(_ directory: URL) -> Bool {
        let receipt = directory.appendingPathComponent(".nsgs-runtime.json")
        guard let values = try? receipt.resourceValues(forKeys: [.isSymbolicLinkKey, .fileSizeKey]),
              values.isSymbolicLink != true, let size = values.fileSize, size <= 16384,
              let data = try? Data(contentsOf: receipt),
              let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              object["schema"] as? Int == 1, object["status"] as? String == "complete" else { return false }
        // Discovery only. The service still validates configuration, ownership,
        // architecture and engine hashes before any game can be started.
        return true
    }
}
