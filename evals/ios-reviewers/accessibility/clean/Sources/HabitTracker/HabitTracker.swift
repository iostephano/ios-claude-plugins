import Observation
import SwiftUI

// MARK: - Model

public struct Habit: Identifiable, Hashable {
    public let id: UUID
    public var name: String
    public var weeklyGoal: Int
    public var streakDays: Int
    public var isOnTrack: Bool
    public var isDoneToday: Bool
    public var remindersOn: Bool

    public init(
        id: UUID = UUID(),
        name: String,
        weeklyGoal: Int,
        streakDays: Int = 0,
        isOnTrack: Bool = true,
        isDoneToday: Bool = false,
        remindersOn: Bool = false
    ) {
        self.id = id
        self.name = name
        self.weeklyGoal = weeklyGoal
        self.streakDays = streakDays
        self.isOnTrack = isOnTrack
        self.isDoneToday = isDoneToday
        self.remindersOn = remindersOn
    }
}

// MARK: - Store

@MainActor
@Observable
public final class HabitStore {
    public var habits: [Habit]

    public init(habits: [Habit] = []) {
        self.habits = habits
    }

    public var doneTodayCount: Int {
        habits.filter(\.isDoneToday).count
    }

    public func add(name: String, weeklyGoal: Int) {
        habits.append(Habit(name: name, weeklyGoal: weeklyGoal))
    }

    public func toggleDone(_ habit: Habit) {
        guard let index = habits.firstIndex(where: { $0.id == habit.id }) else { return }
        habits[index].isDoneToday.toggle()
        habits[index].streakDays += habits[index].isDoneToday ? 1 : -1
    }

    public func toggleReminders(_ habit: Habit) {
        guard let index = habits.firstIndex(where: { $0.id == habit.id }) else { return }
        habits[index].remindersOn.toggle()
    }

    public func delete(at offsets: IndexSet) {
        habits.remove(atOffsets: offsets)
    }
}

// MARK: - List

public struct HabitListView: View {
    @State private var store: HabitStore
    @State private var isAddingHabit = false

    public init(store: HabitStore) {
        _store = State(initialValue: store)
    }

    public var body: some View {
        NavigationStack {
            List {
                Section("Today") {
                    ProgressView(
                        "\(store.doneTodayCount) of \(store.habits.count) done",
                        value: Double(store.doneTodayCount),
                        total: Double(max(store.habits.count, 1))
                    )
                }
                Section("Habits") {
                    ForEach(store.habits) { habit in
                        HabitCard(
                            habit: habit,
                            onToggleDone: { store.toggleDone(habit) },
                            onToggleReminders: { store.toggleReminders(habit) }
                        )
                    }
                    .onDelete { store.delete(at: $0) }
                }
            }
            .navigationTitle("Habits")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button {
                        isAddingHabit = true
                    } label: {
                        Label("Add Habit", systemImage: "plus")
                    }
                }
            }
            .sheet(isPresented: $isAddingHabit) {
                AddHabitView { name, goal in
                    store.add(name: name, weeklyGoal: goal)
                }
            }
        }
    }
}

// MARK: - Card

struct HabitCard: View {
    let habit: Habit
    let onToggleDone: () -> Void
    let onToggleReminders: () -> Void

    var body: some View {
        HStack(spacing: 12) {
            Button(action: onToggleDone) {
                HStack {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(habit.name)
                            .font(.body)
                        Text(habit.isDoneToday ? "Done today" : "Not done yet")
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                        HStack(spacing: 6) {
                            Image(systemName: habit.isOnTrack ? "checkmark.circle.fill" : "exclamationmark.circle.fill")
                                .foregroundStyle(habit.isOnTrack ? Color.green : Color.red)
                                .accessibilityHidden(true)
                            Text("\(habit.streakDays)-day streak, \(habit.isOnTrack ? "on track" : "off track")")
                                .font(.footnote)
                                .foregroundStyle(.secondary)
                        }
                    }
                    Spacer()
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint(habit.isDoneToday ? "Marks the habit as not done today" : "Marks the habit as done today")
            Button(action: onToggleReminders) {
                Label(
                    habit.remindersOn ? "Turn off reminders" : "Turn on reminders",
                    systemImage: habit.remindersOn ? "bell.fill" : "bell.slash"
                )
                .labelStyle(.iconOnly)
            }
            .buttonStyle(.borderless)
            .frame(minWidth: 44, minHeight: 44)
            .contentShape(Rectangle())
        }
        .padding(.vertical, 6)
    }
}

// MARK: - Add habit

struct AddHabitView: View {
    let onSave: (String, Int) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    @State private var weeklyGoal = 5

    var body: some View {
        NavigationStack {
            Form {
                TextField("Name", text: $name)
                Stepper("Goal: \(weeklyGoal) days a week", value: $weeklyGoal, in: 1...7)
            }
            .navigationTitle("New Habit")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        onSave(name, weeklyGoal)
                        dismiss()
                    }
                    .disabled(name.trimmingCharacters(in: .whitespaces).isEmpty)
                }
            }
        }
    }
}
