// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "FlowsightShell",
    platforms: [
        .macOS(.v14)
    ],
    products: [
        .library(name: "FlowsightCore", targets: ["FlowsightCore"]),
        .executable(name: "FlowsightShell", targets: ["FlowsightShell"]),
        .executable(name: "FlowsightCoreCheck", targets: ["FlowsightCoreCheck"]),
    ],
    targets: [
        .target(
            name: "FlowsightCore",
            path: "Sources/FlowsightCore"
        ),
        .executableTarget(
            name: "FlowsightShell",
            dependencies: ["FlowsightCore"],
            path: "Sources/FlowsightShell"
        ),
        .executableTarget(
            name: "FlowsightCoreCheck",
            dependencies: ["FlowsightCore"],
            path: "Tests/FlowsightCoreCheck"
        ),
    ]
)
