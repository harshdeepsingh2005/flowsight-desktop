import Foundation
import Darwin

public enum UnixSocketError: Error, LocalizedError {
    case invalidSocketPath
    case socketCreationFailed(Int32)
    case connectFailed(Int32)
    case writeFailed
    case readFailed
    case emptyResponse

    public var errorDescription: String? {
        switch self {
        case .invalidSocketPath: return "Unix socket path exceeds maximum sun_path length."
        case .socketCreationFailed(let code): return "Failed to create Unix socket (errno \(code))."
        case .connectFailed(let code): return "Failed to connect to local engine socket (errno \(code))."
        case .writeFailed: return "Failed to write IPC request."
        case .readFailed: return "Failed to read IPC response."
        case .emptyResponse: return "Local engine closed connection without a response."
        }
    }
}

public final class UnixSocketClient: Sendable {
    public let socketPath: String

    public init(socketPath: String) {
        self.socketPath = socketPath
    }

    public func send<Payload: Codable & Sendable>(_ envelope: IPCEnvelope<Payload>) throws -> IPCResponse {
        let fd = Darwin.socket(AF_UNIX, SOCK_STREAM, 0)
        guard fd >= 0 else {
            throw UnixSocketError.socketCreationFailed(errno)
        }
        defer { Darwin.close(fd) }

        var timeout = timeval(tv_sec: 10, tv_usec: 0)
        setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, socklen_t(MemoryLayout<timeval>.size))
        setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, socklen_t(MemoryLayout<timeval>.size))

        var addr = sockaddr_un()
        addr.sun_family = sa_family_t(AF_UNIX)
        let pathBytes = socketPath.utf8CString
        let maxLen = MemoryLayout.size(ofValue: addr.sun_path)
        guard pathBytes.count <= maxLen else {
            throw UnixSocketError.invalidSocketPath
        }
        withUnsafeMutableBytes(of: &addr.sun_path) { rawPtr in
            pathBytes.withUnsafeBytes { srcPtr in
                rawPtr.copyMemory(from: srcPtr)
            }
        }

        let connectResult = withUnsafePointer(to: &addr) { ptr in
            ptr.withMemoryRebound(to: sockaddr.self, capacity: 1) { sockPtr in
                Darwin.connect(fd, sockPtr, socklen_t(MemoryLayout<sockaddr_un>.size))
            }
        }
        guard connectResult == 0 else {
            throw UnixSocketError.connectFailed(errno)
        }

        var encoded = try JSONEncoder().encode(envelope)
        encoded.append(0x0A) // newline delimiter

        try encoded.withUnsafeBytes { rawPtr in
            guard let base = rawPtr.baseAddress else { throw UnixSocketError.writeFailed }
            var totalSent = 0
            while totalSent < encoded.count {
                let sent = Darwin.send(fd, base.advanced(by: totalSent), encoded.count - totalSent, 0)
                if sent <= 0 {
                    throw UnixSocketError.writeFailed
                }
                totalSent += sent
            }
        }

        var responseData = Data()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while true {
            let bytesRead = Darwin.recv(fd, &buffer, buffer.count, 0)
            if bytesRead < 0 {
                throw UnixSocketError.readFailed
            }
            if bytesRead == 0 {
                break
            }
            responseData.append(contentsOf: buffer[0..<bytesRead])
            if responseData.contains(0x0A) {
                break
            }
        }

        guard !responseData.isEmpty else {
            throw UnixSocketError.emptyResponse
        }
        if let newlineIndex = responseData.firstIndex(of: 0x0A) {
            responseData = responseData.subdata(in: 0..<newlineIndex)
        }
        return try JSONDecoder().decode(IPCResponse.self, from: responseData)
    }
}
