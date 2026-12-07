import AppKit
import ApplicationServices
import CoreGraphics
import Foundation
import FlowsightCore

public enum NativeActionError: Error, LocalizedError {
    case accessibilityNotTrusted
    case wrongTargetApp(expected: String, actual: String)
    case staleEvidence(ageSeconds: Double)
    case lowConfidence(Double)
    case missingCoordinates

    public var errorDescription: String? {
        switch self {
        case .accessibilityNotTrusted:
            return "Accessibility permission required for native UI actions."
        case .wrongTargetApp(let expected, let actual):
            return "Focus mismatch: expected '\(expected)', active '\(actual)'."
        case .staleEvidence(let age):
            return String(format: "Evidence is %.1fs old; re-observation required.", age)
        case .lowConfidence(let conf):
            return String(format: "Target confidence %.2f is below safety threshold.", conf)
        case .missingCoordinates:
            return "Target coordinates required for pointer action."
        }
    }
}

public enum NativeActionExecutor {
    @MainActor
    public static func execute(_ action: NativeActionRequest, maxEvidenceAge: Double = 15.0) throws -> String {
        guard AXIsProcessTrusted() else {
            throw NativeActionError.accessibilityNotTrusted
        }
        guard action.confidence >= 0.45 else {
            throw NativeActionError.lowConfidence(action.confidence)
        }
        if let ts = ISO8601DateFormatter().date(from: action.timestamp) {
            let age = Date().timeIntervalSince(ts)
            if age > maxEvidenceAge {
                throw NativeActionError.staleEvidence(ageSeconds: age)
            }
        }

        let activeApp = NSWorkspace.shared.frontmostApplication?.localizedName ?? "Unknown"
        if action.actionType != .focusWindow && !action.targetApp.isEmpty && activeApp != action.targetApp {
            throw NativeActionError.wrongTargetApp(expected: action.targetApp, actual: activeApp)
        }

        switch action.actionType {
        case .focusWindow:
            if let app = NSWorkspace.shared.runningApplications.first(where: { $0.localizedName == action.targetApp }) {
                app.activate()
                return "Activated \(action.targetApp)"
            }
            throw NativeActionError.wrongTargetApp(expected: action.targetApp, actual: activeApp)

        case .click, .doubleClick, .rightClick:
            guard let coords = action.coordinates else {
                throw NativeActionError.missingCoordinates
            }
            let pt = CGPoint(x: coords.x, y: coords.y)
            let downType: CGEventType = action.actionType == .rightClick ? .rightMouseDown : .leftMouseDown
            let upType: CGEventType = action.actionType == .rightClick ? .rightMouseUp : .leftMouseUp
            let button: CGMouseButton = action.actionType == .rightClick ? .right : .left
            let clicks = action.actionType == .doubleClick ? 2 : 1

            for clickNum in 1...clicks {
                let down = CGEvent(mouseEventSource: nil, mouseType: downType, mouseCursorPosition: pt, mouseButton: button)
                let up = CGEvent(mouseEventSource: nil, mouseType: upType, mouseCursorPosition: pt, mouseButton: button)
                down?.setIntegerValueField(.mouseEventClickState, value: Int64(clickNum))
                up?.setIntegerValueField(.mouseEventClickState, value: Int64(clickNum))
                down?.post(tap: .cghidEventTap)
                up?.post(tap: .cghidEventTap)
            }
            return "Performed \(action.actionType.rawValue) at (\(Int(pt.x)), \(Int(pt.y)))"

        case .typeText:
            let text = action.inputText ?? ""
            for scalar in text.unicodeScalars {
                var utf16 = UniChar(scalar.value)
                let down = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: true)
                let up = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: false)
                down?.keyboardSetUnicodeString(stringLength: 1, unicodeString: &utf16)
                up?.keyboardSetUnicodeString(stringLength: 1, unicodeString: &utf16)
                down?.post(tap: .cghidEventTap)
                up?.post(tap: .cghidEventTap)
            }
            return "Typed \(text.count) character(s)"

        case .pressKey, .shortcut:
            let keyCode = CGKeyCode(action.keyCode ?? 36) // Return default
            let down = CGEvent(keyboardEventSource: nil, virtualKey: keyCode, keyDown: true)
            let up = CGEvent(keyboardEventSource: nil, virtualKey: keyCode, keyDown: false)
            if action.modifiers.contains("command") {
                down?.flags.insert(.maskCommand)
                up?.flags.insert(.maskCommand)
            }
            if action.modifiers.contains("shift") {
                down?.flags.insert(.maskShift)
                up?.flags.insert(.maskShift)
            }
            down?.post(tap: .cghidEventTap)
            up?.post(tap: .cghidEventTap)
            return "Pressed key \(keyCode)"

        case .scroll:
            let delta = Int32(action.scrollDeltaY ?? -3)
            let ev = CGEvent(scrollWheelEvent2Source: nil, units: .line, wheelCount: 1, wheel1: delta, wheel2: 0, wheel3: 0)
            ev?.post(tap: .cghidEventTap)
            return "Scrolled \(delta) lines"

        case .waitForTransition:
            return "Waited for transition"
        }
    }
}
