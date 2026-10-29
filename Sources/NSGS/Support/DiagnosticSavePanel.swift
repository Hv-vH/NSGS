import AppKit
import UniformTypeIdentifiers

/// Narrow AppKit boundary: only the standard local save panel and file write.
@MainActor
enum DiagnosticSavePanel {
    static func save(_ data: Data) async throws -> Bool {
        let panel = NSSavePanel()
        panel.title = "导出诊断摘要"
        panel.prompt = "导出"
        panel.allowedContentTypes = [.json]
        panel.canCreateDirectories = true
        panel.isExtensionHidden = false
        panel.nameFieldStringValue = "NSGS-诊断摘要.json"
        let response: NSApplication.ModalResponse = await withCheckedContinuation { continuation in
            panel.begin { result in continuation.resume(returning: result) }
        }
        guard response == .OK, let destination = panel.url else { return false }
        try data.write(to: destination, options: .atomic)
        try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: destination.path)
        return true
    }
}
