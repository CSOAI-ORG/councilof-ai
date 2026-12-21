import Foundation
import MCP

public struct CouncilSnapshot: Sendable {
    public let board: BoardSnapshot
    public let index: CapsuleIndex
    public let loadedAt: Date
}

private final class EvidenceRedirects: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
    func urlSession(_ session: URLSession, task: URLSessionTask,
        willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest,
        completionHandler: @escaping (URLRequest?) -> Void) {
        guard let url = request.url, (try? ReaderJSON.evidenceURL(url.absoluteString)) != nil else {
            completionHandler(nil)
            return
        }
        completionHandler(request)
    }
}

public actor CouncilService {
    public static let endpoint = URL(string: "https://councilof.ai/mcp/free")!

    public init() {}

    public func readEvidence(_ batch: EvidenceBatch) async throws -> String {
        let url = try ReaderJSON.evidenceURL(batch.recordURL.absoluteString)
        var request = URLRequest(url: url, timeoutInterval: 20)
        request.setValue("CouncilReader/0.1 (+https://councilof.ai)", forHTTPHeaderField: "User-Agent")
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest = 20
        configuration.timeoutIntervalForResource = 30
        configuration.httpCookieStorage = nil
        let session = URLSession(configuration: configuration, delegate: EvidenceRedirects(), delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        let (bytes, response) = try await session.bytes(for: request)
        guard let http = response as? HTTPURLResponse, http.statusCode == 200,
              let finalURL = http.url,
              (try? ReaderJSON.evidenceURL(finalURL.absoluteString)) != nil else {
            throw ReaderError.unavailable("The original evidence record could not be read.")
        }
        var data = Data()
        for try await byte in bytes {
            guard data.count < 2 << 20 else { throw ReaderError.invalid("evidence record exceeds the 2 MiB reader limit") }
            data.append(byte)
        }
        let object = try ReaderJSON.object(data)
        let pretty = try JSONSerialization.data(withJSONObject: object, options: [.prettyPrinted, .sortedKeys])
        return String(decoding: pretty, as: UTF8.self)
    }

    public func load() async throws -> CouncilSnapshot {
        let session = URLSessionConfiguration.ephemeral
        session.timeoutIntervalForRequest = 20
        session.timeoutIntervalForResource = 30
        session.httpMaximumConnectionsPerHost = 8
        session.httpCookieStorage = nil
        let transport = HTTPClientTransport(
            endpoint: Self.endpoint, configuration: session,
            maximumMessageLength: 2 << 20, opensStandaloneStream: false,
            requestModifier: { request in
                request.setValue("CouncilReader/0.1 (+https://councilof.ai)", forHTTPHeaderField: "User-Agent")
            })
        let config = Client.Configuration(
            isStrict: true, protocolMode: .handshake,
            multiRoundTrip: .init(isEnabled: false),
            connectTimeout: .seconds(25),
            requestTimeout: .init(.seconds(30)))
        let client = Client(name: "CouncilReader", version: "0.1.0", configuration: config)
        do {
            try await client.connect(transport: transport)
            // The allowlist is fixed. No payment, write, sampling or elicitation tool can be requested.
            let boardResult = try await client.callTool(name: "board_totals", arguments: ["detail": "full"])
            let boardData = try ReaderJSON.payload(JSONEncoder().encode(boardResult))
            let board = try BoardSnapshot(data: boardData)
            let indexResult = try await client.callTool(name: "measurement_index", arguments: [:])
            let indexData = try ReaderJSON.payload(JSONEncoder().encode(indexResult))
            let index = try CapsuleIndex(data: indexData)
            await client.disconnect()
            return CouncilSnapshot(board: board, index: index, loadedAt: Date())
        } catch {
            await client.disconnect()
            throw error
        }
    }
}
