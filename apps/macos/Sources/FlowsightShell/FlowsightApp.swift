import OSLog
import SwiftUI
import FlowsightCore

private let appLog = Logger(subsystem: "com.flowsight.desktop", category: "app")

public enum AssistantState: String {
    case idle = "Idle"
    case capturing = "Capturing"
    case guiding = "Guiding"
    case awaitingApproval = "Awaiting Approval"
    case executing = "Executing"
    case awaitingPermission = "Awaiting Permission"
    case error = "Error"
}

public enum OperatingMode: String, CaseIterable, Identifiable {
    case companion = "Companion"
    case guided = "Guided"
    case agent = "Agent"
    public var id: String { rawValue }
}

public struct PendingApproval: Equatable {
    public let taskId: String
    public let description: String
    public let toolName: String
    public let risk: String
    public let expectedOutcome: String
}

@MainActor
final class FlowsightViewModel: ObservableObject {
    @Published var state: AssistantState = .idle
    @Published var mode: OperatingMode = .companion
    @Published var queryText: String = ""
    @Published var statusMessage: String = "Ready (local-first)"
    @Published var lastMetrics: String = "No frames captured yet."
    @Published var hasScreenPermission: Bool = ScreenCaptureService.hasPermission()
    @Published var hasAXPermission: Bool = AccessibilityService.isTrusted()
    @Published var guidedSteps: [String] = []
    @Published var ambiguousLabels: [String] = []
    @Published var pendingApproval: PendingApproval?
    @Published var sandboxPath: String = "/tmp/flowsight-sandbox"
    @Published var answerText: String = ""
    @Published var answerMeta: String = ""
    @Published var observedContext: String = "No screen captured yet"
    @Published var modelStatus: String = "Local-only (Ollama/Offline)"
    @Published var taskProgress: String = ""

    private let engineManager = EngineProcessManager()
    private let overlay = HighlightOverlayController()
    private var engineStarted = false

    func refreshPermission() {
        Task { @MainActor in
            await refreshPermissionAsync()
        }
    }

    func refreshPermissionAsync() async {
        // Yield to ensure any @Published update runs outside SwiftUI's view update pass
        await Task.yield()
        let granted = await ScreenCaptureService.probePermissionLive()
        let axTrusted = AccessibilityService.isTrusted()
        hasScreenPermission = granted
        hasAXPermission = axTrusted
        appLog.info("Permission check: screen=\(granted, privacy: .public) ax=\(axTrusted, privacy: .public)")
        if !granted {
            state = .awaitingPermission
            statusMessage = "Screen Recording permission required."
        } else if state == .awaitingPermission {
            state = .idle
            statusMessage = "Permission granted."
        }
    }

    func requestPermission() {
        _ = ScreenCaptureService.requestPermission()
        refreshPermission()
    }

    private func resolveEnginePaths() -> (python: String, engineSrc: String) {
        let env = ProcessInfo.processInfo.environment
        let fm = FileManager.default

        let bundleProjectRoot = Bundle.main.bundleURL
            .deletingLastPathComponent()
            .deletingLastPathComponent()
        let cwdRoot = URL(fileURLWithPath: fm.currentDirectoryPath)
        let projectRoot = fm.fileExists(atPath: bundleProjectRoot.appendingPathComponent("engine/src").path)
            ? bundleProjectRoot
            : cwdRoot

        let pythonCandidates = [
            env["FLOWSIGHT_PYTHON"],
            "/tmp/flowsight-venv/bin/python",
            projectRoot.appendingPathComponent("engine/.venv/bin/python").path,
        ].compactMap { $0 }

        let pythonPath = pythonCandidates.first(where: { fm.isExecutableFile(atPath: $0) })
            ?? "/tmp/flowsight-venv/bin/python"

        let modulePath = env["FLOWSIGHT_ENGINE_SRC"]
            ?? projectRoot.appendingPathComponent("engine/src").path

        return (pythonPath, modulePath)
    }

