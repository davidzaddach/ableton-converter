// SwiftUI interface for the LiveBridge macOS alpha.

import SwiftUI
import UniformTypeIdentifiers

struct ContentView: View {
    @ObservedObject var model: AppModel
    @State private var dropTargeted = false

    var body: some View {
        VStack(spacing: 0) {
            header
            Divider()
            HSplitView {
                queuePane
                    .frame(minWidth: 380)
                    .alert(
                        "Convert in lossy mode?",
                        isPresented: $model.showLossyConfirmation
                    ) {
                        Button("Cancel", role: .cancel) { model.cancelLossy() }
                        Button("Convert anyway", role: .destructive) {
                            model.confirmLossy()
                        }
                    } message: {
                        Text(
                            "Lossy mode can remove project data. Only use it on a "
                            + "copy and review the report afterwards."
                        )
                    }
                detailPane
                    .frame(minWidth: 420)
            }
            Divider()
            logPane
        }
        .frame(minWidth: 980, minHeight: 640)
        .background(Color(nsColor: .windowBackgroundColor))
        .overlay(dropOverlay)
        .onDrop(of: [UTType.fileURL.identifier], isTargeted: $dropTargeted) { providers in
            model.accept(providers: providers)
            return true
        }
        .alert(item: $model.alert) { alert in
            Alert(
                title: Text(alert.title),
                message: Text(alert.message),
                dismissButton: .default(Text("OK"))
            )
        }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text("LiveBridge")
                    .font(.system(size: 22, weight: .semibold))
                Text("ALPHA")
                    .font(.system(size: 10, weight: .bold))
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(Capsule().fill(Color.orange.opacity(0.25)))
                    .foregroundStyle(Color.orange)
                Spacer()
                if model.isBusy {
                    ProgressView()
                        .controlSize(.small)
                    Text("Working…")
                        .font(.callout)
                        .foregroundStyle(.secondary)
                }
            }

            HStack(spacing: 12) {
                Picker("Mode", selection: $model.mode) {
                    ForEach(ConversionMode.allCases) { mode in
                        Text(mode.label).tag(mode)
                    }
                }
                .pickerStyle(.segmented)
                .frame(width: 300)
                .disabled(model.isBusy)

                Text(model.mode.explanation)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
            }

