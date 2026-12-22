import Foundation
import CoreFoundation

public enum ReaderError: Error, LocalizedError, Sendable {
    case invalid(String)
    case unavailable(String)
    public var errorDescription: String? {
        switch self {
        case .invalid(let message): return "The response could not be used: \(message)"
        case .unavailable(let message): return message
        }
    }
}

public enum ReaderJSON {
    public static func object(_ data: Data) throws -> [String: Any] {
        guard let object = try JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            throw ReaderError.invalid("expected a JSON object")
        }
        return object
    }

    static func evidenceText(_ data: Data) throws -> String {
        guard let text = String(data: data, encoding: .utf8), Data(text.utf8) == data else {
            throw ReaderError.invalid("the evidence record is not lossless UTF-8")
        }
        _ = try object(data)
        return text
    }

    public static func payload(_ result: Data) throws -> Data {
        let root = try object(result)
        if root["isError"] as? Bool == true {
            throw ReaderError.unavailable("The Council tool returned an error. No measurement was inferred.")
        }
        if let value = root["structuredContent"] as? [String: Any] {
            return try JSONSerialization.data(withJSONObject: value)
        }
        if let content = root["content"] as? [[String: Any]] {
            for item in content where item["type"] as? String == "text" {
                if let text = item["text"] as? String, let data = text.data(using: .utf8),
                   (try? object(data)) != nil { return data }
            }
        }
        throw ReaderError.invalid("the tool returned no structured measurement")
    }

    static func string(_ value: Any?, _ name: String) throws -> String {
        guard let result = value as? String, !result.isEmpty else {
            throw ReaderError.invalid("missing \(name)")
        }
        return result
    }

    static func count(_ value: Any?, _ name: String) throws -> Int {
        guard let number = value as? NSNumber,
              CFGetTypeID(number) != CFBooleanGetTypeID(),
              number.doubleValue.isFinite, number.doubleValue >= 0,
              number.doubleValue.rounded() == number.doubleValue,
              number.doubleValue <= 1_000_000_000 else {
            throw ReaderError.invalid("invalid count for \(name)")
        }
        return number.intValue
    }

    static func date(_ value: Any?, _ name: String) throws -> String {
        let text = try string(value, name)
        let full = ISO8601DateFormatter()
        full.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let ordinary = ISO8601DateFormatter()
        let day = DateFormatter()
        day.locale = Locale(identifier: "en_US_POSIX")
        day.timeZone = TimeZone(secondsFromGMT: 0)
        day.dateFormat = "yyyy-MM-dd"
        day.isLenient = false
        guard full.date(from: text) != nil || ordinary.date(from: text) != nil ||
              (text.count == 10 && day.date(from: text) != nil) else {
            throw ReaderError.invalid("invalid date for \(name)")
        }
        return text
    }

    public static func evidenceURL(_ value: String) throws -> URL {
        guard let url = URL(string: value), url.scheme == "https",
              url.host?.lowercased() == "councilof.ai",
              url.port == nil || url.port == 443,
              url.user == nil, url.password == nil,
              url.path.hasPrefix("/measurement-capsules/"),
              !url.path.contains("..") else {
            throw ReaderError.invalid("evidence link is outside Council's published capsule directory")
        }
        return url
    }
}

public struct AxisRow: Identifiable, Sendable {
    public var id: String { name }
    public let name: String
    public let family: String
    public let kind: String
    public let status: String
    public let separation: String?
    public let evidenceDate: String
    public let datePrecision: String
    public let minimumAge: Bool
    public var isComparison: Bool { kind == "model-comparison" }
}

public struct BoardSnapshot: Sendable {
    public let declared: Int
    public let measured: Int
    public let unmeasured: Int
    public let axes: [AxisRow]
    public let fetchedAt: String
    public let source: String
    public let countExplanation: String
    public var comparisons: [AxisRow] { axes.filter(\.isComparison) }
    public var separated: Int { comparisons.filter { $0.separation == "SEPARATED" }.count }
    public var tied: Int { comparisons.filter { $0.separation == "TIE" }.count }
    public var untested: Int { comparisons.filter { $0.separation == "UNTESTED" }.count }
    public var families: [String] { Array(Set(axes.map(\.family))).sorted() }

