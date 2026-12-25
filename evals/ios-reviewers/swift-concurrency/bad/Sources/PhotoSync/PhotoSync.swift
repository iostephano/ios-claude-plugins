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
    private let uploadSlots: DispatchSemaphore

    public init(client: LegacyUploadClient = LegacyUploadClient(), maxConcurrentUploads: Int = 3) {
        self.client = client
        self.uploadSlots = DispatchSemaphore(value: maxConcurrentUploads)
    }

    public func send(_ photo: Photo) async throws -> Int {
        uploadSlots.wait()
        defer { uploadSlots.signal() }
        return try await performUpload(photo)
    }

    private func performUpload(_ photo: Photo) async throws -> Int {
        try await withCheckedThrowingContinuation { continuation in
            client.upload(photo) { statusCode, error in
                if let error {
                    continuation.resume(throwing: error)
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
    private var thumbnails: [UUID: Thumbnail] = [:]

    public init(renderer: ThumbnailRenderer = ThumbnailRenderer()) {
        self.renderer = renderer
    }

    public func thumbnail(for photo: Photo) async -> Thumbnail {
        if let cached = thumbnails[photo.id] {
            return cached
        }
        let thumbnail = await renderer.render(photo)
        thumbnails[photo.id] = thumbnail
        return thumbnail
    }
}

// MARK: - Sync engine

final class SyncStatistics {
    var uploadedCount = 0
}

public final class PhotoSyncEngine: Sendable {
    private let uploader: PhotoUploader
    private let thumbnails: ThumbnailCache

    public init(uploader: PhotoUploader = PhotoUploader(), thumbnails: ThumbnailCache = ThumbnailCache()) {
        self.uploader = uploader
        self.thumbnails = thumbnails
    }

    public func uploadBatch(_ photos: [Photo]) async -> Int {
        let statistics = SyncStatistics()
        await withTaskGroup(of: Void.self) { group in
            for photo in photos {
                group.addTask {
                    guard let status = try? await self.uploader.send(photo), status == 200 else { return }
                    statistics.uploadedCount += 1
                }
            }
        }
        return statistics.uploadedCount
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

public final class SyncViewModel: ObservableObject {
    @Published public private(set) var uploadedCount = 0
    @Published public private(set) var statusText = "Idle"

    private let engine: PhotoSyncEngine

    public init(engine: PhotoSyncEngine = PhotoSyncEngine()) {
        self.engine = engine
    }

    public func startSync(_ photos: [Photo]) {
        statusText = "Uploading \(photos.count) photos"
        Task.detached {
            let count = await self.engine.uploadBatch(photos)
            self.uploadedCount = count
            self.statusText = "Uploaded \(count) of \(photos.count)"
        }
    }
}
