Merging the three reviewer reports now. The review itself is finished.

iOS review of main (merge-base 6fca41d) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no keychain, network, storage, URL-handling, logging or secret-related code, and no plist/xcconfig/entitlements files changed
Removed files: none

Findings:
[blocker] Sources/RecipeBook/RecipeBook.swift:146-149 - `RecipeRow.photo` calls `Data(contentsOf:)` and `UIImage(data:)` synchronously, and `body` reads it. Every row reads and decodes the full-size image on the main thread on each render, and the image is shown at 56x56 - This freezes scrolling and tab switches, and it is worst in `FeedView` with hundreds of rows - Load images with `.task(id: imageURL)` off the main actor. Downsample with `CGImageSourceCreateThumbnailAtIndex` or `byPreparingThumbnail(ofSize:)`. Keep the result in `@State` or an `NSCache`, and check cancellation before assigning (swiftui-performance-reviewer, swift-concurrency-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:8 - `Ingredient.id` is a computed `UUID()`, so it returns a new value on every read - Every render gives each ingredient a new identity, so `ForEach` (lines 187-189) recreates all rows and loses their state - Make `id` a stored `let` assigned in an `init`, or use a stable key such as `name` (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:107-115 - `ForEach` over several hundred feed recipes sits inside an eager `VStack` in a `ScrollView` - Every row is built up front, and each one runs the image load above - Use `LazyVStack` or `List` (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:129-131 - `ForEach(store.favorites.indices, id: \.self)` identifies rows by position in an array that can be moved or deleted - Row state and images get mismatched after a move or delete, and `store.favorites[index]` can go out of range during the delete update - Use `ForEach(store.favorites) { recipe in ... }` and read `recipe` directly (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:85-89 - The `navigationDestination` closure calls `store.recipe(withID:)`, a linear scan of `feed` and then `favorites` - This is a small cost on every push and re-evaluation, and it grows with the catalog size - Pass the `Recipe` through the link, or look it up in a dictionary keyed by id (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:130,167-175 - Favorites rows are not `NavigationLink`s, so the title and the "minutes - date" line are read as two separate elements - VoiceOver users must swipe twice per row, and Voice Control and Switch Control get extra stops - Add `.accessibilityElement(children: .combine)` to the `HStack` in `RecipeRow` (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:152-154 - A `DateFormatter` is created in `body` for every row on every render - Creating a formatter is expensive in a scrolling list - Use a `static let` formatter, or `Text(recipe.createdAt, format: .dateTime.day().month().year())` (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:156-165 - The 56x56 thumbnail (the image or the `Color` placeholder) is not hidden from accessibility and has no label - VoiceOver users get an extra unlabeled stop, and the title already names the recipe - Add `.accessibilityHidden(true)` to the `Group` that holds the thumbnail (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:164 - The thumbnail frame is a fixed 56x56 - At accessibility text sizes the text grows and the image stays small, and the row has no layout fallback - Use `@ScaledMetric` for the size, and optionally switch to a vertical layout at accessibility sizes (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not know the image file sizes, so it could not measure the actual freeze. It noted that the public `Recipe` and `Ingredient` structs are not implicitly `Sendable`. This only matters if they later cross isolation domains. The package uses swift-tools-version 6.0, so Swift 6 language mode applies.
- swiftui-performance-reviewer: it did not check how the store gets its data or the real image sizes.
- accessibility-reviewer: it did not check whether "min" (line 169) is localized, because no `.xcstrings` file was in the change. It did not check `.secondary` text contrast.
