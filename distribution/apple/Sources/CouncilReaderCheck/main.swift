import Foundation
import CouncilReaderCore

@main
struct CouncilReaderCheck {
    static func main() async {
        do {
            guard CommandLine.arguments.contains("--live") else {
                print("Usage: CouncilReaderCheck --live")
                return
            }
            let service = CouncilService()
            let snapshot = try await service.load()
            var report: [String: Any] = [
                "state": "READ", "endpoint": CouncilService.endpoint.absoluteString,
                "fetched_at": snapshot.board.fetchedAt,
                "axes": snapshot.board.declared, "measured": snapshot.board.measured,
                "model_comparisons": snapshot.board.comparisons.count,
                "separated": snapshot.board.separated, "ties": snapshot.board.tied,
                "untested": snapshot.board.untested, "capsules": snapshot.index.total,
                "batches": snapshot.index.batches.count, "index_as_of": snapshot.index.asOf,
                "signature_verification": "NOT_PERFORMED_BY_READER"
            ]
            if let first = snapshot.index.batches.first {
                let record = try await service.readEvidence(first)
                report["record_url"] = first.recordURL.absoluteString
                report["record_bytes"] = record.utf8.count
                report["record_state"] = "READ"
            }
            let data = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
            print(String(decoding: data, as: UTF8.self))
        } catch {
            FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
            exit(1)
        }
    }
}