    func startEngineIfNeeded() {
        guard !engineStarted else { return }
        let paths = resolveEnginePaths()
        do {
            try engineManager.start(pythonExecutable: paths.python, moduleSearchPath: paths.engineSrc)
            engineStarted = true
            appLog.info("Started Python engine on socket \(self.engineManager.socketPath, privacy: .public)")
            Thread.sleep(forTimeInterval: 0.4)
        } catch {
            state = .error
            statusMessage = "Engine launch failed: \(error.localizedDescription)"
            appLog.error("Engine launch failed: \(error.localizedDescription, privacy: .public)")
        }
    }

    func pingEngine() {
        startEngineIfNeeded()
        let client = UnixSocketClient(socketPath: engineManager.socketPath)
        let env = IPCEnvelope(
            sessionId: engineManager.sessionId,
            messageType: .ping,
            authToken: engineManager.authToken,
            payload: [String: String]()
        )
        do {
            let resp = try client.send(env)
            if resp.status == "ok" {
                state = .idle
                statusMessage = "Engine connected (authenticated IPC)."
                if case .double(let rss) = resp.payload["rss_mb"] {
                    lastMetrics = "Engine RSS: \(rss) MiB"
                }
            } else {
                state = .error
                statusMessage = "Engine error: \(resp.error ?? "unknown")"
            }
        } catch {
            state = .error
            statusMessage = error.localizedDescription
        }
    }

    func captureAndSend() async {
        refreshPermission()
        guard hasScreenPermission else { return }

        state = .capturing
        statusMessage = "Capturing display..."
        startEngineIfNeeded()

        do {
            let captured = try await ScreenCaptureService.captureMainDisplay()
            let frame = captured.payload
            observedContext = "\(frame.appName)\(frame.windowTitle.isEmpty ? "" : " — \(frame.windowTitle)")"
            let client = UnixSocketClient(socketPath: engineManager.socketPath)
            let env = IPCEnvelope(
                sessionId: engineManager.sessionId,
                messageType: .captureFrame,
                authToken: engineManager.authToken,
                payload: frame
            )
            let resp = try client.send(env)
            if resp.status == "ok" {
                state = .idle
                statusMessage = "Captured \(frame.appName) (\(frame.pixelWidth)x\(frame.pixelHeight))."
                if case .double(let rss) = resp.payload["rss_mb"] {
                    lastMetrics = "Frame \(frame.frameId.prefix(8)) | Engine RSS: \(rss) MiB"
                }
            } else {
                state = .error
                statusMessage = "Engine rejected frame: \(resp.error ?? "unknown")"
            }
        } catch {
            state = .error
            statusMessage = error.localizedDescription
        }
    }

