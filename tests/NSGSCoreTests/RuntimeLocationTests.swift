import XCTest
@testable import NSGSCore

final class RuntimeLocationTests: XCTestCase {
    let home = URL(fileURLWithPath: "/tmp/user")
    let managed = URL(fileURLWithPath: "/tmp/user/Library/Application Support/NSGS")

    func testSavedChoiceIsNotSilentlyReplacedWhenItIsMissing() {
        let chosen = RuntimeLocation.resolve(saved: "/missing previous runtime", bundled: "/development",
                                             managed: managed, home: home, isPrepared: { _ in true })
        XCTAssertEqual(chosen.path, "/missing previous runtime")
    }

    func testDevelopmentRootPrecedesManagedAndPortableUsesPreparedManagedRoot() {
        XCTAssertEqual(RuntimeLocation.resolve(saved: nil, bundled: "/development", managed: managed,
                                               home: home, isPrepared: { _ in true }).path, "/development")
        XCTAssertEqual(RuntimeLocation.resolve(saved: nil, bundled: nil, managed: managed,
                                               home: home, isPrepared: { _ in true }), managed)
        XCTAssertEqual(RuntimeLocation.resolve(saved: nil, bundled: nil, managed: managed,
                                               home: home, isPrepared: { _ in false }), home)
    }

    func testIncompleteInvalidAndSymlinkedReceiptsAreNotDiscovered() throws {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: folder) }
        let file = folder.appendingPathComponent(".nsgs-runtime.json")
        for text in ["{}", "[]", "invalid", "{\"schema\":1,\"status\":\"copying\"}", String(repeating: "x", count: 16385)] {
            try Data(text.utf8).write(to: file)
            XCTAssertFalse(RuntimeLocation.isPrepared(folder))
        }
        try Data("{\"schema\":1,\"status\":\"complete\"}".utf8).write(to: file)
        XCTAssertTrue(RuntimeLocation.isPrepared(folder))
        let actual = folder.appendingPathComponent("other.json")
        try FileManager.default.moveItem(at: file, to: actual)
        try FileManager.default.createSymbolicLink(at: file, withDestinationURL: actual)
        XCTAssertFalse(RuntimeLocation.isPrepared(folder))
    }
}
