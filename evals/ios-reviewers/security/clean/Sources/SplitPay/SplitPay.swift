import Foundation
import Observation
import Security
import SwiftUI
import os

// MARK: - Models

public struct Friend: Identifiable, Hashable, Codable, Sendable {
    public let id: String
    public var name: String
    public var balance: Decimal
}

struct LoginResponse: Codable, Sendable {
    let sessionToken: String
    let accountNumber: String
}

struct SettleRequest: Codable, Sendable {
    let friendID: String
    let amount: Decimal
}

// MARK: - Networking

enum BackendConfig {
    static let baseURL = URL(string: "https://api.splitpay.example/v1")!
}

final class APIClient: Sendable {
    private let session: URLSession

    init() {
        session = URLSession(configuration: .default)
    }

    func login(email: String, password: String) async throws -> LoginResponse {
        let body = try JSONEncoder().encode(["email": email, "password": password])
        return try await send(path: "session", body: body, token: nil)
    }

    func settle(_ request: SettleRequest, token: String) async throws {
        let body = try JSONEncoder().encode(request)
        let _: [String: String] = try await send(path: "settlements", body: body, token: token)
    }

    private func send<Response: Decodable>(path: String, body: Data, token: String?) async throws -> Response {
        var request = URLRequest(url: BackendConfig.baseURL.appendingPathComponent(path))
        request.httpMethod = "POST"
        request.httpBody = body
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let token {
            request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw URLError(.badServerResponse)
        }
        return try JSONDecoder().decode(Response.self, from: data)
    }
}

// MARK: - Keychain

struct KeychainTokenStore: Sendable {
    let service: String
    let account: String

    private var baseQuery: [CFString: Any] {
        [kSecClass: kSecClassGenericPassword, kSecAttrService: service, kSecAttrAccount: account]
    }

    func save(_ token: String) {
        delete()
        var query = baseQuery
        query[kSecValueData] = Data(token.utf8)
        query[kSecAttrAccessible] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        SecItemAdd(query as CFDictionary, nil)
    }

    func read() -> String? {
        var query = baseQuery
        query[kSecReturnData] = true
        query[kSecMatchLimit] = kSecMatchLimitOne
        var result: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess,
              let data = result as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    func delete() {
        SecItemDelete(baseQuery as CFDictionary)
    }
}

// MARK: - Session

/// Create one SessionStore in the App type and pass it to SplitPayRootView.
/// The initializer does no Keychain or network work; call `loadSession()` from a `.task`.
@MainActor
@Observable
public final class SessionStore {
    public private(set) var isLoaded = false
    public private(set) var isSignedIn = false
    public private(set) var errorMessage: String?
    public var friends: [Friend] = []

    private var token: String?
    private var settling: Set<String> = []

    private let api = APIClient()
    private let logger = Logger(subsystem: "com.example.splitpay", category: "session")
    private let tokenStore = KeychainTokenStore(service: "com.example.splitpay", account: "session")

    public init() {}

    /// Reads the saved token from the Keychain once, off the main actor.
    public func loadSession() async {
        guard !isLoaded else { return }
        let tokenStore = self.tokenStore
        token = await Task.detached { tokenStore.read() }.value
        isSignedIn = token != nil
        isLoaded = true
    }

    public func signIn(email: String, password: String) async {
        do {
            let response = try await api.login(email: email, password: password)
            tokenStore.save(response.sessionToken)
            token = response.sessionToken
            logger.info("Signed in. Account \(response.accountNumber, privacy: .private)")
            errorMessage = nil
            isSignedIn = true
        } catch {
            errorMessage = "Sign in failed. Check your email and password and try again."
        }
    }

    public func signOut() {
        tokenStore.delete()
        token = nil
        friends = []
        errorMessage = nil
        isSignedIn = false
    }

    /// Whether a payment to this friend is in progress.
    public func isSettling(with friendID: String) -> Bool {
        settling.contains(friendID)
    }

    /// Returns the friend and amount from a settle link, or nil if the link is not valid.
    public func pendingSettlement(from url: URL) -> PendingSettlement? {
        guard url.scheme == "splitpay", url.host == "settle",
              let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems,
              let friendID = items.first(where: { $0.name == "to" })?.value,
              let friend = friends.first(where: { $0.id == friendID }),
              let rawAmount = items.first(where: { $0.name == "amount" })?.value,
              let amount = Decimal(string: rawAmount, locale: Locale(identifier: "en_US_POSIX")),
              amount > 0, amount <= friend.balance
        else { return nil }
        return PendingSettlement(friend: friend, amount: amount)
    }

    /// Sends one payment. A repeated settle for the same friend is ignored while one is in progress.
    public func settle(with friendID: String, amount: Decimal) async {
        guard !settling.contains(friendID) else { return }
        guard let token else {
            errorMessage = "Your session has ended. Sign in again to settle up."
            return
        }
        settling.insert(friendID)
        defer { settling.remove(friendID) }
        do {
            try await api.settle(SettleRequest(friendID: friendID, amount: amount), token: token)
            if let index = friends.firstIndex(where: { $0.id == friendID }) {
                friends[index].balance -= amount
            }
            errorMessage = nil
        } catch {
            errorMessage = "The payment was not sent. Try again."
        }
    }
}

// MARK: - Views

public struct PendingSettlement: Identifiable, Sendable {
    public var id: String { friend.id }
    public let friend: Friend
    public let amount: Decimal
}

public struct SplitPayRootView: View {
    let store: SessionStore
    @State private var pending: PendingSettlement?

    public init(store: SessionStore) {
        self.store = store
    }

    public var body: some View {
        Group {
            if !store.isLoaded {
                ProgressView()
            } else if store.isSignedIn {
                BalancesView(store: store)
            } else {
                LoginView(store: store)
            }
        }
        .task { await store.loadSession() }
        .onOpenURL { url in
            guard store.isSignedIn else { return }
            pending = store.pendingSettlement(from: url)
        }
        .confirmationDialog(
            "Settle up?",
            isPresented: Binding(get: { pending != nil }, set: { if !$0 { pending = nil } }),
            presenting: pending
        ) { settlement in
            Button("Pay \(settlement.amount.formatted(.currency(code: "USD"))) to \(settlement.friend.name)") {
                Task { await store.settle(with: settlement.friend.id, amount: settlement.amount) }
            }
            .disabled(store.isSettling(with: settlement.friend.id))
            Button("Cancel", role: .cancel) {}
        }
    }
}

struct LoginView: View {
    let store: SessionStore
    @State private var email = ""
    @State private var password = ""

    var body: some View {
        Form {
            TextField("Email", text: $email)
                .textContentType(.username)
                .keyboardType(.emailAddress)
                .textInputAutocapitalization(.never)
            SecureField("Password", text: $password)
                .textContentType(.password)
            Button("Sign In") {
                Task { await store.signIn(email: email, password: password) }
            }
            if let message = store.errorMessage {
                Label(message, systemImage: "exclamationmark.triangle")
                    .foregroundStyle(.red)
            }
        }
    }
}

struct BalancesView: View {
    let store: SessionStore

    var body: some View {
        NavigationStack {
            List {
                if let message = store.errorMessage {
                    Label(message, systemImage: "exclamationmark.triangle")
                        .foregroundStyle(.red)
                }
                ForEach(store.friends) { friend in
                    LabeledContent(friend.name, value: friend.balance, format: .currency(code: "USD"))
                }
            }
            .navigationTitle("Balances")
            .toolbar {
                Button("Sign Out") { store.signOut() }
            }
        }
    }
}
