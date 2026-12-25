iOS review of main (merge-base 05c92e0) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no security-related APIs, identifiers or config files in the changed lines
Removed files: none

Findings:
[blocker] Sources/RecipeBook/RecipeBook.swift:146-149 - `RecipeRow.photo` calls `Data(contentsOf:)` and `UIImage(data:)` synchronously, and `body` reads it on the main thread for every row on every render, with no caching - disk I/O and full-size decoding freeze scrolling and navigation, and the feed holds hundreds of recipes - load the image off the main actor with `.task(id: imageURL)` into `@State var photo: UIImage?`, downsample to about 56pt (`CGImageSourceCreateThumbnailAtIndex`), cache it in an `NSCache`, and check cancellation after the load (swift-concurrency-reviewer, swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:8 - `Ingredient.id` is the computed property `{ UUID() }`, so it returns a new value on every read - `ForEach` at lines 187-189 treats every row as new on each render, which causes row churn, lost state and broken diffing - store a stable `let id: UUID` set in an init, or use a stable key (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:107-115 - A `ScrollView` with a non-lazy `VStack` wraps a `ForEach` over `store.feed`, which holds several hundred recipes - every row is built eagerly, so there are hundreds of synchronous image loads on first appearance and memory use is high - use `LazyVStack` (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:129-131 - `ForEach(store.favorites.indices, id: \.self)` runs over a collection that can be moved and deleted - row identity follows position, so state attaches to the wrong recipe after a move or delete, and `store.favorites[index]` can go out of range during a delete update - use `ForEach(store.favorites)`, since `Recipe` is `Identifiable` (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:152-154,169 - A new `DateFormatter` is created in `body` for every row on every render - formatter creation is expensive and repeats for each visible row while scrolling - use `Text(recipe.createdAt, format: .dateTime.day().month().year())` or a shared static formatter (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:85-89 - `store.recipe(withID:)` does a linear scan of `feed` and then `favorites` each time the navigation destination is built - this is O(n) per navigation and has low impact at a few hundred items - consider a dictionary index if the catalog grows (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:159-165 - The photo is not hidden from accessibility and the placeholder color has no label - VoiceOver may stop on an unlabeled "image" element in every row before it reaches the title - add `.accessibilityHidden(true)` to the photo `Group`, or label the image with the recipe title (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:156-176 - The title and the "minutes - date" line are separate VoiceOver elements - in the Favorites `List` the row is not tappable, so VoiceOver reads fragments - add `.accessibilityElement(children: .combine)` to the row's `HStack` (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:164 - The thumbnail is a fixed 56x56 frame that does not scale with Dynamic Type - at accessibility text sizes the image stays small next to large text, which is cosmetic - optionally use `@ScaledMetric` for the size (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not build the package, so compile status under Swift 6 is unconfirmed. It did not check how callers construct or share `RecipeStore`.
- swiftui-performance-reviewer: it did not run or profile the code. It could not check how large `favorites` gets or how large the image files are.
- accessibility-reviewer: it did not check localization of "Discover" and "Favorites" (there is no String Catalog in the change) or rendered contrast.