            HStack(spacing: 8) {
                Button {
                    model.chooseFiles()
                } label: {
                    Label("Add Files", systemImage: "plus")
                }
                .disabled(model.isBusy)

                Button {
                    model.chooseTemplate()
                } label: {
                    Label("Live 12 Template", systemImage: "square.stack.3d.up")
                }
                .disabled(model.isBusy)

                if let template = model.templateURL {
                    Text(template.lastPathComponent)
                        .font(.caption)
                        .lineLimit(1)
                        .truncationMode(.middle)
                        .foregroundStyle(.secondary)
                    Button("Clear") { model.clearTemplate() }
                        .disabled(model.isBusy)
                } else {
                    Text("none (generic Live 12 profile)")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }

                Spacer()

                Button {
                    model.dryRunAll()
                } label: {
                    Label("Dry Run All", systemImage: "doc.text.magnifyingglass")
                }
                .disabled(model.isBusy || model.jobs.isEmpty)

                Button {
                    model.requestConvertAll()
                } label: {
                    Label("Convert All", systemImage: "arrow.right.doc.on.clipboard")
                }
                .keyboardShortcut(.return, modifiers: [.command])
                .disabled(model.isBusy || model.jobs.isEmpty)
            }
        }
        .padding(16)
    }

    private var queuePane: some View {
        VStack(spacing: 0) {
            HStack {
                Text("Queue")
                    .font(.headline)
                Spacer()
                Text("\(model.jobs.count) project(s) · \(model.readyCount) ready · \(model.convertedCount) converted")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)

            if model.jobs.isEmpty {
                emptyQueue
            } else {
                List(selection: $model.selection) {
                    ForEach(model.jobs) { job in
                        JobRow(job: job)
                            .tag(job.id)
                            .contextMenu {
                                Button("Dry Run") { model.dryRun(id: job.id) }
                                Button("Convert") { model.requestConvert(id: job.id) }
                                Divider()
                                Button("Open in Live 12") { model.openOutputInLive12(job) }
                                    .disabled(job.outputPath == nil)
                                Button("Show Report") { model.openReport(job) }
                                    .disabled(job.reportPath == nil)
                                Divider()
                                Button("Reveal Source in Finder") {
                                    model.openSourceFolder(job)
                                }
                                Button("Remove from Queue") {
                                    model.selection = job.id
                                    model.removeSelected()
                                }
                            }
                    }
                }
                .listStyle(.inset)
            }

            Divider()
            HStack(spacing: 8) {
                Button("Remove") { model.removeSelected() }
                    .disabled(model.selection == nil || model.isBusy)
                Button("Clear Queue") { model.clearQueue() }
                    .disabled(model.jobs.isEmpty || model.isBusy)
                Spacer()
                Button("Show Reports Folder") { model.openReportsFolder() }
            }
            .padding(8)
        }
    }

    private var emptyQueue: some View {
        VStack(spacing: 12) {
            Spacer()
            Image(systemName: "arrow.down.doc")
                .font(.system(size: 34))
                .foregroundStyle(.secondary)
            Text("Drop .als files or project folders here")
                .font(.headline)
            Text("Each project is analyzed and converted on its own. "
                 + "No matching Live 12 reference project is required.")
                .font(.caption)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 300)
            Spacer()
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private var detailPane: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if let job = model.selectedJob {
                    detail(for: job)
                } else {
                    introduction
                }
                Divider()
                limitations
            }
            .padding(16)
        }
    }

    private func detail(for job: Job) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(job.name)
                    .font(.title3.weight(.semibold))
                Spacer()
                StatusBadge(status: job.status)
            }
            Text(job.url.path)
                .font(.caption)
                .foregroundStyle(.secondary)
                .textSelection(.enabled)

            Text(job.message)
                .font(.callout)
                .foregroundStyle(job.status == .failed ? .red : .primary)

            HStack(spacing: 8) {
                Button("Dry Run") { model.dryRun(id: job.id) }
                    .disabled(model.isBusy)
                Button("Convert") { model.requestConvert(id: job.id) }
                    .disabled(model.isBusy)
                Button("Open in Live 12") { model.openOutputInLive12(job) }
                    .disabled(job.outputPath == nil || model.isBusy)
            }

            HStack(spacing: 8) {
                Button("Show Report") { model.openReport(job) }
                    .disabled(job.reportPath == nil)
                Button("Reveal Report") { model.revealReport(job) }
                    .disabled(job.reportPath == nil)
                Button("Reveal Output") { model.revealOutput(job) }
                    .disabled(job.outputPath == nil)
            }
            .controlSize(.small)

            if let output = job.outputPath {
                LabeledContent("Converted file") {
                    Text(output)
                        .font(.caption)
                        .textSelection(.enabled)
                }
            }
            if let report = job.reportPath {
                LabeledContent("Report") {
                    Text(report)
                        .font(.caption)
                        .textSelection(.enabled)
                }
            }

            if !job.detail.isEmpty {
                Text(job.detail)
                    .font(.system(.caption, design: .monospaced))
                    .textSelection(.enabled)
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(
                        RoundedRectangle(cornerRadius: 6)
                            .fill(Color(nsColor: .textBackgroundColor))
                    )
            }
        }
    }

    private var introduction: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Real-world conversion")
                .font(.title3.weight(.semibold))
            Text(
                "Drop any Live 13 Beta .als project. LiveBridge runs the existing "
                + "Python engine in strict mode by default, writes a "
                + "compatibility report and creates a separate "
                + "<name>_Live12.als next to the source. The original file is "
                + "never overwritten."
            )
            .font(.callout)
            .foregroundStyle(.secondary)
            Text("Workflow")
                .font(.headline)
            VStack(alignment: .leading, spacing: 4) {
                Label("Dry run: analyze the project and review blockers.", systemImage: "1.circle")
                Label("Convert: strict conversion into a new file.", systemImage: "2.circle")
                Label("Open in Live 12: test playback, plugins and save/reopen manually.", systemImage: "3.circle")
            }
            .font(.callout)
        }
    }

    private var limitations: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Known limitations (Alpha)")
                .font(.headline)
            Group {
                Text("• ARA / Melodyne archives are preserved byte-for-byte, not converted. They may not open in Live 12 and remain a manual check.")
                Text("• Third-party plugin state (VST3/AU/Max) is stored opaquely. LiveMCP reads parameters but cannot prove preset fidelity.")
                Text("• Warp markers and arrangement automation are only compared through the XML validator, not through LiveMCP.")
                Text("• Save/reopen and audio export are not automated; do both manually in Live 12.")
                Text("• Without a matching Live 12 template some target parameter metadata cannot be restored.")
                Text("• Best-effort and lossy modes are implemented but not verified in Live.")
            }
            .font(.caption)
            .foregroundStyle(.secondary)
        }
    }

    private var logPane: some View {
        VStack(spacing: 0) {
            HStack {
                Text("Engine log")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                Spacer()
                Text(model.engine.map { $0.displayPath } ?? "engine not found")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                    .truncationMode(.middle)
            }
            .padding(.horizontal, 10)
            .padding(.top, 6)
            ScrollViewReader { proxy in
                ScrollView {
                    Text(model.log.isEmpty ? "No engine activity yet." : model.log)
                        .font(.system(size: 11, design: .monospaced))
                        .textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, 10)
                        .padding(.vertical, 4)
                        .id("log-end")
                }
                .onChange(of: model.log) { _ in
                    withAnimation(.linear(duration: 0.1)) {
                        proxy.scrollTo("log-end", anchor: .bottom)
                    }
                }
            }
            .frame(height: 124)
        }
        .background(Color(nsColor: .textBackgroundColor).opacity(0.5))
    }

    private var dropOverlay: some View {
        Group {
            if dropTargeted {
                RoundedRectangle(cornerRadius: 8)
                    .strokeBorder(Color.accentColor, style: StrokeStyle(lineWidth: 3, dash: [8]))
                    .background(Color.accentColor.opacity(0.08))
                    .overlay(
                        Text("Drop .als files or folders")
                            .font(.title3.weight(.semibold))
                            .foregroundStyle(Color.accentColor)
                    )
                    .allowsHitTesting(false)
                    .padding(6)
            }
        }
    }
}

