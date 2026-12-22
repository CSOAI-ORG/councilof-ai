import SwiftUI
import CouncilReaderCore

@MainActor
final class ReaderModel: ObservableObject {
    @Published var snapshot: CouncilSnapshot?
    @Published var isLoading = false
    @Published var error: String?
    @Published var selectedBatch: String?
    @Published var record: String?
    @Published var recordError: String?
    @Published var readingRecord = false
    private let service = CouncilService()
    private var revision = UUID()

    func refresh() async {
        guard !isLoading else { return }
        isLoading = true
        revision = UUID()
        error = nil
        defer { isLoading = false }
        do {
            snapshot = try await service.load()
            selectedBatch = snapshot?.index.batches.first?.slug
            record = nil
            recordError = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    func readRecord(_ batch: EvidenceBatch) async {
        guard !readingRecord, !isLoading else { return }
        readingRecord = true
        let requestedRevision = revision
        record = nil
        recordError = nil
        defer { readingRecord = false }
        do {
            let value = try await service.readEvidence(batch)
            if requestedRevision == revision && selectedBatch == batch.slug { record = value }
        } catch {
            if requestedRevision == revision && selectedBatch == batch.slug { recordError = error.localizedDescription }
        }
    }
}

@main
struct CouncilReaderApp: App {
    @StateObject private var model = ReaderModel()

    var body: some Scene {
        WindowGroup("Council Reader") {
            ReaderView(model: model)
                .frame(minWidth: 940, minHeight: 660)
                .task { await model.refresh() }
        }
        .defaultSize(width: 1160, height: 780)
        .commands {
            CommandGroup(after: .newItem) {
                Button("Refresh Council records") { Task { await model.refresh() } }
                    .keyboardShortcut("r")
                    .disabled(model.isLoading)
            }
        }
    }
}

struct ReaderView: View {
    @ObservedObject var model: ReaderModel
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(alignment: .center) {
                Image(systemName: "chart.bar.doc.horizontal").font(.system(size: 32)).foregroundStyle(.teal)
                VStack(alignment: .leading, spacing: 4) {
                    Text("Council Reader").font(.largeTitle.bold())
                    Text("Dated measurements and published evidence").foregroundStyle(.secondary)
                }
                Spacer()
                if model.isLoading { ProgressView().controlSize(.small) }
                Button { Task { await model.refresh() } } label: {
                    Label("Refresh", systemImage: "arrow.clockwise")
                }.disabled(model.isLoading)
                Link(destination: URL(string: "https://councilof.ai")!) {
                    Label("Open Council", systemImage: "arrow.up.right.square")
                }
            }
            if let error = model.error {
                VStack(alignment: .leading, spacing: 5) {
                    Label("Refresh failed", systemImage: "exclamationmark.triangle").font(.headline)
                    Text(error).textSelection(.enabled)
                    if model.snapshot != nil {
                        Text("The previous successful read remains below. It has not been refreshed.").font(.caption)
                    }
                }.padding().frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.orange.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
            }
            if let snapshot = model.snapshot {
                Text("Retrieved \(snapshot.board.fetchedAt) · Evidence dates are shown separately.")
                    .font(.caption).foregroundStyle(.secondary).textSelection(.enabled)
                TabView {
                    BoardView(board: snapshot.board).tabItem { Label("Board", systemImage: "tablecells") }
                    EvidenceView(model: model, index: snapshot.index).tabItem { Label("Evidence", systemImage: "doc.text.magnifyingglass") }
                    AboutView().tabItem { Label("About", systemImage: "info.circle") }
                }
            } else if !model.isLoading {
                ContentUnavailableView("No successful read yet", systemImage: "wifi.exclamationmark",
                    description: Text("Use Refresh to retrieve the public board. Unavailable records are not counted as zero."))
                Spacer()
            } else {
                Spacer()
                HStack { Spacer(); ProgressView("Reading Council's public records…"); Spacer() }
                Spacer()
            }
            Text("Measurement only. Publication, signatures and counts do not establish certification or endorsement.")
                .font(.caption).foregroundStyle(.secondary)
        }.padding(24)
    }
}

struct StatCard: View {
    let title: String
    let value: String
    let detail: String
    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            Text(title).font(.subheadline).foregroundStyle(.secondary)
            Text(value).font(.system(size: 32, weight: .semibold, design: .rounded))
            Text(detail).font(.caption).foregroundStyle(.secondary)
        }.frame(maxWidth: .infinity, alignment: .leading).padding(16)
            .background(.quaternary.opacity(0.45), in: RoundedRectangle(cornerRadius: 12))
    }
}

