// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "NSGS",
    platforms: [.macOS(.v15)],
    products: [
        .library(name: "NSGSCore", targets: ["NSGSCore"]),
        .executable(name: "NSGS", targets: ["NSGS"])
    ],
    targets: [
        .target(name: "NSGSCore"),
        .executableTarget(name: "NSGS", dependencies: ["NSGSCore"]),
        .testTarget(name: "NSGSCoreTests", dependencies: ["NSGSCore"])
    ]
)
