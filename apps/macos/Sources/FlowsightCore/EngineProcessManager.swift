import Foundation
import Security

public final class EngineProcessManager: @unchecked Sendable {
    public let socketPath: String
    public let authToken: String
    public let sessionId: String
    private var process: Process?

    public init(socketPath: String? = nil) {
        let runtimeDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("flowsight-\(getuid())", isDirectory: true)
        try? FileManager.default.createDirectory(
            at: runtimeDir,
            withIntermediateDirectories: true,
            attributes: [.posixPermissions: 0o700]
        )
        self.socketPath = socketPath ?? runtimeDir.appendingPathComponent("engine.sock").path
        self.authToken = Self.generateToken()
        self.sessionId = UUID().uuidString
    }

    public func start(pythonExecutable: String, moduleSearchPath: String) throws {
        if let process, process.isRunning {
            return
        }
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pythonExecutable)
        proc.arguments = ["-m", "flowsight_engine.server", "--socket", socketPath]

        var env = ProcessInfo.processInfo.environment
        env["FLOWSIGHT_IPC_TOKEN"] = authToken
        env["FLOWSIGHT_IPC_SOCKET"] = socketPath
        env["PYTHONPATH"] = moduleSearchPath
        proc.environment = env

        try proc.run()
        self.process = proc
    }

    public func stop() {
        guard let proc = process, proc.isRunning else { return }
        let client = UnixSocketClient(socketPath: socketPath)
        let envelope = IPCEnvelope(
            sessionId: sessionId,
            messageType: .shutdown,
            authToken: authToken,
            payload: [String: String]()
        )
        _ = try? client.send(envelope)
        proc.terminate()
        process = nil
    }

    private static func generateToken() -> String {
        var bytes = [UInt8](repeating: 0, count: 32)
        _ = SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes)
        return Data(bytes).base64EncodedString()
    }
}
