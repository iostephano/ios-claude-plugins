iOS review of main (merge-base 7388fdc) to working tree (1 file)
Verdict: REQUEST_CHANGES
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no changed lines use Keychain, networking, storage, logging, URL handling or other security-related APIs, and no plist, xcconfig, xcprivacy or entitlements files changed.
Removed files: none

Findings:
[major] Sources/HabitTracker/HabitTracker.swift:156 - Marking a habit done, the row's main action, is only an `onTapGesture` on an HStack - VoiceOver, Switch Control and Voice Control don't see a control to activate - use a `Button`, or add `.accessibilityAddTraits(.isButton)` and `.accessibilityAction { onToggleDone() }`, and expose the done state as the accessibility value (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:103-107 - The toolbar add button holds only `Image(systemName: "plus")` with no label - VoiceOver may read it as "plus", and Voice Control has no name to match - use `Label("Add habit", systemImage: "plus")` or `.accessibilityLabel("Add habit")` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:130 - `.font(.system(size: 15))` on the habit name is a fixed size - the row's primary text ignores Dynamic Type - use a text style such as `.font(.body)` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:134-141 - On-track state is shown only by a green or red circle that isn't hidden from accessibility - color-blind and VoiceOver users get no on-track information - add text or an icon such as "On track" or "Behind", or fold it into the row's accessibility value, and mark the circle `.accessibilityHidden(true)` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:83-97 - The list body evaluates `doneTodayCount` (a filter) twice, and each `HabitCard` gets new closures, so every row re-renders on each toggle - cost grows linearly with habit count - compute the count once, and give `HabitCard` comparable inputs (the habit plus the store, or an id-based action) (swiftui-performance-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:144-152 - The reminders button is forced to 22x22 pt, below the 44x44 pt minimum, and sits next to a row-wide tap gesture - hard to hit, and the icon can clip at large text sizes - use `.frame(minWidth: 44, minHeight: 44)` with `.contentShape(Rectangle())` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:126-142 - Name, status and streak are separate VoiceOver elements, and the reminders button is another stop, so the row is read in fragments - group the text with `.accessibilityElement(children: .combine)` and keep reminders reachable as `.accessibilityAction(named:)` (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: the package wasn't compiled. The reviewer assumed an SDK (Xcode 16 or later, iOS 17 or later) where `View` is `@MainActor`. It found no concurrency issues.
- swiftui-performance-reviewer: nothing was profiled. The reviewer assumed a small habit list.
- accessibility-reviewer: nothing was run with VoiceOver. The spoken output for the toolbar "plus" image and for `ProgressView` is unconfirmed. The section-header trait inside `List` was not flagged (probably fine).
