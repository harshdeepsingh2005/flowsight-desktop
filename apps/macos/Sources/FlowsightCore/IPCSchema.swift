import Foundation

public enum FlowsightIPCConstants {
    public static let schemaVersion = "1.0"
}

public enum CoordinateSpace: String, Codable, Sendable, Equatable {
    case screenshotPixels = "screenshot_pixels"
    case displayPoints = "display_points"
    case windowRelative = "window_relative"
    case accessibilityCoordinates = "accessibility_coordinates"
}

public struct Bounds: Codable, Sendable, Equatable {
    public let x: Double
    public let y: Double
    public let width: Double
    public let height: Double
    public let coordinateSpace: CoordinateSpace

    enum CodingKeys: String, CodingKey {
        case x, y, width, height
        case coordinateSpace = "coordinate_space"
    }

    public init(x: Double, y: Double, width: Double, height: Double, coordinateSpace: CoordinateSpace) {
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.coordinateSpace = coordinateSpace
    }
}

public enum IPCMessageType: String, Codable, Sendable {
    case ping
    case captureFrame = "capture_frame"
    case groundTarget = "ground_target"
    case planGuidance = "plan_guidance"
    case agentPlan = "agent_plan"
    case agentPlanGoal = "agent_plan_goal"
    case agentApprove = "agent_approve"
    case agentCancel = "agent_cancel"
    case agentHistory = "agent_history"
    case askScreen = "ask_screen"
    case shutdown
}

public struct CaptureFramePayload: Codable, Sendable, Equatable {
    public let frameId: String
    public let appName: String
    public let windowTitle: String
    public let windowId: Int?
    public let displayId: Int
    public let pixelWidth: Int
    public let pixelHeight: Int
    public let displayScale: Double
    public let bounds: Bounds
    public let capturedAt: String
    public let imageFormat: String
    public let imageBase64: String?

    enum CodingKeys: String, CodingKey {
        case frameId = "frame_id"
        case appName = "app_name"
        case windowTitle = "window_title"
        case windowId = "window_id"
        case displayId = "display_id"
        case pixelWidth = "pixel_width"
        case pixelHeight = "pixel_height"
        case displayScale = "display_scale"
        case bounds
        case capturedAt = "captured_at"
        case imageFormat = "image_format"
        case imageBase64 = "image_base64"
    }

    public init(
        frameId: String,
        appName: String,
        windowTitle: String,
        windowId: Int?,
        displayId: Int,
        pixelWidth: Int,
        pixelHeight: Int,
        displayScale: Double,
        bounds: Bounds,
        capturedAt: String,
        imageFormat: String = "png",
        imageBase64: String? = nil
    ) {
        self.frameId = frameId
        self.appName = appName
        self.windowTitle = windowTitle
        self.windowId = windowId
        self.displayId = displayId
        self.pixelWidth = pixelWidth
        self.pixelHeight = pixelHeight
        self.displayScale = displayScale
        self.bounds = bounds
        self.capturedAt = capturedAt
        self.imageFormat = imageFormat
        self.imageBase64 = imageBase64
    }
}

public enum AnyCodableValue: Codable, Sendable, Equatable {
    case string(String)
    case int(Int)
    case double(Double)
    case bool(Bool)
    case object([String: AnyCodableValue])
    case array([AnyCodableValue])
    case null

    public init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() {
            self = .null
        } else if let b = try? container.decode(Bool.self) {
            self = .bool(b)
        } else if let i = try? container.decode(Int.self) {
            self = .int(i)
        } else if let d = try? container.decode(Double.self) {
            self = .double(d)
        } else if let s = try? container.decode(String.self) {
            self = .string(s)
        } else if let arr = try? container.decode([AnyCodableValue].self) {
            self = .array(arr)
        } else if let obj = try? container.decode([String: AnyCodableValue].self) {
            self = .object(obj)
        } else {
            throw DecodingError.dataCorruptedError(in: container, debugDescription: "Unsupported JSON value")
        }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .string(let s): try container.encode(s)
        case .int(let i): try container.encode(i)
        case .double(let d): try container.encode(d)
        case .bool(let b): try container.encode(b)
        case .object(let o): try container.encode(o)
        case .array(let a): try container.encode(a)
        case .null: try container.encodeNil()
        }
    }
}

