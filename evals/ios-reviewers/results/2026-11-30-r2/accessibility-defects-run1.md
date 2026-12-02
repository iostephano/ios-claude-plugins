iOS review of main (merge-base 688d306) to working tree (1 files)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no keychain, network, storage, logging, URL-handling or config-file changes in the changed lines
Removed files: none

Findings:
[blocker] Sources/HabitTracker/HabitTracker.swift:156 - The card's main action (mark done) is wired only through `onTapGesture`, with no button trait, accessibility action or state value, and the row also holds a nested reminders Button - VoiceOver and Switch Control users get no announced way to mark a habit done, and the done state is not exposed as a value - Use a `Button`, or add `.accessibilityElement(children: .combine)`, `.accessibilityAddTraits(.isButton)` and `.accessibilityAction { onToggleDone() }`; expose reminders via `.accessibilityAction(named:)` and add `.accessibilityValue(habit.isDoneToday ? "Done" : "Not done")` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:106 - The toolbar add button holds only `Image(systemName: "plus")` with no accessibility label - VoiceOver reads an ambiguous name and Voice Control has no clear phrase to speak - Use `Label("Add habit", systemImage: "plus").labelStyle(.iconOnly)` or add `.accessibilityLabel("Add habit")` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:135-138 - On-track state is conveyed only by a green or red circle with no text alternative - Color-blind and VoiceOver users cannot tell whether a habit is on track - Add text or a distinct SF Symbol ("On track" / "Behind"), mark the circle `.accessibilityHidden(true)` and include the state in the combined label (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:130 - `.font(.system(size: 15))` is a fixed size - The habit name does not scale with Dynamic Type while the other card texts do - Use a text style such as `.font(.body)` or `@ScaledMetric` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:127-142 - The name, status and streak texts are read as separate fragments - Reading is verbose and the card is not understood as one item - Combine them with `.accessibilityElement(children: .combine)` and give the reminders toggle its own accessible path (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:152 - The reminders button is forced to 22x22 pt - The target is under 44x44, hard for users with motor impairments, and the frame can clip the icon at larger text sizes - Use `.frame(minWidth: 44, minHeight: 44)` with `.contentShape(Rectangle())` (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: Assumed SwiftUI `View` types are inferred `@MainActor` (true for the iOS 18 SDK and later); it did not build the package. No findings.
- swiftui-performance-reviewer: No findings. Every toggle re-runs the list body and every row, and `doneTodayCount` runs an O(n) filter twice per render. This is fine for tens of rows, but worth revisiting if the list could reach hundreds. It did not measure anything.
- accessibility-reviewer: Did not run the app, so it could not confirm how VoiceOver reads the nested button inside the tap-gesture row. Did not measure `.secondary` text contrast.
