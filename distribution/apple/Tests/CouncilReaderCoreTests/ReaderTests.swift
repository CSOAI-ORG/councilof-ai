import Foundation
import Testing
@testable import CouncilReaderCore

private func encoded(_ object: [String: Any]) throws -> Data {
    try JSONSerialization.data(withJSONObject: object)
}

// Small synthetic fixtures test reader behavior; they are not measurement results.
private func boardFixture() -> [String: Any] {
    [
        "state": "LIVE", "reachable": true,
        "source": "https://councilof.ai/api/gspc",
        "count_grammar": "Fixture only",
        "counts": [
            ["name": "axis_slots", "value": 3],
            ["name": "measured", "value": 2],
            ["name": "unmeasured", "value": 1]
        ],
        "as_of": [
            "fetched_at": "2026-12-20T23:00:00Z",
            "board_measured_on": ["living_stamp": ["preimage": ["axes": [
                ["axis": "one", "family": "gspc", "kind": "model-comparison", "status": "MEASURED", "separation": "TIE"],
                ["axis": "two", "family": "gspc", "kind": "model-comparison", "status": "MEASURED", "separation": "UNTESTED"],
                ["axis": "three", "family": "financial", "kind": "deterministic-facts", "status": "UNMEASURED", "separation": NSNull()]
            ]]]]
        ],
        "measurement_age": ["per_axis": [
            ["axis": "one", "evidence_date": "2026-08-12", "precision": "DAY"],
            ["axis": "two", "evidence_date": "2026-08-19", "precision": "NOT_AFTER", "age_is_minimum": true]
            // No entry for "three": the server's per_axis lists MEASURED axes only.
        ]]
    ]
}

private func indexFixture() -> [String: Any] {
    [
        "state": "PUBLISHED", "n_capsules_total": 3, "n_batches": 1,
        "as_of": "2026-12-16T03:49:17Z",
        "signature": ["state": "VERIFIES"],
        "anchors": ["opentimestamps": ["state": "PENDING_CALENDAR_COMMITMENT"]],
        "batches": [
            ["slug": "example", "kind": "test.fixture", "n_capsules": 3,
             "states": ["MEASURED": 2, "UNCHECKABLE": 1],
             "signed_at": "2026-12-16T03:49:17Z",
             "signature_state": "VERIFIES", "ots_state": "PENDING_CALENDAR_COMMITMENT",
             "record_url": "https://councilof.ai/measurement-capsules/v0.2/example/record.json"]
        ]
    ]
}

@Test func separatesCoverageFromComparisonAndPreservesDates() throws {
    let board = try BoardSnapshot(data: encoded(boardFixture()))
    #expect(board.declared == 3)
    #expect(board.measured == 2)
    #expect(board.unmeasured == 1)
    #expect(board.comparisons.count == 2)
    #expect(board.separated == 0)
    #expect(board.tied == 1)
    #expect(board.untested == 1)
    #expect(board.axes[0].evidenceDate == "2026-08-12")
    #expect(board.axes[1].minimumAge)
    #expect(board.axes[2].evidenceDate == "Not recorded")
}

@Test func rejectsInconsistentCounts() throws {
    var raw = boardFixture()
    raw["counts"] = [
        ["name": "axis_slots", "value": 4],
        ["name": "measured", "value": 2],
        ["name": "unmeasured", "value": 1]
    ]
    #expect(throws: Error.self) { try BoardSnapshot(data: encoded(raw)) }
}

@Test func rejectsMissingDatesForMeasuredAxes() throws {
    var raw = boardFixture()
    raw["measurement_age"] = ["per_axis": [
        ["axis": "one", "evidence_date": NSNull()],
        ["axis": "two", "evidence_date": "2026-08-19"],
        ["axis": "three", "evidence_date": NSNull()]
    ]]
    #expect(throws: Error.self) { try BoardSnapshot(data: encoded(raw)) }
}

@Test func acceptsUnmeasuredAxisWithExplicitNullDate() throws {
    var raw = boardFixture()
    raw["measurement_age"] = ["per_axis": [
        ["axis": "one", "evidence_date": "2026-08-12", "precision": "DAY"],
        ["axis": "two", "evidence_date": "2026-08-19", "precision": "NOT_AFTER", "age_is_minimum": true],
        ["axis": "three", "evidence_date": NSNull(), "precision": "UNKNOWN"]
    ]]
    let board = try BoardSnapshot(data: encoded(raw))
    #expect(board.axes[2].evidenceDate == "Not recorded")
}

@Test func rejectsMeasuredAxisWithNoDateEntry() throws {
    var raw = boardFixture()
    raw["measurement_age"] = ["per_axis": [
        ["axis": "one", "evidence_date": "2026-08-12", "precision": "DAY"]
    ]]
    #expect(throws: Error.self) { try BoardSnapshot(data: encoded(raw)) }
}

