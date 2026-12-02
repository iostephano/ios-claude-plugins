// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "PhotoSync",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "PhotoSync", targets: ["PhotoSync"])
    ],
    targets: [
        .target(name: "PhotoSync")
    ],
    swiftLanguageModes: [.v5]
)
