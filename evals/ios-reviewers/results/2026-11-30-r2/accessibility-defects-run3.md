iOS review of main (merge-base 8e97dd8) to working tree (1 file)
Verdict: REQUEST_CHANGES
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no security-related APIs, identifiers or config files in the changed lines
Removed files: none

Findings:
[major] Sources/HabitTracker/HabitTracker.swift:103-107 - The toolbar add button is an icon-only `Image(systemName: "plus")` with no accessibility label - VoiceOver and Voice Control users get no reliable name for the control that adds habits - Use `Label("Add habit", systemImage: "plus").labelStyle(.iconOnly)` or add `.accessibilityLabel("Add habit")` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:130 - `.font(.system(size: 15))` on the habit name is a fixed size - The most important text in the row ignores Dynamic Type while the rest of the row scales - Use a text style such as `.font(.body)`, or `@ScaledMetric` if a custom size is needed (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:135-137 - On-track status is shown only by a green or red circle, and the circle is not hidden from accessibility - Color-blind and VoiceOver users cannot tell whether a habit is on track - Add text or a differently shaped icon ("On track" / "Behind"), mark the circle `.accessibilityHidden(true)`, and include the status in the row's combined label (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:156 - The mark-done action is an `onTapGesture` on the whole row, with no button trait or accessibility action. The row also holds a nested reminders Button, and its children are not combined - VoiceOver reads separate fragments and does not announce the main action as actionable. Switch Control and Voice Control have no reliable way to run it - Add `.accessibilityElement(children: .combine)`, `.accessibilityAddTraits(.isButton)`, named `.accessibilityAction`s for toggle-done and reminders, and `.accessibilityValue(habit.isDoneToday ? "Done" : "Not done")`. Alternatively make the done toggle a real `Button` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:152 - The reminders button is forced to 22x22 pt - This is below the 44x44 pt minimum touch target and does not scale with text size - Use `.frame(minWidth: 44, minHeight: 44)` with `.contentShape(Rectangle())` (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not compile the package. It found no Swift 6 isolation problems by reading. It assumed callers construct `HabitListView` and `HabitStore` on the main actor.
- swiftui-performance-reviewer: it did not measure invalidation scope. `HabitListView.body` re-runs the whole list on any toggle, and `HabitCard` gets fresh closures each pass. It judged this negligible at realistic habit counts, so it reported no finding.
- accessibility-reviewer: it did not confirm that `Label` with `.iconOnly` (line 145) exposes the bell button's label. Reduce Motion was not applicable because there are no custom animations.
