// Application state for the LiveBridge macOS alpha.
//
// The model owns the queue, starts engine work off the main thread and keeps
// the UI state on the main thread.  It never writes project files itself: the
// Python engine performs every conversion and refuses to overwrite sources.

import AppKit
import Foundation
import SwiftUI
import UniformTypeIdentifiers

enum ConversionMode: String, CaseIterable, Identifiable {
    case strict
    case bestEffort = "best-effort"
    case lossy

    var id: String { rawValue }

    var label: String {
        switch self {
        case .strict: return "Strict"
        case .bestEffort: return "Best effort"
        case .lossy: return "Lossy"
        }
    }

    var explanation: String {
        switch self {
        case .strict:
            return "Default. Refuses to convert when project data would be lost."
        case .bestEffort:
            return "Applies only safe rules and reports what it cannot restore."
        case .lossy:
            return "May remove project data. Requires explicit confirmation."
        }
    }
}

struct Job: Identifiable {
    let id = UUID()
    let url: URL
    var status: JobStatus = .queued
    var message: String = "Waiting for dry run"
    var detail: String = ""
    var outputPath: String?
    var reportPath: String?

    var name: String { url.deletingPathExtension().lastPathComponent }
    var folder: String { url.deletingLastPathComponent().path }
}

struct AlertContent: Identifiable {
    let id = UUID()
    let title: String
    let message: String
}

final class AppModel: ObservableObject {
    @Published var jobs: [Job] = []
    @Published var selection: UUID?
    @Published var mode: ConversionMode = .strict
    @Published var templateURL: URL?
    @Published var isBusy = false
    @Published var log: String = ""
    @Published var alert: AlertContent?
    @Published var showLossyConfirmation = false

    let engine: Engine?
    let reportsRoot: URL

    private var pendingLossyAction: (() -> Void)?

    init() {
        let environment = ProcessInfo.processInfo.environment
        engine = Engine.locate()
        if let override = environment["LIVEBRIDGE_REPORTS_DIR"], !override.isEmpty {
            reportsRoot = URL(fileURLWithPath: override)
        } else {
            let support = FileManager.default.urls(
                for: .applicationSupportDirectory, in: .userDomainMask
            ).first ?? FileManager.default.temporaryDirectory
            reportsRoot = support
                .appendingPathComponent("LiveBridge", isDirectory: true)
                .appendingPathComponent("Alpha", isDirectory: true)
                .appendingPathComponent("reports", isDirectory: true)
        }
        try? FileManager.default.createDirectory(
            at: reportsRoot, withIntermediateDirectories: true
        )
        if let engine {
            append("Engine: \(engine.displayPath)")
            if let root = engine.projectRoot {
                append("Repository: \(root.path)")
            }
        } else {
            append("Engine not found. Build the app inside the repository or set LIVEBRIDGE_ENGINE.")
        }
        refreshEngineVersion()
    }

    var selectedJob: Job? {
        guard let selection else { return nil }
        return jobs.first { $0.id == selection }
    }

    var readyCount: Int { jobs.filter { $0.status == .ready }.count }
    var convertedCount: Int { jobs.filter { $0.status == .converted }.count }

    // MARK: - Queue

    func add(urls: [URL]) {
        let expanded = urls.flatMap(Self.expand)
        var known = Set(jobs.map { $0.url.standardizedFileURL.path })
        var added = 0
        for url in expanded.sorted(by: { $0.path < $1.path }) {
            let path = url.standardizedFileURL.path
            guard !known.contains(path) else { continue }
            guard url.pathExtension.lowercased() == "als" else { continue }
            jobs.append(Job(url: url))
            known.insert(path)
            added += 1
        }
        if added > 0 {
            append("Added \(added) project(s) to the queue.")
            if selection == nil, let first = jobs.first { selection = first.id }
        } else if expanded.isEmpty {
            append("No .als files found in the dropped items.")
        }
    }

    func accept(providers: [NSItemProvider]) {
        for provider in providers {
            provider.loadItem(
                forTypeIdentifier: UTType.fileURL.identifier, options: nil
            ) { item, _ in
                guard let url = Self.url(from: item) else { return }
                DispatchQueue.main.async { self.add(urls: [url]) }
            }
        }
    }

    func chooseFiles() {
        let panel = NSOpenPanel()
        panel.title = "Add Live projects"
        panel.message = "Select .als files or project folders."
        panel.allowsMultipleSelection = true
        panel.canChooseDirectories = true
        panel.canChooseFiles = true
        panel.allowedContentTypes = [UTType(filenameExtension: "als") ?? .data]
        if panel.runModal() == .OK {
            add(urls: panel.urls)
        }
    }

