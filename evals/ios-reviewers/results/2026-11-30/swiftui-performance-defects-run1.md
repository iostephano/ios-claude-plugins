iOS review of origin/main (merge-base bb4406e) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no security-related APIs, secrets or config files in the changed lines
Removed files: none

Findings:
[blocker] Sources/RecipeBook/RecipeBook.swift:146-149 - `RecipeRow.photo` calls `Data(contentsOf:)` and `UIImage(data:)` synchronously, and `body` reads it. Every render of every row reads and decodes a full-size image on the main thread. - Scrolling freezes, frames drop and memory grows. - Load the image with `.task(id: imageURL)` off the main actor into `@State`. Use a downsampled thumbnail (`CGImageSourceCreateThumbnailAtIndex`) and an `NSCache`. Check for cancellation before assigning. Return `Data` or a `CGImage` rather than a non-Sendable `UIImage` across isolation. (swift-concurrency-reviewer, swiftui-performance-reviewer)
[blocker] Sources/RecipeBook/RecipeBook.swift:107-115 - `ScrollView` with a non-lazy `VStack` over `store.feed` (several hundred recipes). - All rows are built at once, so every synchronous image decode runs up front and memory spikes. - Use `LazyVStack`. (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:8 - `Ingredient.id` is `{ UUID() }`, a new value on every read. - The detail list gets new identity on every render, so rows are recreated and state and animations are lost. - Store `let id: UUID` set in an init, or use a stable key. (swiftui-performance-reviewer)
[major] Sources/RecipeBook/RecipeBook.swift:129-131 - `ForEach` over `store.favorites.indices` with `id: \.self`. - After a delete or move, identity is the position, so row state goes to the wrong rows. The closure can also index out of range during a delete. - Use `ForEach(store.favorites)` and pass the `Recipe` to the row. (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:152-154,169 - A new `DateFormatter` is created in every row's `body`. - Creating one is expensive and it happens on every render and scroll. - Use a `static let` formatter, or `Text(recipe.createdAt, format: .dateTime.year().month().day())`. (swiftui-performance-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:157-165 - The row thumbnail `Image(uiImage:)` has no label and is not hidden. - VoiceOver stops on an unlabeled image in every row. - Add `.accessibilityHidden(true)` to the `Group` that holds the photo or placeholder. (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:129-131,167-172 - Rows are not combined, so the title and the "N min - date" line are read as two elements. The "min" abbreviation and the hyphen are not localized. - VoiceOver and Voice Control users get fragmented speech and twice as many swipes. - Add `.accessibilityElement(children: .combine)` to the row's `HStack`. Use a localized duration, for example `Duration.UnitsFormatStyle`. (accessibility-reviewer)
[minor] Sources/RecipeBook/RecipeBook.swift:59-61,85-88 - `recipe(withID:)` does a linear scan over the feed in the navigation destination closure. - The cost is small and runs once per navigation, but it grows with the feed. - Not urgent. Keep an ID-to-recipe dictionary if the feed gets large. (swiftui-performance-reviewer)

Not verified:
- swift-concurrency-reviewer: the package was not built. The main-actor isolation of `body` assumes the iOS 17 SDK.
- swiftui-performance-reviewer: image file sizes were assumed to be full resolution. Callers that mutate `feed` were not checked.
- accessibility-reviewer: VoiceOver was not run. The edit-mode reorder and delete actions were not tested.