    public init(data: Data) throws {
        let root = try ReaderJSON.object(data)
        guard root["state"] as? String == "LIVE", root["reachable"] as? Bool == true else {
            throw ReaderError.unavailable("The board is unavailable. Missing data has not been counted as zero.")
        }
        guard let counts = root["counts"] as? [[String: Any]],
              let asOf = root["as_of"] as? [String: Any],
              let measuredOn = asOf["board_measured_on"] as? [String: Any],
              let stamp = measuredOn["living_stamp"] as? [String: Any],
              let preimage = stamp["preimage"] as? [String: Any],
              let rawAxes = preimage["axes"] as? [[String: Any]],
              let age = root["measurement_age"] as? [String: Any],
              let dates = age["per_axis"] as? [[String: Any]] else {
            throw ReaderError.invalid("the board count, axis or evidence-date contract is incomplete")
        }
        func namedCount(_ name: String) throws -> Int {
            let rows = counts.filter { $0["name"] as? String == name }
            guard rows.count == 1 else { throw ReaderError.invalid("missing or duplicate \(name)") }
            return try ReaderJSON.count(rows[0]["value"], name)
        }
        declared = try namedCount("axis_slots")
        measured = try namedCount("measured")
        unmeasured = try namedCount("unmeasured")
        fetchedAt = try ReaderJSON.date(asOf["fetched_at"], "board retrieval")
        source = try ReaderJSON.string(root["source"], "source")
        guard source == "https://councilof.ai/api/gspc" else { throw ReaderError.invalid("unexpected board source") }
        countExplanation = try ReaderJSON.string(root["count_grammar"], "count explanation")
        var seen = Set<String>()
        axes = try rawAxes.map { raw in
            let name = try ReaderJSON.string(raw["axis"], "axis name")
            guard seen.insert(name).inserted else { throw ReaderError.invalid("duplicate axis \(name)") }
            let kind = try ReaderJSON.string(raw["kind"], "axis kind")
            guard ["model-comparison", "deterministic-facts", "measured-subject"].contains(kind) else {
                throw ReaderError.invalid("unknown axis kind")
            }
            let status = try ReaderJSON.string(raw["status"], "axis status")
            guard ["MEASURED", "UNMEASURED"].contains(status) else { throw ReaderError.invalid("unknown axis measurement state") }
            let separation = raw["separation"] as? String
            if kind == "model-comparison" {
                guard let separation, ["SEPARATED", "TIE", "UNTESTED"].contains(separation) else {
                    throw ReaderError.invalid("missing or unknown model comparison state")
                }
            } else if separation != nil {
                throw ReaderError.invalid("a non-model axis declares a model comparison")
            }
            // The board lists evidence dates for MEASURED axes only (boardMeasurementAge in
            // functions/mcp/_board.ts skips unmeasured slots), so an UNMEASURED axis may have no entry.
            let matching = dates.filter { $0["axis"] as? String == name }
            guard matching.count <= 1 else { throw ReaderError.invalid("duplicate evidence date for \(name)") }
            guard matching.count == 1 || status == "UNMEASURED" else {
                throw ReaderError.invalid("missing evidence date for \(name)")
            }
            let date = matching.first ?? [:]
            let evidenceDate: String
            if let rawDate = date["evidence_date"], !(rawDate is NSNull) {
                evidenceDate = try ReaderJSON.date(rawDate, "evidence date")
            } else {
                guard status == "UNMEASURED" else { throw ReaderError.invalid("measured axis has no evidence date") }
                evidenceDate = "Not recorded"
            }
            return AxisRow(name: name, family: try ReaderJSON.string(raw["family"], "family"),
                kind: kind, status: status, separation: separation, evidenceDate: evidenceDate,
                datePrecision: date["precision"] as? String ?? "UNKNOWN",
                minimumAge: date["age_is_minimum"] as? Bool ?? false)
        }
        guard declared == axes.count,
              measured == axes.filter({ $0.status == "MEASURED" }).count,
              unmeasured == axes.filter({ $0.status == "UNMEASURED" }).count,
              measured + unmeasured == declared else {
            throw ReaderError.invalid("published counts disagree with the axis records")
        }
    }
}

public struct EvidenceBatch: Identifiable, Sendable {
    public var id: String { slug }
    public let slug: String
    public let kind: String
    public let count: Int
    public let states: [(String, Int)]
    public let signedAt: String
    public let reportedSignatureState: String
    public let reportedAnchorState: String
    public let recordURL: URL
}

public struct CapsuleIndex: Sendable {
    public let total: Int
    public let asOf: String
    public let batches: [EvidenceBatch]
    public let reportedIndexSignature: String
    public let reportedIndexAnchor: String

    public init(data: Data) throws {
        let root = try ReaderJSON.object(data)
        guard root["state"] as? String == "PUBLISHED",
              let rawBatches = root["batches"] as? [[String: Any]] else {
            throw ReaderError.unavailable("The published evidence index is unavailable.")
        }
        total = try ReaderJSON.count(root["n_capsules_total"], "capsules")
        let batchCount = try ReaderJSON.count(root["n_batches"], "batches")
        asOf = try ReaderJSON.date(root["as_of"], "index publication")
        var seen = Set<String>()
        batches = try rawBatches.map { raw in
            let slug = try ReaderJSON.string(raw["slug"], "batch slug")
            guard seen.insert(slug).inserted else { throw ReaderError.invalid("duplicate evidence batch") }
            let count = try ReaderJSON.count(raw["n_capsules"], "batch size")
            let states = try (raw["states"] as? [String: Any] ?? [:]).map {
                ($0.key, try ReaderJSON.count($0.value, "batch state"))
            }.sorted { $0.0 < $1.0 }
            guard states.reduce(0, { $0 + $1.1 }) == count else {
                throw ReaderError.invalid("batch states disagree with the batch size")
            }
            return EvidenceBatch(slug: slug, kind: try ReaderJSON.string(raw["kind"], "batch kind"),
                count: count, states: states,
                signedAt: try ReaderJSON.date(raw["signed_at"], "batch signing"),
                reportedSignatureState: raw["signature_state"] as? String ?? "UNKNOWN",
                reportedAnchorState: raw["ots_state"] as? String ?? "UNKNOWN",
                recordURL: try ReaderJSON.evidenceURL(ReaderJSON.string(raw["record_url"], "record URL")))
        }
        guard batches.count == batchCount, batches.reduce(0, { $0 + $1.count }) == total else {
            throw ReaderError.invalid("index totals disagree with the batch inventory")
        }
        reportedIndexSignature = (root["signature"] as? [String: Any])?["state"] as? String ?? "UNKNOWN"
        let anchors = root["anchors"] as? [String: Any]
        reportedIndexAnchor = (anchors?["opentimestamps"] as? [String: Any])?["state"] as? String ?? "UNKNOWN"
    }
}
