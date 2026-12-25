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

struct SessionResponse: Decodable {
    let token: String
}

struct NotesAPI: Sendable {
    var baseURL = "https://api.example.com"

    func signIn(email: String, password: String) async throws -> String {
        var request = URLRequest(url: try endpoint("/v1/session"))
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(["email": email, "password": password])
        let (data, response) = try await URLSession.shared.data(for: request)
        try check(response)
        return try JSONDecoder().decode(SessionResponse.self, from: data).token
    }

    func fetchNotes(token: String) async throws -> [TripNote] {
        var request = URLRequest(url: try endpoint("/v1/notes"))
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        let (data, response) = try await URLSession.shared.data(for: request)
        try check(response)
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode([TripNote].self, from: data)
    }

    private func endpoint(_ path: String) throws -> URL {
        guard let url = URL(string: baseURL + path) else { throw URLError(.badURL) }
        return url
    }

    private func check(_ response: URLResponse) throws {
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw URLError(.badServerResponse)
        }
    }
}

@MainActor
@Observable
final class Session {
    private(set) var token: String?
    var errorMessage: String?
    private let api = NotesAPI()

    init() {
        token = UserDefaults.standard.string(forKey: "sessionToken")
    }

    func signIn(email: String, password: String) async {
        do {
            let newToken = try await api.signIn(email: email, password: password)
            token = newToken
            UserDefaults.standard.set(newToken, forKey: "sessionToken")
            print("Signed in with token \(newToken)")
            errorMessage = nil
        } catch {
            errorMessage = "Sign in failed. Check your email and password."
        }
    }

    func signOut() {
        token = nil
        UserDefaults.standard.removeObject(forKey: "sessionToken")
    }
}

@Observable
final class SyncModel: @unchecked Sendable {
    var notes: [TripNote] = []
    var isSyncing = false
    var lastSync: Date?
    var errorMessage: String?
    private let api = NotesAPI()

    func start(token: String) {
        isSyncing = true
        Task.detached {
            do {
                let remote = try await self.api.fetchNotes(token: token)
                self.notes = remote.sorted { $0.date > $1.date }
                self.lastSync = .now
                self.errorMessage = nil
            } catch {
                self.errorMessage = "Sync failed. Try again later."
            }
            self.isSyncing = false
        }
    }
}

struct TripNotesApp: App {
    @State private var store = TripStore()
    @State private var session = Session()
    @State private var sync = SyncModel()

    var body: some Scene {
        WindowGroup {
            NoteListView()
                .environment(store)
                .environment(session)
                .environment(sync)
                .task { await store.load() }
        }
    }
}

struct NoteListView: View {
    @Environment(TripStore.self) private var store
    @State private var isAdding = false
    @State private var showsAccount = false

    var body: some View {
        NavigationStack {
            List {
                NavigationLink("Synced notes") {
                    SyncedNotesView()
                }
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
                    showsAccount = true
                } label: {
                    Label("Account", systemImage: "person.crop.circle")
                }
                Button {
                    isAdding = true
                } label: {
                    Label("Add note", systemImage: "plus")
                }
            }
            .sheet(isPresented: $isAdding) {
                AddNoteView()
            }
            .sheet(isPresented: $showsAccount) {
                AccountView()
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

struct SyncedNotesView: View {
    @Environment(SyncModel.self) private var sync

    var body: some View {
        List {
            ForEach(sync.notes.indices, id: \.self) { index in
                HStack {
                    NoteRow(note: sync.notes[index])
                    Spacer()
                    ShareLink(item: "\(sync.notes[index].place): \(sync.notes[index].text)") {
                        Image(systemName: "square.and.arrow.up")
                    }
                    .buttonStyle(.borderless)
                }
            }
            .onDelete { offsets in
                sync.notes.remove(atOffsets: offsets)
            }
        }
        .overlay {
            if sync.isSyncing {
                ProgressView("Syncing")
            } else if sync.notes.isEmpty {
                ContentUnavailableView("Nothing synced yet", systemImage: "icloud")
            }
        }
        .navigationTitle("Synced notes")
    }
}

struct AccountView: View {
    @Environment(Session.self) private var session
    @Environment(SyncModel.self) private var sync
    @Environment(\.dismiss) private var dismiss
    @State private var email = ""
    @State private var password = ""

    var body: some View {
        NavigationStack {
            Form {
                if let token = session.token {
                    Section {
                        Button("Sync now") { sync.start(token: token) }
                            .disabled(sync.isSyncing)
                        if let lastSync = sync.lastSync {
                            Text("Last sync \(lastSync, format: .relative(presentation: .named))")
                        }
                        if let message = sync.errorMessage {
                            Text(message).foregroundStyle(.red)
                        }
                    }
                    Button("Sign out", role: .destructive) { session.signOut() }
                } else {
                    TextField("Email", text: $email)
                        .textContentType(.username)
                        .keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never)
                    SecureField("Password", text: $password)
                        .textContentType(.password)
                    Button("Sign in") {
                        Task { await session.signIn(email: email, password: password) }
                    }
                    .disabled(email.isEmpty || password.isEmpty)
                    if let message = session.errorMessage {
                        Text(message).foregroundStyle(.red)
                    }
                }
            }
            .navigationTitle("Account")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
    }
}
