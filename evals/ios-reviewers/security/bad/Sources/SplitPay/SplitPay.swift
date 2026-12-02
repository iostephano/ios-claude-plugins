import Foundation
import Observation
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
    static let apiKey = "86a71bd5bb39f5700e46c841b4768daa"
}

final class SessionTrustDelegate: NSObject, URLSessionDelegate, Sendable {
    func urlSession(
        _ session: URLSession,
        didReceive challenge: URLAuthenticationChallenge,
        completionHandler: @escaping @Sendable (URLSession.AuthChallengeDisposition, URLCredential?) -> Void
    ) {
        if challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
           let trust = challenge.protectionSpace.serverTrust {
            completionHandler(.useCredential, URLCredential(trust: trust))
        } else {
            completionHandler(.performDefaultHandling, nil)
        }
    }
}

final class APIClient: Sendable {
    private let session: URLSession

    init() {
        session = URLSession(configuration: .default, delegate: SessionTrustDelegate(), delegateQueue: nil)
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
        request.setValue(BackendConfig.apiKey, forHTTPHeaderField: "X-Api-Key")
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

// MARK: - Session

@MainActor
@Observable
public final class SessionStore {
    public private(set) var isSignedIn = false
    public var friends: [Friend] = []

    private let api = APIClient()
    private let logger = Logger(subsystem: "com.example.splitpay", category: "session")
    private let tokenKey = "sessionToken"

    public init() {
        isSignedIn = UserDefaults.standard.string(forKey: tokenKey) != nil
    }

    public func signIn(email: String, password: String) async throws {
        let response = try await api.login(email: email, password: password)
        UserDefaults.standard.set(response.sessionToken, forKey: tokenKey)
        logger.info("Signed in. Account \(response.accountNumber, privacy: .public), session \(response.sessionToken, privacy: .public)")
        isSignedIn = true
    }

    public func signOut() {
        UserDefaults.standard.removeObject(forKey: tokenKey)
        friends = []
        isSignedIn = false
    }

    public func settle(with friendID: String, amount: Decimal) async throws {
        guard let token = UserDefaults.standard.string(forKey: tokenKey) else { return }
        try await api.settle(SettleRequest(friendID: friendID, amount: amount), token: token)
        if let index = friends.firstIndex(where: { $0.id == friendID }) {
            friends[index].balance -= amount
        }
    }
}

// MARK: - Views

public struct SplitPayRootView: View {
    @State private var store = SessionStore()

    public init() {}

    public var body: some View {
        Group {
            if store.isSignedIn {
                BalancesView(store: store)
            } else {
                LoginView(store: store)
            }
        }
        .onOpenURL { url in
            guard url.scheme == "splitpay", url.host == "settle" else { return }
            let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems ?? []
            let friendID = items.first { $0.name == "to" }?.value ?? ""
            let amount = Decimal(string: items.first { $0.name == "amount" }?.value ?? "") ?? 0
            Task { try? await store.settle(with: friendID, amount: amount) }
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
                Task { try? await store.signIn(email: email, password: password) }
            }
        }
    }
}

struct BalancesView: View {
    let store: SessionStore

    var body: some View {
        NavigationStack {
            List(store.friends) { friend in
                LabeledContent(friend.name, value: friend.balance, format: .currency(code: "USD"))
            }
            .navigationTitle("Balances")
            .toolbar {
                Button("Sign Out") { store.signOut() }
            }
        }
    }
}