public struct IPCEnvelope<Payload: Codable & Sendable>: Codable, Sendable {
    public let schemaVersion: String
    public let requestId: String
    public let sessionId: String
    public let messageType: IPCMessageType
    public let timestamp: String
    public let authToken: String
    public let payload: Payload

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case requestId = "request_id"
        case sessionId = "session_id"
        case messageType = "message_type"
        case timestamp
        case authToken = "auth_token"
        case payload
    }

    public init(
        schemaVersion: String = FlowsightIPCConstants.schemaVersion,
        requestId: String = UUID().uuidString,
        sessionId: String,
        messageType: IPCMessageType,
        timestamp: String = ISO8601DateFormatter().string(from: Date()),
        authToken: String,
        payload: Payload
    ) {
        self.schemaVersion = schemaVersion
        self.requestId = requestId
        self.sessionId = sessionId
        self.messageType = messageType
        self.timestamp = timestamp
        self.authToken = authToken
        self.payload = payload
    }
}

public struct OCRBox: Codable, Sendable, Equatable {
    public let text: String
    public let bounds: Bounds
    public let confidence: Double
    public let frameId: String
    public let timestamp: String

    enum CodingKeys: String, CodingKey {
        case text, bounds, confidence, timestamp
        case frameId = "frame_id"
    }

    public init(text: String, bounds: Bounds, confidence: Double, frameId: String, timestamp: String) {
        self.text = text
        self.bounds = bounds
        self.confidence = confidence
        self.frameId = frameId
        self.timestamp = timestamp
    }
}

public struct AXElementDTO: Codable, Sendable, Equatable {
    public let elementId: String
    public let role: String
    public let title: String
    public let value: String
    public let bounds: Bounds
    public let enabled: Bool

    enum CodingKeys: String, CodingKey {
        case role, title, value, bounds, enabled
        case elementId = "element_id"
    }

    public init(elementId: String, role: String, title: String, value: String = "", bounds: Bounds, enabled: Bool = true) {
        self.elementId = elementId
        self.role = role
        self.title = title
        self.value = value
        self.bounds = bounds
        self.enabled = enabled
    }
}

public struct GroundTargetPayload: Codable, Sendable {
    public let query: String
    public let frameId: String
    public let appName: String
    public let displayScale: Double
    public let displayOriginX: Double
    public let displayOriginY: Double
    public let capturedAt: String
    public let maxAgeSeconds: Double
    public let ocrBoxes: [OCRBox]
    public let axElements: [AXElementDTO]

    enum CodingKeys: String, CodingKey {
        case query
        case frameId = "frame_id"
        case appName = "app_name"
        case displayScale = "display_scale"
        case displayOriginX = "display_origin_x"
        case displayOriginY = "display_origin_y"
        case capturedAt = "captured_at"
        case maxAgeSeconds = "max_age_seconds"
        case ocrBoxes = "ocr_boxes"
        case axElements = "ax_elements"
    }

    public init(
        query: String,
        frameId: String,
        appName: String,
        displayScale: Double,
        displayOriginX: Double = 0,
        displayOriginY: Double = 0,
        capturedAt: String,
        maxAgeSeconds: Double = 15.0,
        ocrBoxes: [OCRBox],
        axElements: [AXElementDTO]
    ) {
        self.query = query
        self.frameId = frameId
        self.appName = appName
        self.displayScale = displayScale
        self.displayOriginX = displayOriginX
        self.displayOriginY = displayOriginY
        self.capturedAt = capturedAt
        self.maxAgeSeconds = maxAgeSeconds
        self.ocrBoxes = ocrBoxes
        self.axElements = axElements
    }
}

public struct PlanGuidancePayload: Codable, Sendable {
    public let goal: String
    public let appName: String
    public let ocrBoxes: [OCRBox]
    public let axElements: [AXElementDTO]

    enum CodingKeys: String, CodingKey {
        case goal
        case appName = "app_name"
        case ocrBoxes = "ocr_boxes"
        case axElements = "ax_elements"
    }

    public init(goal: String, appName: String, ocrBoxes: [OCRBox], axElements: [AXElementDTO]) {
        self.goal = goal
        self.appName = appName
        self.ocrBoxes = ocrBoxes
        self.axElements = axElements
    }
}

public struct AgentStepRequest: Codable, Sendable {
    public let description: String
    public let toolName: String
    public let arguments: [String: String]
    public let preconditions: String
    public let expectedOutcome: String

    enum CodingKeys: String, CodingKey {
        case description, arguments, preconditions
        case toolName = "tool_name"
        case expectedOutcome = "expected_outcome"
    }

    public init(description: String, toolName: String, arguments: [String: String], preconditions: String, expectedOutcome: String) {
        self.description = description
        self.toolName = toolName
        self.arguments = arguments
        self.preconditions = preconditions
        self.expectedOutcome = expectedOutcome
    }
}

public struct AgentPlanPayload: Codable, Sendable {
    public let goal: String
    public let sandboxRoot: String
    public let steps: [AgentStepRequest]

    enum CodingKeys: String, CodingKey {
        case goal, steps
        case sandboxRoot = "sandbox_root"
    }

