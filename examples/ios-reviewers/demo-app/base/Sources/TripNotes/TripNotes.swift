import SwiftUI

struct TripNote: Identifiable, Codable, Hashable, Sendable {
    var id = UUID()
    var place: String
    var text: String
    var date: Date
}

actor NoteFile {
    private let url: URL

    init(fileName: String = "notes.json") {
        let folder = URL.applicationSupportDirectory
        url = folder.appending(path: fileName)
    }

    func load() throws -> [TripNote] {
        guard FileManager.default.fileExists(atPath: url.path()) else { return [] }
        let data = try Data(contentsOf: url)
        return try JSONDecoder().decode([TripNote].self, from: data)
    }

    func save(_ notes: [TripNote]) throws {
        try FileManager.default.createDirectory(
            at: url.deletingLastPathComponent(),
            withIntermediateDirectories: true
        )
        let data = try JSONEncoder().encode(notes)
        try data.write(to: url, options: [.atomic, .completeFileProtection])
    }
}

@MainActor
@Observable
final class TripStore {
    private(set) var notes: [TripNote] = []
    var errorMessage: String?
    private let file = NoteFile()

    func load() async {
        do {
            notes = try await file.load().sorted { $0.date > $1.date }
        } catch {
            errorMessage = "Your notes could not be loaded."
        }
    }

    func add(place: String, text: String) async {
        notes.insert(TripNote(place: place, text: text, date: .now), at: 0)
        await persist()
    }

    func delete(at offsets: IndexSet) async {
        notes.remove(atOffsets: offsets)
        await persist()
    }

    private func persist() async {
        do {
            try await file.save(notes)
        } catch {
            errorMessage = "Your notes could not be saved."
        }
    }
}

struct TripNotesApp: App {
    @State private var store = TripStore()

    var body: some Scene {
        WindowGroup {
            NoteListView()
                .environment(store)
                .task { await store.load() }
        }
    }
}

struct NoteListView: View {
    @Environment(TripStore.self) private var store
    @State private var isAdding = false

    var body: some View {
        NavigationStack {
            List {
                ForEach(store.notes) { note in
                    NoteRow(note: note)
                }
                .onDelete { offsets in
                    Task { await store.delete(at: offsets) }
                }
            }
            .overlay {
                if store.notes.isEmpty {
                    ContentUnavailableView("No notes yet", systemImage: "map")
                }
            }
            .navigationTitle("Trip Notes")
            .toolbar {
                Button {
                    isAdding = true
                } label: {
                    Label("Add note", systemImage: "plus")
                }
            }
            .sheet(isPresented: $isAdding) {
                AddNoteView()
            }
        }
    }
}

struct NoteRow: View {
    let note: TripNote

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(note.place)
                .font(.headline)
            Text(note.text)
                .font(.body)
                .lineLimit(2)
            Text(note.date, format: .dateTime.day().month().year())
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .combine)
    }
}

struct AddNoteView: View {
    @Environment(TripStore.self) private var store
    @Environment(\.dismiss) private var dismiss
    @State private var place = ""
    @State private var text = ""

    var body: some View {
        NavigationStack {
            Form {
                TextField("Place", text: $place)
                TextField("What happened?", text: $text, axis: .vertical)
                    .lineLimit(3...8)
            }
            .navigationTitle("New note")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        Task {
                            await store.add(place: place, text: text)
                            dismiss()
                        }
                    }
                    .disabled(place.trimmingCharacters(in: .whitespaces).isEmpty)
                }
            }
        }
    }
}
