import AppKit
import ApplicationServices
import Foundation
import FlowsightCore

public enum AccessibilityService {
    public static func isTrusted() -> Bool {
        AXIsProcessTrusted()
    }

    public static func frontmostElements(maxElements: Int = 120, maxDepth: Int = 4) -> [AXElementDTO] {
        guard isTrusted(), let app = NSWorkspace.shared.frontmostApplication else {
            return []
        }
        let appRoot = AXUIElementCreateApplication(app.processIdentifier)
        // Prefer focused window scoping when available
        var focusedWinRef: CFTypeRef?
        let root: AXUIElement = {
            if AXUIElementCopyAttributeValue(appRoot, kAXFocusedWindowAttribute as CFString, &focusedWinRef) == .success,
               let win = focusedWinRef {
                return (win as! AXUIElement)
            }
            return appRoot
        }()
        var results: [AXElementDTO] = []
        var counter = 0

        func traverse(_ element: AXUIElement, depth: Int) {
            if depth > maxDepth || results.count >= maxElements { return }

            let role = stringAttr(element, kAXRoleAttribute) ?? "AXUnknown"
            let title = stringAttr(element, kAXTitleAttribute)
                ?? stringAttr(element, kAXDescriptionAttribute)
                ?? ""
            let value = stringAttr(element, kAXValueAttribute) ?? ""
            let enabled = boolAttr(element, kAXEnabledAttribute) ?? true

            if let frame = rectAttr(element), frame.width > 1, frame.height > 1, !title.isEmpty || !value.isEmpty {
                counter += 1
                results.append(
                    AXElementDTO(
                        elementId: "ax-\(counter)",
                        role: role,
                        title: title,
                        value: value,
                        bounds: Bounds(
                            x: Double(frame.origin.x),
                            y: Double(frame.origin.y),
                            width: Double(frame.size.width),
                            height: Double(frame.size.height),
                            coordinateSpace: .displayPoints
                        ),
                        enabled: enabled
                    )
                )
            }

            var childrenRef: CFTypeRef?
            if AXUIElementCopyAttributeValue(element, kAXChildrenAttribute as CFString, &childrenRef) == .success,
               let children = childrenRef as? [AXUIElement] {
                for child in children {
                    if results.count >= maxElements { break }
                    traverse(child, depth: depth + 1)
                }
            }
        }

        traverse(root, depth: 0)
        return results
    }

    private static func stringAttr(_ element: AXUIElement, _ attr: String) -> String? {
        var ref: CFTypeRef?
        guard AXUIElementCopyAttributeValue(element, attr as CFString, &ref) == .success else { return nil }
        return ref as? String
    }

    private static func boolAttr(_ element: AXUIElement, _ attr: String) -> Bool? {
        var ref: CFTypeRef?
        guard AXUIElementCopyAttributeValue(element, attr as CFString, &ref) == .success else { return nil }
        return (ref as? NSNumber)?.boolValue
    }

    private static func rectAttr(_ element: AXUIElement) -> CGRect? {
        var posRef: CFTypeRef?
        var sizeRef: CFTypeRef?
        guard AXUIElementCopyAttributeValue(element, kAXPositionAttribute as CFString, &posRef) == .success,
              AXUIElementCopyAttributeValue(element, kAXSizeAttribute as CFString, &sizeRef) == .success,
              let posVal = posRef,
              let sizeVal = sizeRef,
              CFGetTypeID(posVal) == AXValueGetTypeID(),
              CFGetTypeID(sizeVal) == AXValueGetTypeID() else {
            return nil
        }
        var point = CGPoint.zero
        var size = CGSize.zero
        AXValueGetValue(posVal as! AXValue, .cgPoint, &point)
        AXValueGetValue(sizeVal as! AXValue, .cgSize, &size)
        return CGRect(origin: point, size: size)
    }
}