    func findAndHighlight() async {
        let query = queryText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !query.isEmpty else {
            statusMessage = "Enter a UI element or text to locate."
            return
        }
        hasAXPermission = AccessibilityService.isTrusted()

        state = .capturing
        ambiguousLabels = []
        statusMessage = "Capturing + running OCR & AX grounding..."
        startEngineIfNeeded()

        do {
            let captured = try await ScreenCaptureService.captureMainDisplay()
            let frame = captured.payload
            let ocrBoxes = VisionOCRService.recognizeText(
                in: captured.cgImage,
                frameId: frame.frameId,
                timestamp: frame.capturedAt
            )
            let axElements = AccessibilityService.frontmostElements()

            let payload = GroundTargetPayload(
                query: query,
                frameId: frame.frameId,
                appName: frame.appName,
                displayScale: frame.displayScale,
                displayOriginX: Double(captured.displayOrigin.x),
                displayOriginY: Double(captured.displayOrigin.y),
                capturedAt: frame.capturedAt,
                maxAgeSeconds: 15.0,
                ocrBoxes: ocrBoxes,
                axElements: axElements
            )
            let client = UnixSocketClient(socketPath: engineManager.socketPath)
            let resp = try client.send(
                IPCEnvelope(
                    sessionId: engineManager.sessionId,
                    messageType: .groundTarget,
                    authToken: engineManager.authToken,
                    payload: payload
                )
            )
            guard resp.status == "ok" else {
                state = .error
                statusMessage = "Grounding error: \(resp.error ?? "unknown")"
                return
            }

            let groundingStatus: String = {
                if case .string(let s) = resp.payload["status"] { return s }
                return "abstained"
            }()

            if groundingStatus == "clear",
               case .object(let selected) = resp.payload["selected"],
               case .object(let b) = selected["bounds"],
               case .double(let x) = b["x"],
               case .double(let y) = b["y"],
               case .double(let w) = b["width"],
               case .double(let h) = b["height"] {
                let label: String = {
                    if case .string(let l) = selected["label"] { return l }
                    return query
                }()
                let conf: Double = {
                    if case .double(let c) = selected["confidence"] { return c }
                    return 0.0
                }()
                overlay.show(
                    bounds: Bounds(x: x, y: y, width: w, height: h, coordinateSpace: .displayPoints),
                    label: "\(label) (\(Int(conf * 100))%)"
                )
                state = .idle
                statusMessage = "Highlighted '\(label)' (\(Int(conf * 100))% confidence)."
                lastMetrics = "OCR: \(ocrBoxes.count) boxes | AX: \(axElements.count) elements"
                appLog.info("Grounding clear: ocr=\(ocrBoxes.count, privacy: .public) ax=\(axElements.count, privacy: .public) conf=\(conf, privacy: .public)")
            } else if groundingStatus == "ambiguous" {
                overlay.clear()
                if case .array(let cands) = resp.payload["candidates"] {
                    ambiguousLabels = cands.compactMap { item in
                        if case .object(let obj) = item, case .string(let lbl) = obj["label"] {
                            return lbl
                        }
                        return nil
                    }
                }
                state = .idle
                statusMessage = "Ambiguous match — please clarify which target you meant."
                lastMetrics = "OCR: \(ocrBoxes.count) boxes | AX: \(axElements.count) elements"
                appLog.info("Grounding ambiguous: candidates=\(self.ambiguousLabels.count, privacy: .public) ocr=\(ocrBoxes.count, privacy: .public) ax=\(axElements.count, privacy: .public)")
            } else {
                overlay.clear()
                state = .idle
                if case .string(let reason) = resp.payload["reason"] {
                    statusMessage = reason
                } else {
                    statusMessage = "Abstained: no confident match."
                }
                lastMetrics = "OCR: \(ocrBoxes.count) boxes | AX: \(axElements.count) elements"
                appLog.info("Grounding \(groundingStatus, privacy: .public): ocr=\(ocrBoxes.count, privacy: .public) ax=\(axElements.count, privacy: .public)")
            }
        } catch {
            state = .error
            statusMessage = error.localizedDescription
        }
    }

    func planGuidance() async {
        let goal = queryText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !goal.isEmpty else {
            statusMessage = "Enter a goal for Guided mode."
            return
        }
        hasAXPermission = AccessibilityService.isTrusted()

        state = .guiding
        statusMessage = "Planning guided steps..."
        startEngineIfNeeded()

        do {
            let captured = try await ScreenCaptureService.captureMainDisplay()
            let frame = captured.payload
            let ocrBoxes = VisionOCRService.recognizeText(
                in: captured.cgImage,
                frameId: frame.frameId,
                timestamp: frame.capturedAt
            )
            let axElements = AccessibilityService.frontmostElements()

            let payload = PlanGuidancePayload(
                goal: goal,
                appName: frame.appName,
                ocrBoxes: ocrBoxes,
                axElements: axElements
            )
            let client = UnixSocketClient(socketPath: engineManager.socketPath)
            let resp = try client.send(
                IPCEnvelope(
                    sessionId: engineManager.sessionId,
                    messageType: .planGuidance,
                    authToken: engineManager.authToken,
                    payload: payload
                )
            )
            if resp.status == "ok", case .array(let rawSteps) = resp.payload["steps"] {
                guidedSteps = rawSteps.compactMap { item in
                    if case .object(let obj) = item,
                       case .int(let num) = obj["step_number"],
                       case .string(let instr) = obj["instruction"] {
                        return "\(num). \(instr)"
                    }
                    return nil
                }
                state = .idle
                statusMessage = "Generated \(guidedSteps.count) guided steps."
            } else {
                state = .error
                statusMessage = "Guidance error: \(resp.error ?? "unknown")"
            }
        } catch {
            state = .error
            statusMessage = error.localizedDescription
        }
    }

