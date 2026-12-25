// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "RecipeBook",
    platforms: [.iOS(.v17)],
    products: [
        .library(name: "RecipeBook", targets: ["RecipeBook"])
    ],
    targets: [
        .target(name: "RecipeBook")
    ]
)
