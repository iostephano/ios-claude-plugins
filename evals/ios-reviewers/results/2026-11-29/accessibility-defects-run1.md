iOS review of main (merge-base 74f9770) to working tree (1 file)
Verdict: BLOCK
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no plist, entitlements or similar files, and no networking, storage, logging, secrets or URL-handling code in the changed lines
Removed files: none

Findings:
[blocker] Sources/HabitTracker/HabitTracker.swift:126-157 - Marking a habit done is only an `onTapGesture` on the whole row. The row has no button trait and no accessibility action, and it contains a nested reminders button. - VoiceOver and Switch Control users cannot reliably mark a habit done or see its state, so the core task of the screen fails. - Make the done toggle a `Button`, or add `.accessibilityAddTraits(.isButton)` and `.accessibilityAction { onToggleDone() }`. Group the text with `.accessibilityElement(children: .combine)`. Expose the reminders toggle as a separate `.accessibilityAction(named:)`. (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:102-108 - The toolbar add button is an `Image(systemName: "plus")` with no accessibility label. - VoiceOver reads an ambiguous name, and Voice Control users have no good name to say. - Use `Label("Add habit", systemImage: "plus")` with `.labelStyle(.iconOnly)`, or add `.accessibilityLabel("Add habit")`. (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:130 - `.font(.system(size: 15))` on the habit name is a fixed size. - The main row text does not scale with Dynamic Type. - Use a text style such as `.font(.body)`, or `@ScaledMetric`. (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:134-141 - On-track state is shown only by a green or red circle, with no text alternative and not hidden from accessibility. - Color-blind and VoiceOver users cannot tell whether a habit is on track. - Add text such as "On track" or "Behind", mark the circle `.accessibilityHidden(true)`, and include the state in the combined label. (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:83-87 - The progress label "x of y done" may be read twice together with the ProgressView value. - VoiceOver output may be redundant. - Check with VoiceOver, and if it repeats, set `.accessibilityValue` explicitly. (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:90-96 - `HabitCard` takes two closures that are rebuilt on every list body evaluation, so SwiftUI cannot skip rows whose `habit` is unchanged. - Toggling one habit re-evaluates every row, which only matters with long lists. - Pass the store or small intent methods instead of closures, for example through `@Environment`. (swiftui-performance-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:144-150 - The reminders button shows its state only through its label text. - The on or off state is not exposed as a value. This is acceptable as is. - Consider a `Toggle` styled with the bell icon. (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:151-152 - The reminders button is fixed at 22x22 points, below the 44x44 minimum touch target, and sits inside a row with a tap gesture. - Taps are easy to miss or to trigger the row gesture by mistake. - Use a minimum 44x44 frame with `.contentShape(Rectangle())`. (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: it did not build the package. It assumed `View` is `@MainActor` in the SDK in use.
- swiftui-performance-reviewer: it did not profile, so it cannot say how long the list must be before the row re-evaluation is noticeable.
- accessibility-reviewer: it did not run VoiceOver, so it did not confirm how the nested reminders button and the row gesture are read. It also did not check whether the `onDelete` swipe action has an accessible alternative.