    func chooseTemplate() {
        let panel = NSOpenPanel()
        panel.title = "Choose a Live 12 template (optional)"
        panel.message = """
        A Live 12 project with a similar layout restores target-only parameter \
        metadata. Any Live 12 project is accepted; it does not need to match \
        the source project.
        """
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        panel.allowedContentTypes = [UTType(filenameExtension: "als") ?? .data]
        if panel.runModal() == .OK, let url = panel.url {
            templateURL = url
            append("Template: \(url.path)")
        }
    }

    func clearTemplate() {
        templateURL = nil
        append("Template cleared; using the generic Live 12 profile.")
    }

    func removeSelected() {
        guard let selection else { return }
        jobs.removeAll { $0.id == selection }
        self.selection = jobs.first?.id
    }

    func clearQueue() {
        guard !isBusy else { return }
        jobs.removeAll()
        selection = nil
    }

    // MARK: - Engine work

    func dryRunAll() {
        runBatch(.dryRun, ids: jobs.filter { !$0.status.isBusy }.map { $0.id })
    }

    func convertAll() {
        runBatch(.convert, ids: jobs.filter { !$0.status.isBusy }.map { $0.id })
    }

    func dryRun(id: UUID) {
        runBatch(.dryRun, ids: [id])
    }

    func convert(id: UUID) {
        runBatch(.convert, ids: [id])
    }

    func requestConvertAll() {
        if mode == .lossy {
            pendingLossyAction = { [weak self] in self?.convertAll() }
            showLossyConfirmation = true
        } else {
            convertAll()
        }
    }

    func requestConvert(id: UUID) {
        if mode == .lossy {
            pendingLossyAction = { [weak self] in self?.convert(id: id) }
            showLossyConfirmation = true
        } else {
            convert(id: id)
        }
    }

    func confirmLossy() {
        showLossyConfirmation = false
        let action = pendingLossyAction
        pendingLossyAction = nil
        action?()
    }

    func cancelLossy() {
        showLossyConfirmation = false
        pendingLossyAction = nil
    }

    private func runBatch(_ action: JobAction, ids: [UUID]) {
        guard !isBusy else { return }
        guard let engine else {
            alert = AlertContent(
                title: "Engine not available",
                message: """
                The LiveBridge Python engine was not found. Run the app from the \
                repository checkout or set LIVEBRIDGE_ENGINE to the livebridge \
                executable.
                """
            )
            return
        }
        let items: [(UUID, URL)] = jobs.compactMap { job in
            guard ids.contains(job.id) else { return nil }
            return (job.id, job.url)
        }
        guard !items.isEmpty else { return }

        isBusy = true
        let worker = EngineWorker(
            engine: engine,
            mode: mode.rawValue,
            template: templateURL,
            reportsRoot: reportsRoot
        )
        for (id, _) in items {
            update(id) { job in
                job.status = action == .dryRun ? .analyzing : .converting
                job.message = action == .dryRun ? "Running dry run…" : "Converting…"
                job.detail = ""
            }
        }
        append(
            "\(action == .dryRun ? "Dry run" : "Conversion") started for "
            + "\(items.count) project(s) in \(mode.label) mode."
        )

        DispatchQueue.global(qos: .userInitiated).async {
            for (id, url) in items {
                let outcome = worker.perform(action, file: url)
                DispatchQueue.main.async {
                    self.apply(outcome, to: id)
                    self.append(
                        "\(url.lastPathComponent): \(outcome.status.label) — \(outcome.message)"
                    )
                }
            }
            DispatchQueue.main.async {
                self.isBusy = false
                self.append("\(action == .dryRun ? "Dry run" : "Conversion") finished.")
            }
        }
    }

    private func apply(_ outcome: EngineOutcome, to id: UUID) {
        update(id) { job in
            job.status = outcome.status
            job.message = outcome.message
            job.detail = outcome.detail
            job.outputPath = outcome.outputPath
            job.reportPath = outcome.reportPath
        }
        if outcome.status == .converted, selection == nil {
            selection = id
        }
    }

    private func update(_ id: UUID, _ change: (inout Job) -> Void) {
        guard let index = jobs.firstIndex(where: { $0.id == id }) else { return }
        change(&jobs[index])
    }

    // MARK: - Live 12 and reports