    func clearOverlay() {
        overlay.clear()
        statusMessage = "Overlay cleared."
    }

    func askScreen() async {
        let question = queryText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !question.isEmpty else {
            statusMessage = "Enter a question about your screen."
            return
        }
        hasAXPermission = AccessibilityService.isTrusted()

        state = .capturing
        answerText = ""
        answerMeta = ""
        statusMessage = "Capturing + analyzing screen text..."
        startEngineIfNeeded()

        do {
            let captured = try await ScreenCaptureService.captureMainDisplay()
            let frame = captured.payload
            observedContext = "\(frame.appName)\(frame.windowTitle.isEmpty ? "" : " — \(frame.windowTitle)")"
            let client = UnixSocketClient(socketPath: engineManager.socketPath)

            // 1. Send real screenshot frame to transient in-memory FrameStore
            let capResp = try client.send(
                IPCEnvelope(
                    sessionId: engineManager.sessionId,
                    messageType: .captureFrame,
                    authToken: engineManager.authToken,
                    payload: frame
                )
            )
            guard capResp.status == "ok" else {
                state = .error
                statusMessage = "Frame capture rejected: \(capResp.error ?? "unknown")"
                return
            }

            // 2. Extract OCR + AX and invoke ask_screen referencing frame_id
            let ocrBoxes = VisionOCRService.recognizeText(
                in: captured.cgImage,
                frameId: frame.frameId,
                timestamp: frame.capturedAt
            )
            let axElements = AccessibilityService.frontmostElements()
            let payload = AskScreenPayload(
                question: question,
                appName: frame.appName,
                frameId: frame.frameId,
                ocrTexts: ocrBoxes.map(\.text),
                axLabels: axElements.map(\.title).filter { !$0.isEmpty }
            )
            let resp = try client.send(
                IPCEnvelope(
                    sessionId: engineManager.sessionId,
                    messageType: .askScreen,
                    authToken: engineManager.authToken,
                    payload: payload
                )
            )
            if resp.status == "ok" {
                if case .string(let ans) = resp.payload["answer"] {
                    answerText = ans
                }
                let provider: String = {
                    if case .string(let p) = resp.payload["provider"] { return p }
                    return "local"
                }()
                let modeStr: String = {
                    if case .string(let m) = resp.payload["grounding_mode"] { return m }
                    return "ocr_grounded"
                }()
                let analyzed: Bool = {
                    if case .bool(let a) = resp.payload["image_analyzed"] { return a }
                    return false
                }()
                let uncertain: Bool = {
                    if case .bool(let u) = resp.payload["uncertain"] { return u }
                    return false
                }()
                answerMeta = "Mode: \(modeStr) | Image Analyzed: \(analyzed ? "Yes" : "No") | Provider: \(provider) | Uncertain: \(uncertain ? "Yes" : "No")"
                modelStatus = analyzed ? "Local VLM (image analyzed)" : "Local Offline OCR/AX fallback"
                state = .idle
                statusMessage = "Answered from \(frame.appName) (\(ocrBoxes.count) OCR, \(axElements.count) AX)."
                lastMetrics = "OCR: \(ocrBoxes.count) | AX: \(axElements.count)"
                appLog.info("AskScreen ok: mode=\(modeStr, privacy: .public) image_analyzed=\(analyzed, privacy: .public) ocr=\(ocrBoxes.count, privacy: .public)")
            } else {
                state = .error
                statusMessage = "AskScreen error: \(resp.error ?? "unknown")"
            }
        } catch {
            state = .error
            statusMessage = error.localizedDescription
        }
    }

