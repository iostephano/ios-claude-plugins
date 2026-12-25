iOS review of main (merge-base ae0bd28) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no plist, entitlements or security-related APIs in the changed lines (no networking, storage, logging or secrets)
Removed files: none

Findings:
[blocker] Sources/HabitTracker/HabitTracker.swift:156 - The main action, marking a habit done, is only an `onTapGesture` on the row, with no button trait, no accessibility action and no combined element, and the row also holds a nested button - VoiceOver and Switch Control users may not find or run the action, and the state is read as separate fragments - Use a `Button` with `.buttonStyle(.plain)`, or add `.accessibilityElement(children: .combine)`, `.accessibilityAddTraits(.isButton)` and `.accessibilityAction { onToggleDone() }`, and keep the reminders toggle reachable with `.accessibilityAction(named:)` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:106 - The toolbar add button is icon-only (`Image(systemName: "plus")`) with no accessibility label - VoiceOver reads the symbol name, which is not localized and does not describe the action - Use `Label("Add habit", systemImage: "plus")` or add `.accessibilityLabel("Add habit")` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:130 - The habit name uses a fixed size, `.font(.system(size: 15))` - It does not scale with Dynamic Type, and it is the primary text of the row - Use a text style such as `.font(.body)` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:135-140 - On-track status is shown only by a green or red circle that has no text and is not hidden from accessibility - The meaning is conveyed by color alone, so color-blind and VoiceOver users cannot get it - Add text or an icon such as "On track" or "Behind", expose it through `.accessibilityValue` on the combined row, and mark the circle `.accessibilityHidden(true)` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:152 - The reminders button is framed at 22x22 pt - The touch target is below the 44x44 pt minimum, which is hard for users with motor impairments - Use `.frame(minWidth: 44, minHeight: 44)` with `.contentShape(Rectangle())` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:147-149 - The reminders on/off state is shown only by the bell icon, and the label names the action but not the current state - VoiceOver users hear the action, not whether reminders are on - Use a `Toggle`, or add `.accessibilityValue` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:84-93 - `body` computes `doneTodayCount` (an O(n) filter) twice, and each `HabitCard` gets fresh closures that SwiftUI cannot compare - A toggle re-runs every visible card, and the cost grows with the number of habits - Compute `let done = store.doneTodayCount` once at the top of the body, and pass `(Habit.ID) -> Void` actions bound to store methods instead of per-row closures (swiftui-performance-reviewer)

Not verified:
- swift-concurrency-reviewer: It did not build the package. It assumed an iOS 18 or later SDK, where `View` is `@MainActor`. On an older SDK, `HabitListView.init` could be nonisolated, and `State(initialValue: store)` would then fail to compile in Swift 6 mode.
- swiftui-performance-reviewer: It did not profile anything. The row re-render cost is inferred from reading the code.
- accessibility-reviewer: It did not check how `ProgressView` exposes its label to VoiceOver. It did not check color contrast, because the code uses system colors.