@Test func rejectsDuplicateDateEntries() throws {
    var raw = boardFixture()
    raw["measurement_age"] = ["per_axis": [
        ["axis": "one", "evidence_date": "2026-08-12", "precision": "DAY"],
        ["axis": "one", "evidence_date": "2026-08-13", "precision": "DAY"],
        ["axis": "two", "evidence_date": "2026-08-19", "precision": "NOT_AFTER", "age_is_minimum": true]
    ]]
    #expect(throws: Error.self) { try BoardSnapshot(data: encoded(raw)) }
}

@Test func unavailableIsNeverZeroMeasurements() throws {
    var raw = boardFixture()
    raw["state"] = "UNREACHABLE"
    raw["reachable"] = false
    #expect(throws: Error.self) { try BoardSnapshot(data: encoded(raw)) }
}

@Test func rejectsMissingComparisonState() throws {
    var raw = boardFixture()
    var asOf = raw["as_of"] as! [String: Any]
    var measured = asOf["board_measured_on"] as! [String: Any]
    var stamp = measured["living_stamp"] as! [String: Any]
    var preimage = stamp["preimage"] as! [String: Any]
    var axes = preimage["axes"] as! [[String: Any]]
    axes[0]["separation"] = NSNull()
    preimage["axes"] = axes
    stamp["preimage"] = preimage
    measured["living_stamp"] = stamp
    asOf["board_measured_on"] = measured
    raw["as_of"] = asOf
    #expect(throws: Error.self) { try BoardSnapshot(data: encoded(raw)) }
}

@Test func rejectsBooleanOrNegativeCounts() throws {
    #expect(throws: Error.self) { try ReaderJSON.count(true, "test") }
    #expect(throws: Error.self) { try ReaderJSON.count(-1, "test") }
    #expect(throws: Error.self) { try ReaderJSON.count(1.5, "test") }
}

@Test func readsStructuredAndTextToolResults() throws {
    let body = boardFixture()
    let structured = try ReaderJSON.payload(encoded(["structuredContent": body]))
    #expect(try BoardSnapshot(data: structured).declared == 3)
    let text = String(decoding: try encoded(body), as: UTF8.self)
    let fallback = try ReaderJSON.payload(encoded(["content": [["type": "text", "text": text]]]))
    #expect(try BoardSnapshot(data: fallback).declared == 3)
    #expect(throws: Error.self) {
        try ReaderJSON.payload(encoded(["isError": true, "structuredContent": body]))
    }
}

@Test func retainsPendingTimestampAndDoesNotPromoteIt() throws {
    let index = try CapsuleIndex(data: encoded(indexFixture()))
    #expect(index.total == 3)
    #expect(index.reportedIndexAnchor == "PENDING_CALENDAR_COMMITMENT")
    #expect(index.batches.first?.reportedAnchorState == "PENDING_CALENDAR_COMMITMENT")
}

@Test func rejectsIndexCountDrift() throws {
    var raw = indexFixture()
    raw["n_capsules_total"] = 4
    #expect(throws: Error.self) { try CapsuleIndex(data: encoded(raw)) }
}

@Test func evidenceLinksStayWithinPublishedCouncilDirectory() throws {
    #expect(try ReaderJSON.evidenceURL("https://councilof.ai/measurement-capsules/v0.2/a/record.json").host == "councilof.ai")
    for bad in ["http://councilof.ai/measurement-capsules/a", "https://example.com/measurement-capsules/a",
                "https://councilof.ai/api/pay", "https://name:pass@councilof.ai/measurement-capsules/a"] {
        #expect(throws: Error.self) { try ReaderJSON.evidenceURL(bad) }
    }
}

@Test func preservesOriginalEvidenceBytes() throws {
    let original = " \r\n{\n  \"z\": 18446744073709551617,\n\t\"unicode\": \"雪😀e\u{301}\", \"a\": 1e+06\n}\t\n"
    let received = Data(original.utf8)
    let text = try ReaderJSON.evidenceText(received)
    #expect(Data(text.utf8) == received)
    #expect(text.utf8.count == received.count)
}

@Test func rejectsInvalidEvidenceEncodingOrJSON() throws {
    let invalidUTF8 = Data([0x7b, 0x22, 0x61, 0x22, 0x3a, 0x22, 0xc3, 0x28, 0x22, 0x7d])
    #expect(throws: Error.self) { try ReaderJSON.evidenceText(invalidUTF8) }
    #expect(throws: Error.self) { try ReaderJSON.evidenceText(Data("{broken".utf8)) }
    #expect(throws: Error.self) { try ReaderJSON.evidenceText(Data("[]".utf8)) }
}