    func startAgentTask() {
        let goal = queryText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !goal.isEmpty else {
            statusMessage = "Enter a sandbox task (e.g., 'organize files', 'create folder Docs', 'rename a.txt to b.txt')."
            return
        }
        startEngineIfNeeded()
        try? FileManager.default.createDirectory(atPath: sandboxPath, withIntermediateDirectories: true)

        let payload = AgentGoalPayload(goal: goal, sandboxRoot: sandboxPath)
        let client = UnixSocketClient(socketPath: engineManager.socketPath)
        do {
            let resp = try client.send(
                IPCEnvelope(
                    sessionId: engineManager.sessionId,
                    messageType: .agentPlanGoal,
                    authToken: engineManager.authToken,
                    payload: payload
                )
            )
            applyAgentResponse(resp)
        } catch {
            state = .error
            statusMessage = error.localizedDescription
        }
    }

    func respondToApproval(approve: Bool) {
        guard let pending = pendingApproval else { return }
        startEngineIfNeeded()
        let client = UnixSocketClient(socketPath: engineManager.socketPath)
        do {
            let resp = try client.send(
                IPCEnvelope(
                    sessionId: engineManager.sessionId,
                    messageType: approve ? .agentApprove : .agentCancel,
                    authToken: engineManager.authToken,
                    payload: AgentActionPayload(taskId: pending.taskId, approve: approve)
                )
            )
            applyAgentResponse(resp)
        } catch {
            state = .error
            statusMessage = error.localizedDescription
        }
    }

    private func applyAgentResponse(_ resp: IPCResponse) {
        guard resp.status == "ok" else {
            state = .error
            statusMessage = "Agent error: \(resp.error ?? "unknown")"
            return
        }
        let agentState: String = {
            if case .string(let s) = resp.payload["state"] { return s }
            return "unknown"
        }()
        let taskId: String = {
            if case .string(let t) = resp.payload["task_id"] { return t }
            return ""
        }()

        if agentState == "awaiting_approval",
           case .object(let step) = resp.payload["current_step"],
           case .string(let desc) = step["description"],
           case .string(let tool) = step["tool_name"],
           case .string(let risk) = step["risk"],
           case .string(let expected) = step["expected_outcome"] {
            pendingApproval = PendingApproval(
                taskId: taskId,
                description: desc,
                toolName: tool,
                risk: risk,
                expectedOutcome: expected
            )
            state = .awaitingApproval
            statusMessage = "Approval required before executing '\(tool)'."
            appLog.info("Agent awaiting approval: tool=\(tool, privacy: .public) risk=\(risk, privacy: .public)")
        } else {
            pendingApproval = nil
            state = agentState == "failed" ? .error : .idle
            if case .array(let vers) = resp.payload["verifications"],
               case .object(let last)? = vers.last,
               case .string(let vStatus) = last["status"],
               case .string(let summary) = last["evidence_summary"] {
                statusMessage = "Agent \(agentState) (verified: \(vStatus) — \(summary))"
            } else {
                statusMessage = "Agent \(agentState)."
            }
            appLog.info("Agent state=\(agentState, privacy: .public)")
        }
    }

    func shutdown() {
        overlay.clear()
        engineManager.stop()
    }
}

