// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "SplitPay",
    platforms: [.iOS(.v17)],
    products: [
        .library(name: "SplitPay", targets: ["SplitPay"])
    ],
    targets: [
        .target(name: "SplitPay")
    ]
)
