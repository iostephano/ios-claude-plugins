import ImageIO
import Observation
import SwiftUI
import UIKit

// MARK: - Models

public struct Ingredient: Identifiable {
    public let id: UUID
    public let name: String
    public let quantity: String

    public init(id: UUID = UUID(), name: String, quantity: String) {
        self.id = id
        self.name = name
        self.quantity = quantity
    }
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
            LazyVStack(alignment: .leading, spacing: 12) {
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
            ForEach(store.favorites) { recipe in
                RecipeRow(recipe: recipe, imageURL: store.imageURL(for: recipe))
            }
            .onMove { store.moveFavorites(from: $0, to: $1) }
            .onDelete { store.deleteFavorites(at: $0) }
        }
        .navigationTitle("Favorites")
        .toolbar { EditButton() }
    }
}

// MARK: - Thumbnails

actor ThumbnailLoader {
    static let shared = ThumbnailLoader()

    private let cache = NSCache<NSURL, UIImage>()

    func thumbnail(for url: URL, maxPixelSize: Int) -> UIImage? {
        if let cached = cache.object(forKey: url as NSURL) {
            return cached
        }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: maxPixelSize,
        ]
        guard
            let source = CGImageSourceCreateWithURL(url as CFURL, nil),
            let cgImage = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary)
        else { return nil }
        let image = UIImage(cgImage: cgImage)
        cache.setObject(image, forKey: url as NSURL)
        return image
    }
}

// MARK: - Row

struct RecipeRow: View {
    let recipe: Recipe
    let imageURL: URL

    @State private var photo: UIImage?
    @Environment(\.displayScale) private var displayScale

    var body: some View {
        HStack(spacing: 12) {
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
                Text("\(recipe.minutes) min - \(recipe.createdAt.formatted(date: .abbreviated, time: .omitted))")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
            Spacer()
        }
        .padding(.vertical, 4)
        .task(id: imageURL) {
            photo = await ThumbnailLoader.shared.thumbnail(
                for: imageURL,
                maxPixelSize: Int(56 * displayScale)
            )
        }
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