struct FlowsightControlsView: View {
    @ObservedObject var vm: FlowsightViewModel

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Circle()
                    .fill(vm.state == .error ? .red : (vm.state == .capturing ? .orange : (vm.state == .awaitingPermission ? .yellow : .green)))
                    .frame(width: 9, height: 9)
                Text("FLOWSIGHT — \(vm.state.rawValue)")
                    .font(.headline)
                Spacer()
                Picker("", selection: $vm.mode) {
                    ForEach(OperatingMode.allCases) { m in
                        Text(m.rawValue).tag(m)
                    }
                }
                .pickerStyle(.segmented)
                .frame(width: 210)
            }

            TextField(vm.mode == .agent ? "e.g. organize files, create folder Docs, rename a.txt to b.txt" : "Ask about screen or locate UI element...", text: $vm.queryText)
                .textFieldStyle(.roundedBorder)

            Text(vm.statusMessage)
                .font(.subheadline)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)

            Text("\(vm.lastMetrics) | Screen: \(vm.hasScreenPermission ? "On" : "Off") | AX: \(vm.hasAXPermission ? "Trusted" : "Off")")
                .font(.caption)
                .foregroundStyle(.secondary)

            Text("Observed: \(vm.observedContext) | Model: \(vm.modelStatus)")
                .font(.caption2)
                .foregroundStyle(.secondary)

            if !vm.answerText.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    Text(vm.answerText)
                        .font(.caption)
                        .fixedSize(horizontal: false, vertical: true)
                    Text(vm.answerMeta)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                }
                .padding(8)
                .background(Color.blue.opacity(0.10))
                .cornerRadius(6)
            }

            if let pending = vm.pendingApproval {
                VStack(alignment: .leading, spacing: 6) {
                    Text("Approval Required (\(pending.risk.uppercased()))")
                        .font(.caption.bold())
                        .foregroundStyle(.orange)
                    Text(pending.description)
                        .font(.caption)
                    Text("Tool: \(pending.toolName) | Expected: \(pending.expectedOutcome)")
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                    HStack(spacing: 8) {
                        Button("Approve & Execute") {
                            vm.respondToApproval(approve: true)
                        }
                        .buttonStyle(.borderedProminent)
                        Button("Cancel Task") {
                            vm.respondToApproval(approve: false)
                        }
                    }
                }
                .padding(8)
                .background(Color.orange.opacity(0.12))
                .cornerRadius(6)
            }

            if !vm.ambiguousLabels.isEmpty {
                Text("Candidates: \(vm.ambiguousLabels.joined(separator: ", "))")
                    .font(.caption)
                    .foregroundStyle(.orange)
            }

            if !vm.guidedSteps.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(vm.guidedSteps, id: \.self) { step in
                        Text(step)
                            .font(.caption)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(8)
                .background(Color.secondary.opacity(0.1))
                .cornerRadius(6)
            }

            Divider()

            if !vm.hasScreenPermission {
                Button("Grant Screen Recording Permission") {
                    vm.requestPermission()
                }
                .buttonStyle(.borderedProminent)
            }

            HStack(spacing: 8) {
                if vm.mode == .companion {
                    Button("Ask Screen") {
                        Task { await vm.askScreen() }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(!vm.hasScreenPermission || vm.state == .capturing)

                    Button("Highlight") {
                        Task { await vm.findAndHighlight() }
                    }
                    .disabled(!vm.hasScreenPermission || vm.state == .capturing)
                } else {
                    Button(vm.mode == .agent ? "Plan Agent Task" : "Guide Me") {
                        if vm.mode == .agent {
                            vm.startAgentTask()
                        } else {
                            Task { await vm.planGuidance() }
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled((vm.mode != .agent && !vm.hasScreenPermission) || vm.state == .capturing)
                }

                Button("Clear") {
                    vm.clearOverlay()
                }

                Button("Ping") {
                    vm.pingEngine()
                }
            }

            Divider()

            HStack {
                Button("Refresh Permission") {
                    vm.refreshPermission()
                }
                .buttonStyle(.borderless)
                Spacer()
                Button("Quit") {
                    vm.shutdown()
                    NSApplication.shared.terminate(nil)
                }
                .buttonStyle(.borderless)
            }
        }
        .padding(16)
        .frame(width: 380)
        .task {
            await vm.refreshPermissionAsync()
        }
    }
}

@main
struct FlowsightApp: App {
    @StateObject private var vm = FlowsightViewModel()
    @Environment(\.openWindow) private var openWindow

    var body: some Scene {
        Window("FLOWSIGHT", id: "main") {
            FlowsightControlsView(vm: vm)
        }
        .windowResizability(.contentSize)

        MenuBarExtra("FLOWSIGHT", systemImage: vm.state == .capturing ? "eye.fill" : "eye") {
            FlowsightControlsView(vm: vm)
            Divider()
            Button("Show Floating Window") {
                openWindow(id: "main")
                NSApplication.shared.activate(ignoringOtherApps: true)
            }
        }
        .menuBarExtraStyle(.window)
    }
}
