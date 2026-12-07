import Foundation
import FlowsightCore

func checkEnvelopeRoundTrip() throws {
    let bounds = Bounds(
        x: 0,
        y: 0,
        width: 1440,
        height: 900,
        coordinateSpace: .displayPoints
    )
    let frame = CaptureFramePayload(
        frameId: "frame-123",
        appName: "Finder",
        windowTitle: "Desktop",
        windowId: 10,
        displayId: 1,
        pixelWidth: 2880,
        pixelHeight: 1800,
        displayScale: 2.0,
        bounds: bounds,
        capturedAt: "2026-12-07T14:30:00Z",
        imageFormat: "png",
        imageBase64: nil
    )
    let envelope = IPCEnvelope(
        requestId: "req-1",
        sessionId: "sess-1",
        messageType: .captureFrame,
        timestamp: "2026-12-07T14:30:00Z",
        authToken: "secret-token-0123456789",
        payload: frame
    )

    let data = try JSONEncoder().encode(envelope)
    let decoded = try JSONDecoder().decode(IPCEnvelope<CaptureFramePayload>.self, from: data)

    precondition(decoded.schemaVersion == "1.0", "schemaVersion mismatch")
    precondition(decoded.messageType == .captureFrame, "messageType mismatch")
    precondition(decoded.payload.frameId == "frame-123", "frameId mismatch")
    precondition(decoded.payload.bounds.coordinateSpace == .displayPoints, "coordinateSpace mismatch")
    precondition(decoded.payload.displayScale == 2.0, "displayScale mismatch")
}

func checkLiveSwiftToPythonIPC() throws {
    let env = ProcessInfo.processInfo.environment
    guard let pythonPath = env["FLOWSIGHT_E2E_PYTHON"],
          let engineSrc = env["FLOWSIGHT_E2E_SRC"] else {
        print("FlowsightCoreCheck: skipping live E2E IPC (FLOWSIGHT_E2E_PYTHON/SRC not set)")
        return
    }

    let shortSocket = "/tmp/fs-e2e-\(getpid()).sock"
    let manager = EngineProcessManager(socketPath: shortSocket)
    let t0 = Date()
    try manager.start(pythonExecutable: pythonPath, moduleSearchPath: engineSrc)
    defer { manager.stop() }

    let client = UnixSocketClient(socketPath: shortSocket)
    var pingResp: IPCResponse?
    for _ in 0..<80 {
        if let resp = try? client.send(IPCEnvelope(
            sessionId: manager.sessionId,
            messageType: .ping,
            authToken: manager.authToken,
            payload: [String: String]()
        )) {
            pingResp = resp
            break
        }
        Thread.sleep(forTimeInterval: 0.05)
    }

    guard let resp = pingResp, resp.status == "ok" else {
        preconditionFailure("Failed to ping Python engine over authenticated Unix socket")
    }
    let startupMs = Int(Date().timeIntervalSince(t0) * 1000)
    let rss: Double = {
        if case .double(let v) = resp.payload["rss_mb"] { return v }
        return -1
    }()
    print("FlowsightCoreCheck: live Swift<->Python IPC ok (startup=\(startupMs)ms, engine_rss=\(rss)MiB)")

    // Also test Phase 3 live Agent IPC: agent_plan -> agent_approve -> filesystem verification -> agent_history clear
    let sandboxDir = "/tmp/fs-e2e-sandbox-\(getpid())"
    try FileManager.default.createDirectory(atPath: sandboxDir, withIntermediateDirectories: true)
    defer { try? FileManager.default.removeItem(atPath: sandboxDir) }

    let step = AgentStepRequest(
        description: "Create E2E folder",
        toolName: "create_folder",
        arguments: ["path": "VerifiedFolder"],
        preconditions: "Sandbox exists",
        expectedOutcome: "VerifiedFolder exists"
    )
    let planResp = try client.send(IPCEnvelope(
        sessionId: manager.sessionId,
        messageType: .agentPlan,
        authToken: manager.authToken,
        payload: AgentPlanPayload(goal: "E2E Agent Test", sandboxRoot: sandboxDir, steps: [step])
    ))
    precondition(planResp.status == "ok", "agent_plan failed")
    guard case .string(let taskId) = planResp.payload["task_id"],
          case .string(let planState) = planResp.payload["state"] else {
        preconditionFailure("Missing task_id or state in agent_plan response")
    }
    precondition(planState == "awaiting_approval", "Expected awaiting_approval, got \(planState)")

    let approveResp = try client.send(IPCEnvelope(
        sessionId: manager.sessionId,
        messageType: .agentApprove,
        authToken: manager.authToken,
        payload: AgentActionPayload(taskId: taskId, approve: true)
    ))
    precondition(approveResp.status == "ok", "agent_approve failed")
    guard case .string(let finalState) = approveResp.payload["state"] else {
        preconditionFailure("Missing final state")
    }
    precondition(finalState == "completed", "Expected completed, got \(finalState)")
    precondition(FileManager.default.fileExists(atPath: "\(sandboxDir)/VerifiedFolder"), "VerifiedFolder not created")
    print("FlowsightCoreCheck: live Phase 3 Agent IPC + filesystem verification ok")
}

try checkEnvelopeRoundTrip()
try checkLiveSwiftToPythonIPC()
print("FlowsightCoreCheck: all assertions passed")
