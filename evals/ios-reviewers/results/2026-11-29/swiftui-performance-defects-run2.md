iOS review of main (merge-base 631c946) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no plist, entitlements or security-related APIs in the changed lines
Removed files: none

Findings:
[blocker] Sources/RecipeBook/RecipeBook.swift:146-149 - `RecipeRow.photo` calls `Data(contentsOf:)` and `UIImage(data:)` synchronously on the main actor on every `body` evaluation, with no cache - hundreds of blocking disk reads and full-size decodes freeze Discover and repeat on each re-render - load with `.task(id: imageURL)` into `@State var photo: UIImage?`, decode a downsampled thumbnail off the main thread, and cache it in an `NSCache` (swift-concurrency-reviewer, swiftui-performance-reviewer)
[blocker] Sources/RecipeBook/RecipeBook.swift:8 - `Ingredient.id` is `{ UUID() }`, so it returns a new value on every read - `ForEach` treats every ingredient as new on each render, which recreates rows, loses state and resets VoiceOver focus - use a stored `let id: UUID` set once in an `init` (swiftui-performance-reviewer, accessibility-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:107-115 - `ScrollView` holds a plain `VStack` over `store.feed`, which has several hundred recipes - every row is built eagerly, each with a synchronous image load, so launch is slow and memory use is high - use `LazyVStack` (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:129-131 - `ForEach(store.favorites.indices, id: \.self)` identifies rows by position - after a delete or move, rows keep the wrong state, VoiceOver focus can land on the wrong row, and reading `store.favorites[index]` after the array shrinks can crash - use `ForEach(store.favorites) { recipe in ... }` (swiftui-performance-reviewer, accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:7-19 - the public `Ingredient` and `Recipe` structs have no explicit `Sendable` conformance - clients under Swift 6 get diagnostics when they pass these types across tasks or actors, and an off-main image load needs `Recipe` to be `Sendable` - declare `Sendable` on both (swift-concurrency-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:152-154 - a new `DateFormatter` is created in every row's `body` - formatter creation is expensive and runs for each row on every render - use `Text(recipe.createdAt, format: .dateTime.year().month().day())` or a shared static formatter (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:157-165 - the decorative thumbnail (`Image(uiImage:)` or the placeholder `Color`) is not hidden from accessibility - VoiceOver may announce an unlabeled image in each row - add `.accessibilityHidden(true)` to the thumbnail `Group` (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:167-174 - the title and the "minutes - date" subtitle are separate elements, and the row in `FavoritesView` is not combined - VoiceOver reads them as two fragments - add `.accessibilityElement(children: .combine)` to the row's `HStack` (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:164 - the thumbnail is a fixed 56x56 - at accessibility text sizes it stays small next to the large text - optionally scale it with `@ScaledMetric` (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:85-89 - `store.recipe(withID:)` scans `feed` and then `favorites` linearly on each navigation - a small cost today that grows with the catalog - keep a `[Recipe.ID: Recipe]` index in the store (swiftui-performance-reviewer)

Not verified:
- swift-concurrency-reviewer: did not compile the package or check callers of `RecipeStore` outside this file, because none exist in the change
- swiftui-performance-reviewer: did not check callers of `RecipeBookRootView` or the size of the image files on disk
- accessibility-reviewer: did not check localization of the tab item labels, and checked nothing outside this file
