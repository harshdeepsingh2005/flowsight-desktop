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

        let frontApp = NSWorkspace.shared.frontmostApplication
        let appName = frontApp?.localizedName ?? "Unknown"
        let frontPid = frontApp?.processIdentifier

        // Identify the active on-screen window for the frontmost app
        let activeWindow = content.windows.first { win in
            win.isOnScreen &&
            win.owningApplication?.processID == frontPid &&
            win.frame.width > 50 &&
            win.frame.height > 50
        }

        // Select the display containing (or overlapping most with) the active window
        let selectedDisplay: SCDisplay? = {
            if let winFrame = activeWindow?.frame {
                let best = content.displays.max { a, b in
                    let ia = a.frame.intersection(winFrame)
                    let ib = b.frame.intersection(winFrame)
                    let areaA = ia.isNull ? 0 : ia.width * ia.height
                    let areaB = ib.isNull ? 0 : ib.width * ib.height
                    return areaA < areaB
                }
                if let best, !best.frame.intersection(winFrame).isNull {
                    return best
                }
            }
            return content.displays.first
        }()

        guard let display = selectedDisplay else {
            throw CaptureError.noDisplayFound
        }

        // Match NSScreen backing scale factor for the selected display
        let screenScale: Double = {
            for screen in NSScreen.screens {
                if let num = screen.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber,
                   num.uint32Value == display.displayID {
                    return Double(screen.backingScaleFactor)
                }
            }
            return Double(NSScreen.main?.backingScaleFactor ?? 2.0)
        }()

        let filter = SCContentFilter(display: display, excludingWindows: [])
        let config = SCStreamConfiguration()
        config.width = Int(Double(display.width) * screenScale)
        config.height = Int(Double(display.height) * screenScale)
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
            windowTitle: activeWindow?.title ?? "",
            windowId: activeWindow.map { Int($0.windowID) },
            displayId: Int(display.displayID),
            pixelWidth: cgImage.width,
            pixelHeight: cgImage.height,
            displayScale: screenScale,
            bounds: bounds,
            capturedAt: ISO8601DateFormatter().string(from: Date()),
            imageFormat: "png",
            imageBase64: pngData.base64EncodedString()
        )

        return CapturedFrameResult(payload: payload, cgImage: cgImage, displayOrigin: display.frame.origin)
    }
}
