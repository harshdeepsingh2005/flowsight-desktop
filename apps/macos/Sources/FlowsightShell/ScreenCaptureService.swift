import AppKit
import CoreGraphics
import Foundation
import ScreenCaptureKit
import FlowsightCore

public enum CaptureError: Error, LocalizedError {
    case permissionDenied
    case noDisplayFound
    case encodingFailed

    public var errorDescription: String? {
        switch self {
        case .permissionDenied:
            return "Screen Recording permission is not granted. Enable FLOWSIGHT in System Settings > Privacy & Security > Screen Recording."
        case .noDisplayFound:
            return "No active display available for capture."
        case .encodingFailed:
            return "Failed to encode captured frame to PNG."
        }
    }
}

public struct CapturedFrameResult {
    public let payload: CaptureFramePayload
    public let cgImage: CGImage
    public let displayOrigin: CGPoint
}

public enum ScreenCaptureService {
    public static func hasPermission() -> Bool {
        CGPreflightScreenCaptureAccess()
    }

    public static func requestPermission() -> Bool {
        CGRequestScreenCaptureAccess()
    }

    public static func probePermissionLive() async -> Bool {
        if CGPreflightScreenCaptureAccess() {
            return true
        }
        do {
            let content = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true)
            return !content.displays.isEmpty
        } catch {
            return false
        }
    }

    @MainActor
    public static func captureMainDisplay() async throws -> CapturedFrameResult {
        let content: SCShareableContent
        do {
            content = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true)
        } catch {
            throw CaptureError.permissionDenied
        }
        guard let display = content.displays.first else {
            throw CaptureError.noDisplayFound
        }

        let frontApp = NSWorkspace.shared.frontmostApplication
        let appName = frontApp?.localizedName ?? "Unknown"

        let filter = SCContentFilter(display: display, excludingWindows: [])
        let scale = Int(NSScreen.main?.backingScaleFactor ?? 2.0)
        let config = SCStreamConfiguration()
        config.width = display.width * scale
        config.height = display.height * scale
        config.showsCursor = true

        let cgImage = try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: config)
        let rep = NSBitmapImageRep(cgImage: cgImage)
        guard let pngData = rep.representation(using: .png, properties: [:]) else {
            throw CaptureError.encodingFailed
        }

        let bounds = Bounds(
            x: Double(display.frame.origin.x),
            y: Double(display.frame.origin.y),
            width: Double(display.width),
            height: Double(display.height),
            coordinateSpace: .displayPoints
        )

        let payload = CaptureFramePayload(
            frameId: UUID().uuidString,
            appName: appName,
            windowTitle: "",
            windowId: nil,
            displayId: Int(display.displayID),
            pixelWidth: cgImage.width,
            pixelHeight: cgImage.height,
            displayScale: Double(scale),
            bounds: bounds,
            capturedAt: ISO8601DateFormatter().string(from: Date()),
            imageFormat: "png",
            imageBase64: pngData.base64EncodedString()
        )

        return CapturedFrameResult(payload: payload, cgImage: cgImage, displayOrigin: display.frame.origin)
    }
}
