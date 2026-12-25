I've collected all three reviewer reports, so I'm merging them into the final report now.

iOS review of main (merge-base 98298d4) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no keychain, networking, storage, logging, plist or entitlement changes; the file only reads local image files
Removed files: none

Findings:
[blocker] Sources/RecipeBook/RecipeBook.swift:146-149 - `RecipeRow.photo` calls `Data(contentsOf:)` and `UIImage(data:)` synchronously, and `body` reads it on every render of every row - disk I/O and full-resolution decoding run on the main thread, repeat on every invalidation and are never cached, so scrolling hitches or freezes and memory climbs - load the image in `.task(id: imageURL)` into `@State`, do the read and decode off the main actor, downsample to about 56pt (`CGImageSourceCreateThumbnailAtIndex`), and cache the result in an `NSCache` (swift-concurrency-reviewer, swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:8 - `Ingredient.id` is a computed `UUID()`, so it returns a new value on every read - ingredient row identity changes on every render, which breaks diffing, loses state and can reset VoiceOver focus - make `id` a stored `let` set once in an init, or use a stable key (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:107-115 - `ScrollView` wraps a non-lazy `VStack` over `store.feed`, which holds several hundred recipes - every row is built eagerly, so opening Discover decodes hundreds of images on the main thread - use `LazyVStack` (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:129-131 - `ForEach(store.favorites.indices, id: \.self)` gives rows index-based identity on an array that supports move and delete - rows keep the wrong state after a move or delete, and reading `store.favorites[index]` can go out of range - use `ForEach(store.favorites) { recipe in ... }` (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:152-154 - A `DateFormatter` is created inside `RecipeRow.body` on every render - it is expensive and runs once per visible row on each render - use a shared `static let` formatter or `recipe.createdAt.formatted(date: .abbreviated, time: .omitted)` (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:157-166 - The decorative 56x56 thumbnail is not hidden from accessibility - VoiceOver can stop on an unlabeled image in every row, adding a swipe per row for no information - add `.accessibilityHidden(true)` to the photo `Group` (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:167-174 - `RecipeRow` does not group its title and its "N min - date" text, and Favorites rows have no `NavigationLink` or `Button` to combine them - the two texts may read as separate fragments and "min" is read abbreviated - add `.accessibilityElement(children: .combine)` to the row or text `VStack`, and consider a spoken label that says "minutes" (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it found no Swift 6 isolation errors in the changed lines. It could not check how large the image files are, so the length of the main-thread freeze is unknown.
- swiftui-performance-reviewer: it did not profile anything, and it did not check how the app uses `RecipeStore`.
- accessibility-reviewer: it judged from the code only, so it could not confirm whether the Favorites rows merge into one VoiceOver element on device.
