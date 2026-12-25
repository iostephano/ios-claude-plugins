import Observation
import SwiftUI
import UIKit

// MARK: - Models

public struct Ingredient: Identifiable {
    public var id: UUID { UUID() }
    public let name: String
    public let quantity: String
}

public struct Recipe: Identifiable {
    public let id: UUID
    public var title: String
    public var imageFileName: String
    public var createdAt: Date
    public var minutes: Int
    public var ingredients: [Ingredient]

    public init(
        id: UUID = UUID(),
        title: String,
        imageFileName: String,
        createdAt: Date,
        minutes: Int,
        ingredients: [Ingredient]
    ) {
        self.id = id
        self.title = title
        self.imageFileName = imageFileName
        self.createdAt = createdAt
        self.minutes = minutes
        self.ingredients = ingredients
    }
}

// MARK: - Store

@MainActor
@Observable
public final class RecipeStore {
    /// The Discover catalog. Usually several hundred recipes, synced from the server.
    public var feed: [Recipe]
    /// Recipes the user saved.
    public var favorites: [Recipe]
    public let imagesDirectory: URL

    public init(feed: [Recipe], favorites: [Recipe], imagesDirectory: URL) {
        self.feed = feed
        self.favorites = favorites
        self.imagesDirectory = imagesDirectory
    }

    public func imageURL(for recipe: Recipe) -> URL {
        imagesDirectory.appendingPathComponent(recipe.imageFileName)
    }

    public func recipe(withID id: Recipe.ID) -> Recipe? {
        feed.first { $0.id == id } ?? favorites.first { $0.id == id }
    }

    public func moveFavorites(from source: IndexSet, to destination: Int) {
        favorites.move(fromOffsets: source, toOffset: destination)
    }

    public func deleteFavorites(at offsets: IndexSet) {
        favorites.remove(atOffsets: offsets)
    }
}

// MARK: - Root

public struct RecipeBookRootView: View {
    @State private var store: RecipeStore

    public init(store: RecipeStore) {
        _store = State(initialValue: store)
    }

    public var body: some View {
        TabView {
            NavigationStack {
                FeedView(store: store)
                    .navigationDestination(for: Recipe.ID.self) { id in
                        if let recipe = store.recipe(withID: id) {
                            RecipeDetailView(recipe: recipe)
                        }
                    }
            }
            .tabItem { Label("Discover", systemImage: "fork.knife") }

            NavigationStack {
                FavoritesView(store: store)
            }
            .tabItem { Label("Favorites", systemImage: "heart") }
        }
    }
}

// MARK: - Feed

struct FeedView: View {
    let store: RecipeStore

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                ForEach(store.feed) { recipe in
                    NavigationLink(value: recipe.id) {
                        RecipeRow(recipe: recipe, imageURL: store.imageURL(for: recipe))
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(.horizontal)
        }
        .navigationTitle("Discover")
    }
}

// MARK: - Favorites

struct FavoritesView: View {
    let store: RecipeStore

    var body: some View {
        List {
            ForEach(store.favorites.indices, id: \.self) { index in
                RecipeRow(recipe: store.favorites[index], imageURL: store.imageURL(for: store.favorites[index]))
            }
            .onMove { store.moveFavorites(from: $0, to: $1) }
            .onDelete { store.deleteFavorites(at: $0) }
        }
        .navigationTitle("Favorites")
        .toolbar { EditButton() }
    }
}

// MARK: - Row

struct RecipeRow: View {
    let recipe: Recipe
    let imageURL: URL

    private var photo: UIImage? {
        guard let data = try? Data(contentsOf: imageURL) else { return nil }
        return UIImage(data: data)
    }

    var body: some View {
        let formatter = DateFormatter()
        formatter.dateStyle = .medium
        formatter.timeStyle = .none

        return HStack(spacing: 12) {
            Group {
                if let photo {
                    Image(uiImage: photo).resizable().scaledToFill()
                } else {
                    Color.secondary.opacity(0.2)
                }
            }
            .frame(width: 56, height: 56)
            .clipShape(RoundedRectangle(cornerRadius: 8))

            VStack(alignment: .leading, spacing: 4) {
                Text(recipe.title).font(.headline)
                Text("\(recipe.minutes) min - \(formatter.string(from: recipe.createdAt))")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
            Spacer()
        }
        .padding(.vertical, 4)
    }
}

// MARK: - Detail

struct RecipeDetailView: View {
    let recipe: Recipe

    var body: some View {
        List {
            Section("Ingredients") {
                ForEach(recipe.ingredients) { ingredient in
                    LabeledContent(ingredient.name, value: ingredient.quantity)
                }
            }
        }
        .navigationTitle(recipe.title)
    }
}