private struct JobRow: View {
    let job: Job

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: iconName)
                .foregroundStyle(statusColor)
                .frame(width: 16)
            VStack(alignment: .leading, spacing: 2) {
                Text(job.name)
                    .font(.callout.weight(.medium))
                Text(job.folder)
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                    .truncationMode(.middle)
                Text(job.message)
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
            }
            Spacer()
            StatusBadge(status: job.status)
        }
        .padding(.vertical, 2)
    }

    private var iconName: String {
        switch job.status {
        case .queued: return "doc"
        case .analyzing, .converting: return "gearshape.2"
        case .ready: return "checkmark.seal"
        case .blocked: return "hand.raised"
        case .converted: return "checkmark.circle.fill"
        case .failed: return "exclamationmark.triangle"
        }
    }

    private var statusColor: Color {
        switch job.status {
        case .queued: return .secondary
        case .analyzing, .converting: return .blue
        case .ready: return .teal
        case .blocked: return .orange
        case .converted: return .green
        case .failed: return .red
        }
    }
}

private struct StatusBadge: View {
    let status: JobStatus

    var body: some View {
        Text(status.label)
            .font(.caption2.weight(.semibold))
            .padding(.horizontal, 7)
            .padding(.vertical, 2)
            .background(Capsule().fill(color.opacity(0.18)))
            .foregroundStyle(color)
    }

    private var color: Color {
        switch status {
        case .queued: return .secondary
        case .analyzing, .converting: return .blue
        case .ready: return .teal
        case .blocked: return .orange
        case .converted: return .green
        case .failed: return .red
        }
    }
}