struct BoardView: View {
    let board: BoardSnapshot
    @State private var search = ""
    var rows: [AxisRow] {
        search.isEmpty ? board.axes : board.axes.filter {
            $0.name.localizedCaseInsensitiveContains(search) || $0.family.localizedCaseInsensitiveContains(search)
        }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 12) {
                StatCard(title: "Axis slots", value: "\(board.declared)", detail: "Declared on the board")
                StatCard(title: "Measured", value: "\(board.measured)", detail: "\(board.unmeasured) unmeasured")
                StatCard(title: "Model comparisons", value: "\(board.comparisons.count)", detail: "A subset of all axes")
                StatCard(title: "Separated leaders", value: "\(board.separated)", detail: "\(board.tied) tied · \(board.untested) untested")
            }
            Text(board.countExplanation).font(.callout).textSelection(.enabled)
            HStack {
                Text("Axes and evidence dates").font(.headline)
                Spacer()
                TextField("Find an axis or family", text: $search).textFieldStyle(.roundedBorder).frame(width: 260)
            }
            Table(rows) {
                TableColumn("Axis", value: \.name).width(min: 150, ideal: 205)
                TableColumn("Family", value: \.family).width(90)
                TableColumn("Measurement", value: \.status).width(105)
                TableColumn("Comparison") { row in Text(row.separation ?? "Not a model comparison") }.width(min: 130, ideal: 175)
                TableColumn("Evidence date") { row in
                    VStack(alignment: .leading) {
                        Text(row.evidenceDate).monospaced()
                        if row.minimumAge { Text("No later than this date").font(.caption2).foregroundStyle(.secondary) }
                    }
                }.width(min: 160, ideal: 220)
            }
            Text("A new retrieval does not renew an old measurement. No maximum evidence-age policy is assumed.")
                .font(.caption).foregroundStyle(.secondary)
        }.padding(.top, 14)
    }
}

struct EvidenceView: View {
    @ObservedObject var model: ReaderModel
    let index: CapsuleIndex
    var selected: EvidenceBatch? { index.batches.first { $0.slug == model.selectedBatch } }
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                StatCard(title: "Published capsules", value: "\(index.total)", detail: "\(index.batches.count) batches; populations may overlap")
                VStack(alignment: .leading, spacing: 7) {
                    Text("Index published: \(index.asOf)").font(.headline)
                    Text("Reported index signature: \(index.reportedIndexSignature)")
                    Text("Reported index timestamp: \(index.reportedIndexAnchor)")
                    Text("These states are reported by Council. This reader does not independently verify signatures.")
                        .font(.caption).foregroundStyle(.secondary)
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack(alignment: .top, spacing: 18) {
                List(index.batches, selection: $model.selectedBatch) { batch in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(batch.slug).font(.headline)
                        Text("\(batch.count) capsule records").font(.caption).foregroundStyle(.secondary)
                    }.tag(batch.slug)
                }.frame(width: 240)
                if let batch = selected {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 10) {
                            Text(batch.slug).font(.title2.bold())
                            Text(batch.kind).font(.caption).foregroundStyle(.secondary)
                            Text("Signed: \(batch.signedAt)")
                            Text("Reported signature: \(batch.reportedSignatureState)")
                            Text("Reported timestamp: \(batch.reportedAnchorState)")
                            ForEach(batch.states, id: \.0) { state in
                                HStack { Text(state.0); Spacer(); Text("\(state.1)").monospacedDigit() }
                            }
                            Divider()
                            HStack {
                                Button("Read original record") { Task { await model.readRecord(batch) } }.disabled(model.readingRecord || model.isLoading)
                                if model.readingRecord { ProgressView().controlSize(.small) }
                                Link("Open source", destination: batch.recordURL)
                            }
                            Text(batch.recordURL.absoluteString).font(.caption).foregroundStyle(.secondary).textSelection(.enabled)
                            if let error = model.recordError { Text(error).foregroundStyle(.orange).textSelection(.enabled) }
                            if let record = model.record {
                                Text(record).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                                    .frame(maxWidth: .infinity, alignment: .leading)
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading).padding(.trailing, 10)
                    }
                } else {
                    ContentUnavailableView("Select an evidence batch", systemImage: "doc.text.magnifyingglass",
                        description: Text("Choose a published batch from the list."))
                }
            }
        }.padding(.top, 14).onChange(of: model.selectedBatch) { _, _ in
            model.record = nil
            model.recordError = nil
        }
    }
}

struct AboutView: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("One reader, existing Council records").font(.title2.bold())
            Text("The app reads board_totals and measurement_index through Council's free MCP endpoint. It can also retrieve a selected original capsule record. It does not create measurements, alter scores, make payments or operate models.")
            Text("Counts are checked against the returned axis and batch inventories. Incomplete or inconsistent responses are shown as errors. Historical measurements keep their own dates.")
            Text("The native interface uses SwiftUI and the official MCP Swift SDK 1.0.0. No account, API key or local model is needed.")
            Link("Council of AI", destination: URL(string: "https://councilof.ai")!)
            Link("Source and build instructions", destination: URL(string: "https://github.com/CSOAI-ORG/councilof-ai/tree/master/distribution/apple")!)
            Spacer()
        }.padding(24).frame(maxWidth: 760, alignment: .leading)
    }
}
