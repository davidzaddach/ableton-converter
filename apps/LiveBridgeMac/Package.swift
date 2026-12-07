// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "LiveBridgeMac",
    platforms: [.macOS(.v13)],
    targets: [
        .executableTarget(
            name: "LiveBridgeMac",
            path: "Sources/LiveBridgeMac"
        )
    ]
)
