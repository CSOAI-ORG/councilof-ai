// swift-tools-version: 6.2
import PackageDescription

let package = Package(
    name: "CouncilReader",
    platforms: [.macOS(.v15)],
    products: [
        .executable(name: "CouncilReader", targets: ["CouncilReader"]),
        .executable(name: "CouncilReaderCheck", targets: ["CouncilReaderCheck"])
    ],
    dependencies: [
        .package(url: "https://github.com/modelcontextprotocol/swift-sdk.git", exact: "1.0.0")
    ],
    targets: [
        .target(name: "CouncilReaderCore", dependencies: [.product(name: "MCP", package: "swift-sdk")]),
        .executableTarget(name: "CouncilReader", dependencies: ["CouncilReaderCore"]),
        .executableTarget(name: "CouncilReaderCheck", dependencies: ["CouncilReaderCore"]),
        .testTarget(name: "CouncilReaderCoreTests", dependencies: ["CouncilReaderCore"])
    ]
)
