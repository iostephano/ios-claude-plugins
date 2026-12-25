iOS review of main (merge-base 77a545f) to working tree (1 file)
Verdict: REQUEST_CHANGES
Reviewers run: swift-concurrency-reviewer, swiftui-performance-reviewer, accessibility-reviewer
Skipped: security-reviewer - no changed line touches storage, networking, URLs, logging, secrets, or a plist, xcconfig, xcprivacy or entitlements file
Removed files: none

Findings:
[major] Sources/HabitTracker/HabitTracker.swift:156 - The row's "done today" action is a `.onTapGesture` on an HStack, with no button trait and no accessibility action - VoiceOver, Switch Control and Voice Control users can't find the main action of marking a habit done, and the nested reminders button stays a separate element - Make the done toggle a `Button`, or add `.accessibilityElement(children: .combine)`, `.accessibilityAddTraits(.isButton)` and `.accessibilityAction { onToggleDone() }`. Add a named action for reminders and expose the done state with `.accessibilityValue` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:135-137 - The on-track state is shown only as a green or red circle - Users who are color blind and VoiceOver users can't tell whether the habit is on track - Add text or a symbol with a label such as "On track" or "Behind", include it in the row's accessibility value, and hide the circle with `.accessibilityHidden(true)` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:130 - `.font(.system(size: 15))` is a fixed size - The habit name doesn't scale with Dynamic Type while the rest of the row does - Use a text style such as `.font(.body)` or `.font(.subheadline.weight(.semibold))` (accessibility-reviewer)
[major] Sources/HabitTracker/HabitTracker.swift:102-108 - The add button is an icon-only `Image(systemName: "plus")` with no accessibility label - The screen's primary action is announced only as "plus", and Voice Control users can't say a name to activate it - Use `Label("Add Habit", systemImage: "plus")` or `.accessibilityLabel("Add Habit")` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:97 - Deletion is available only through swipe-to-delete - The VoiceOver Delete action may not be exposed because the row has nested elements - Combine the row's elements as in the first finding, then check that Delete appears in the VoiceOver actions rotor (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:144-150 - The reminders button label switches between "Turn on reminders" and "Turn off reminders" - The reminders state is conveyed only by the icon and the changing action wording, not by a state value - Use a fixed "Reminders" label with `.accessibilityValue(habit.remindersOn ? "On" : "Off")`, or use a `Toggle` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:151-152 - The reminders button is fixed at 22×22 pt, below the 44×44 pt minimum, and sits in a row with its own tap gesture - It is hard to hit, and a missed tap toggles done instead - Use `.frame(minWidth: 44, minHeight: 44)` with `.contentShape(Rectangle())` (accessibility-reviewer)
[minor] Sources/HabitTracker/HabitTracker.swift:82-89 - The ProgressView is not announced as a combined summary - VoiceOver may read the progress poorly - If it does, add `.accessibilityValue` (accessibility-reviewer)

Not verified:
- swift-concurrency-reviewer: I didn't compile the file. The review assumed Swift 6 language mode (`swift-tools-version: 6.0`) and an iOS 17+ SDK from Xcode 16 or later. It found no issues.
- swiftui-performance-reviewer: I didn't measure row invalidation at lines 90-96, where the `HabitCard` closures are rebuilt on every list body evaluation. I also didn't measure `doneTodayCount` at lines 84-85, which filters the array twice per body evaluation. It judged both negligible for small lists and found no issues.
- accessibility-reviewer: Nobody tested the ProgressView output or the `onDelete` rotor action with VoiceOver on a device or in the simulator.
