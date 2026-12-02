iOS review of main (merge-base 5f1b0df) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no changed line touches storage, networking, URL handling, logging, crypto or secrets, and no plist, xcconfig, xcprivacy or entitlements file changed
Removed files: none

Findings:
[blocker] Sources/HabitTracker/HabitTracker.swift:102-108 - The toolbar add button is a bare `Image(systemName: "plus")` with no accessibility label - VoiceOver and Voice Control users have no usable name for it, and it is the only way to add a habit - use `Label("Add Habit", systemImage: "plus")` or add `.accessibilityLabel("Add habit")` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:155-156 - The row's main action (mark done or undone) is an `onTapGesture` on an HStack with no button trait or accessibility action, and the done state is not exposed - VoiceOver and Switch Control users can't tell the row is actionable, and the nested reminders button splits the row's elements - use a plain-style `Button`, or combine the children, add `.isButton`, add `.accessibilityAction { onToggleDone() }`, expose `.accessibilityValue`, and offer the reminders toggle via `.accessibilityAction(named:)` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:134-141 - The on-track state is conveyed only by a green or red circle that is not hidden from accessibility - users who can't see color, and VoiceOver users, never learn whether a habit is on track - add text or an icon labelled "On track" or "Behind", and apply `.accessibilityHidden(true)` to the circle (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:130 - `.font(.system(size: 15))` on the habit name is a fixed size - the most important text in the row ignores Dynamic Type - use a text style such as `.body`, or `@ScaledMetric` if a custom size is needed (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:144-152 - The reminders button is forced to a 22x22 pt frame, under the 44x44 pt minimum - this makes mis-taps likely, especially next to the row's tap gesture - use `.frame(minWidth: 44, minHeight: 44)` with `.contentShape(Rectangle())` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:90-96 - `HabitCard` receives closures that are recreated on every parent `body` pass, so SwiftUI can't skip rows whose `Habit` is unchanged - toggling one habit re-evaluates every row - pass the store or an id-based action instead of closures (swiftui-performance-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:45-47, 84-86 - `doneTodayCount` builds a temporary array with `filter`, and `body` reads it twice - this is O(n) work twice per re-render - use `habits.count(where: \.isDoneToday)` and read it once into a local (swiftui-performance-reviewer)

Not verified:
- swift-concurrency-reviewer: no findings. It did not build the package. It assumed `HabitListView.init(store:)` is main-actor isolated, which holds with the Xcode 16 or later SDK.
- swiftui-performance-reviewer: it did not profile. It assumed the list holds tens of habits at most.
- accessibility-reviewer: it did not run VoiceOver. It inferred from SwiftUI defaults that Section titles are exposed as headers and that `onDelete` is announced as a Delete action. It did not check contrast of the `.secondary` text.