    public init(goal: String, sandboxRoot: String, steps: [AgentStepRequest]) {
        self.goal = goal
        self.sandboxRoot = sandboxRoot
        self.steps = steps
    }
}

public struct AgentActionPayload: Codable, Sendable {
    public let taskId: String
    public let approve: Bool

    enum CodingKeys: String, CodingKey {
        case approve
        case taskId = "task_id"
    }

    public init(taskId: String, approve: Bool = true) {
        self.taskId = taskId
        self.approve = approve
    }
}

public struct AgentGoalPayload: Codable, Sendable {
    public let goal: String
    public let sandboxRoot: String

    enum CodingKeys: String, CodingKey {
        case goal
        case sandboxRoot = "sandbox_root"
    }

    public init(goal: String, sandboxRoot: String) {
        self.goal = goal
        self.sandboxRoot = sandboxRoot
    }
}

public struct AskScreenPayload: Codable, Sendable {
    public let question: String
    public let appName: String
    public let frameId: String?
    public let ocrTexts: [String]
    public let axLabels: [String]

    enum CodingKeys: String, CodingKey {
        case question
        case appName = "app_name"
        case frameId = "frame_id"
        case ocrTexts = "ocr_texts"
        case axLabels = "ax_labels"
    }

    public init(question: String, appName: String, frameId: String? = nil, ocrTexts: [String], axLabels: [String] = []) {
        self.question = question
        self.appName = appName
        self.frameId = frameId
        self.ocrTexts = ocrTexts
        self.axLabels = axLabels
    }
}

public enum NativeActionType: String, Codable, Sendable {
    case click
    case doubleClick = "double_click"
    case rightClick = "right_click"
    case typeText = "type_text"
    case pressKey = "press_key"
    case shortcut
    case scroll
    case focusWindow = "focus_window"
    case waitForTransition = "wait_for_transition"
}

public struct NativePoint: Codable, Sendable, Equatable {
    public let x: Double
    public let y: Double
    public let coordinateSpace: CoordinateSpace

    enum CodingKeys: String, CodingKey {
        case x, y
        case coordinateSpace = "coordinate_space"
    }

    public init(x: Double, y: Double, coordinateSpace: CoordinateSpace = .displayPoints) {
        self.x = x
        self.y = y
        self.coordinateSpace = coordinateSpace
    }
}

public struct NativeActionRequest: Codable, Sendable {
    public let actionId: String
    public let actionType: NativeActionType
    public let targetApp: String
    public let targetWindow: String
    public let targetElement: String
    public let coordinates: NativePoint?
    public let inputText: String?
    public let keyCode: Int?
    public let modifiers: [String]
    public let scrollDeltaY: Int?
    public let evidenceId: String
    public let confidence: Double
    public let timestamp: String
    public let requiresApproval: Bool
    public let expectedResult: String

    enum CodingKeys: String, CodingKey {
        case coordinates, modifiers, confidence, timestamp
        case actionId = "action_id"
        case actionType = "action_type"
        case targetApp = "target_app"
        case targetWindow = "target_window"
        case targetElement = "target_element"
        case inputText = "input_text"
        case keyCode = "key_code"
        case scrollDeltaY = "scroll_delta_y"
        case evidenceId = "evidence_id"
        case requiresApproval = "requires_approval"
        case expectedResult = "expected_result"
    }

    public init(
        actionId: String = UUID().uuidString,
        actionType: NativeActionType,
        targetApp: String,
        targetWindow: String = "",
        targetElement: String = "",
        coordinates: NativePoint? = nil,
        inputText: String? = nil,
        keyCode: Int? = nil,
        modifiers: [String] = [],
        scrollDeltaY: Int? = nil,
        evidenceId: String,
        confidence: Double,
        timestamp: String = ISO8601DateFormatter().string(from: Date()),
        requiresApproval: Bool = true,
        expectedResult: String
    ) {
        self.actionId = actionId
        self.actionType = actionType
        self.targetApp = targetApp
        self.targetWindow = targetWindow
        self.targetElement = targetElement
        self.coordinates = coordinates
        self.inputText = inputText
        self.keyCode = keyCode
        self.modifiers = modifiers
        self.scrollDeltaY = scrollDeltaY
        self.evidenceId = evidenceId
        self.confidence = confidence
        self.timestamp = timestamp
        self.requiresApproval = requiresApproval
        self.expectedResult = expectedResult
    }
}

public struct IPCResponse: Codable, Sendable, Equatable {
    public let schemaVersion: String
    public let requestId: String
    public let sessionId: String
    public let status: String
    public let timestamp: String
    public let payload: [String: AnyCodableValue]
    public let error: String?

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case requestId = "request_id"
        case sessionId = "session_id"
        case status
        case timestamp
        case payload
        case error
    }
}