    func openOutputInLive12(_ job: Job) {
        guard let outputPath = job.outputPath else {
            alert = AlertContent(
                title: "No converted project",
                message: "Convert the project first."
            )
            return
        }
        guard let application = Self.live12Application() else {
            alert = AlertContent(
                title: "Ableton Live 12 not found",
                message: """
                Install Ableton Live 12 in /Applications or open the converted \
                file manually. LiveBridge never writes into the Ableton \
                installation.
                """
            )
            return
        }
        let fileURL = URL(fileURLWithPath: outputPath)
        let configuration = NSWorkspace.OpenConfiguration()
        configuration.activates = true
        NSWorkspace.shared.open(
            [fileURL], withApplicationAt: application, configuration: configuration
        ) { _, error in
            guard let error else { return }
            DispatchQueue.main.async {
                self.alert = AlertContent(
                    title: "Could not open in Live 12",
                    message: error.localizedDescription
                )
                self.append("Open failed: \(error.localizedDescription)")
            }
        }
        append("Opening \(fileURL.lastPathComponent) in \(application.lastPathComponent).")
    }

    func revealOutput(_ job: Job) {
        guard let outputPath = job.outputPath else { return }
        NSWorkspace.shared.activateFileViewerSelecting(
            [URL(fileURLWithPath: outputPath)]
        )
    }

    func openReport(_ job: Job) {
        guard let reportPath = job.reportPath else {
            alert = AlertContent(
                title: "No report yet",
                message: "Run a dry run or a conversion first."
            )
            return
        }
        NSWorkspace.shared.open(URL(fileURLWithPath: reportPath))
    }

    func revealReport(_ job: Job) {
        guard let reportPath = job.reportPath else { return }
        NSWorkspace.shared.activateFileViewerSelecting(
            [URL(fileURLWithPath: reportPath)]
        )
    }

    func openReportsFolder() {
        NSWorkspace.shared.open(reportsRoot)
    }

    func openSourceFolder(_ job: Job) {
        NSWorkspace.shared.activateFileViewerSelecting([job.url])
    }

    // MARK: - Helpers

    func append(_ line: String) {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.dateFormat = "HH:mm:ss"
        let stamped = "[\(formatter.string(from: Date()))] \(line)"
        log += log.isEmpty ? stamped : "\n\(stamped)"
    }

    private func refreshEngineVersion() {
        guard let engine else { return }
        DispatchQueue.global(qos: .utility).async {
            guard let run = try? engine.run(["--version"], timeout: 30) else { return }
            let version = run.stdout.trimmingCharacters(in: .whitespacesAndNewlines)
            DispatchQueue.main.async {
                if !version.isEmpty {
                    self.append("Engine version: \(version)")
                }
            }
        }
    }

    static func live12Application() -> URL? {
        let fileManager = FileManager.default
        let direct = [
            "/Applications/Ableton Live 12 Suite.app",
            "/Applications/Ableton Live 12 Standard.app",
            "/Applications/Ableton Live 12 Intro.app",
            "/Applications/Ableton Live 12 Lite.app",
        ]
        for path in direct where fileManager.fileExists(atPath: path) {
            return URL(fileURLWithPath: path)
        }
        let folders = [
            "/Applications",
            NSHomeDirectory() + "/Applications",
        ]
        for folder in folders {
            guard let names = try? fileManager.contentsOfDirectory(atPath: folder) else {
                continue
            }
            if let match = names
                .filter({ $0.hasPrefix("Ableton Live 12") && $0.hasSuffix(".app") })
                .sorted()
                .first {
                return URL(fileURLWithPath: folder).appendingPathComponent(match)
            }
        }
        return nil
    }

    private static func expand(_ url: URL) -> [URL] {
        let fileManager = FileManager.default
        var isDirectory: ObjCBool = false
        guard fileManager.fileExists(atPath: url.path, isDirectory: &isDirectory) else {
            return []
        }
        if !isDirectory.boolValue {
            return url.pathExtension.lowercased() == "als" ? [url] : []
        }
        var results: [URL] = []
        let keys: [URLResourceKey] = [.isRegularFileKey, .isDirectoryKey]
        if let enumerator = fileManager.enumerator(
            at: url,
            includingPropertiesForKeys: keys,
            options: [.skipsHiddenFiles, .skipsPackageDescendants]
        ) {
            for case let item as URL in enumerator {
                if item.pathComponents.contains("Backup") {
                    if (try? item.resourceValues(forKeys: [.isDirectoryKey]))?.isDirectory == true {
                        enumerator.skipDescendants()
                    }
                    continue
                }
                if item.pathExtension.lowercased() == "als" {
                    results.append(item)
                }
            }
        }
        return results
    }

    private static func url(from item: NSSecureCoding?) -> URL? {
        if let url = item as? URL { return url }
        if let url = item as? NSURL { return url as URL }
        if let data = item as? Data {
            return URL(dataRepresentation: data, relativeTo: nil)
        }
        if let string = item as? String {
            return URL(fileURLWithPath: string)
        }
        return nil
    }
}
