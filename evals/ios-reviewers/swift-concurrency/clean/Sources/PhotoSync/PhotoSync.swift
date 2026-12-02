import Combine
import Foundation

// MARK: - Models

public struct Photo: Sendable, Hashable, Identifiable {
    public let id: UUID
    public let fileName: String
    public let byteCount: Int
    public let capturedAt: Date

    public init(id: UUID = UUID(), fileName: String, byteCount: Int, capturedAt: Date) {
        self.id = id
        self.fileName = fileName
        self.byteCount = byteCount
        self.capturedAt = capturedAt
    }
}

public struct Thumbnail: Sendable {
    public let photoID: UUID
    public let data: Data
}

public enum PhotoSyncError: Error, Sendable {
    case uploadRejected(statusCode: Int)
    case missingResponse
}

// MARK: - Upload client

/// Client for the photo backend. Reports the HTTP status code or an error.
public final class LegacyUploadClient: Sendable {
    public init() {}

    public func upload(_ photo: Photo, completion: @escaping @Sendable (Int?, Error?) -> Void) {
        DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 0.05) {
            if photo.byteCount > 50_000_000 {
                completion(413, PhotoSyncError.uploadRejected(statusCode: 413))
            } else {
                completion(200, nil)
            }
        }
    }
}

public struct PhotoUploader: Sendable {
    private let client: LegacyUploadClient

    public init(client: LegacyUploadClient = LegacyUploadClient()) {
        self.client = client
    }

    public func send(_ photo: Photo) async throws -> Int {
        try await performUpload(photo)
    }

    private func performUpload(_ photo: Photo) async throws -> Int {
        try await withCheckedThrowingContinuation { continuation in
            client.upload(photo) { statusCode, error in
                if let error {
                    continuation.resume(throwing: error)
                    return
                }
                guard let statusCode else {
                    continuation.resume(throwing: PhotoSyncError.missingResponse)
                    return
                }
                continuation.resume(returning: statusCode)
            }
        }
    }
}

// MARK: - Thumbnails

public struct ThumbnailRenderer: Sendable {
    public let maxDimension: Int

    public init(maxDimension: Int = 256) {
        self.maxDimension = maxDimension
    }

    public func render(_ photo: Photo) async -> Thumbnail {
        await Task.yield()
        let seed = UInt8(truncatingIfNeeded: photo.fileName.utf8.count)
        var bytes = [UInt8](repeating: 0, count: maxDimension * maxDimension / 64)
        for index in bytes.indices {
            bytes[index] = seed &+ UInt8(truncatingIfNeeded: index)
        }
        return Thumbnail(photoID: photo.id, data: Data(bytes))
    }
}

public actor ThumbnailCache {
    private let renderer: ThumbnailRenderer
    private var entries: [UUID: Entry] = [:]

    private enum Entry {
        case ready(Thumbnail)
        case rendering(Task<Thumbnail, Never>)
    }

    public init(renderer: ThumbnailRenderer = ThumbnailRenderer()) {
        self.renderer = renderer
    }

    public func thumbnail(for photo: Photo) async -> Thumbnail {
        switch entries[photo.id] {
        case .ready(let thumbnail):
            return thumbnail
        case .rendering(let task):
            return await task.value
        case nil:
            let renderer = self.renderer
            let task = Task { await renderer.render(photo) }
            entries[photo.id] = .rendering(task)
            let thumbnail = await task.value
            entries[photo.id] = .ready(thumbnail)
            return thumbnail
        }
    }
}

// MARK: - Sync engine

public final class PhotoSyncEngine: Sendable {
    private let uploader: PhotoUploader
    private let thumbnails: ThumbnailCache
    private let maxConcurrentUploads: Int

    public init(
        uploader: PhotoUploader = PhotoUploader(),
        thumbnails: ThumbnailCache = ThumbnailCache(),
        maxConcurrentUploads: Int = 3
    ) {
        self.uploader = uploader
        self.thumbnails = thumbnails
        self.maxConcurrentUploads = max(1, maxConcurrentUploads)
    }

    /// Uploads the photos and returns how many succeeded. Throws `CancellationError` when cancelled.
    public func uploadBatch(_ photos: [Photo]) async throws -> Int {
        try await withThrowingTaskGroup(of: Bool.self) { group in
            var pending = photos[...]
            var uploadedCount = 0
            for _ in 0..<maxConcurrentUploads {
                guard let photo = pending.popFirst() else { break }
                group.addTask { try await self.uploadSucceeded(photo) }
            }
            for try await succeeded in group {
                if succeeded { uploadedCount += 1 }
                if Task.isCancelled { continue }
                if let photo = pending.popFirst() {
                    group.addTask { try await self.uploadSucceeded(photo) }
                }
            }
            return uploadedCount
        }
    }

    /// Returns whether the upload succeeded. Cancellation is rethrown, not counted as a failure.
    private func uploadSucceeded(_ photo: Photo) async throws -> Bool {
        try Task.checkCancellation()
        do {
            return try await uploader.send(photo) == 200
        } catch is CancellationError {
            throw CancellationError()
        } catch {
            return false
        }
    }

    public func prefetchThumbnails(for photos: [Photo]) async -> [UUID: Thumbnail] {
        await withTaskGroup(of: Thumbnail.self) { group in
            for photo in photos {
                group.addTask { await self.thumbnails.thumbnail(for: photo) }
            }
            var result: [UUID: Thumbnail] = [:]
            for await thumbnail in group {
                result[thumbnail.photoID] = thumbnail
            }
            return result
        }
    }
}

// MARK: - View model

@MainActor
public final class SyncViewModel: ObservableObject {
    @Published public private(set) var uploadedCount = 0
    @Published public private(set) var statusText = "Idle"

    private let engine: PhotoSyncEngine
    private var syncTask: Task<Void, Never>?

    public init(engine: PhotoSyncEngine = PhotoSyncEngine()) {
        self.engine = engine
    }

    public func startSync(_ photos: [Photo]) {
        syncTask?.cancel()
        statusText = "Uploading \(photos.count) photos"
        syncTask = Task {
            do {
                let count = try await engine.uploadBatch(photos)
                guard !Task.isCancelled else { return }
                uploadedCount = count
                statusText = "Uploaded \(count) of \(photos.count)"
            } catch is CancellationError {
                // cancelSync or a newer startSync owns the state now.
                return
            } catch {
                guard !Task.isCancelled else { return }
                statusText = "Sync failed"
            }
        }
    }

    public func cancelSync() {
        syncTask?.cancel()
        syncTask = nil
        statusText = "Cancelled"
    }
}
