// Job execution: maps CLI invocations and their JSON reports onto UI states.

import Foundation

enum JobAction {
    case dryRun
    case convert

    var command: String {
        switch self {
        case .dryRun: return "dry-run"
        case .convert: return "convert"
        }
    }
}

enum JobStatus: String {
    case queued
    case analyzing
    case ready
    case blocked
    case converting
    case converted
    case failed

    var label: String {
        switch self {
        case .queued: return "Queued"
        case .analyzing: return "Analyzing"
        case .ready: return "Strict ready"
        case .blocked: return "Blocked"
        case .converting: return "Converting"
        case .converted: return "Converted"
        case .failed: return "Failed"
        }
    }

    var isBusy: Bool {
        self == .analyzing || self == .converting
    }

    var canConvert: Bool {
        self == .ready || self == .converted || self == .failed || self == .blocked
    }
}

struct EngineOutcome {
    var status: JobStatus
    var message: String
    var detail: String
    var outputPath: String?
    var reportPath: String?
}

/// Runs a single CLI call.  The type is value-like and safe to use off the
/// main thread; all mutable UI state stays in `AppModel`.
struct EngineWorker {
    let engine: Engine
    let mode: String
    let template: URL?
    let reportsRoot: URL

    func perform(_ action: JobAction, file: URL) -> EngineOutcome {
        let fileManager = FileManager.default
        let stem = file.deletingPathExtension().lastPathComponent
        let stamp = Self.timestamp()
        let folder = reportsRoot.appendingPathComponent(
            "\(stamp)-\(stem)-\(UUID().uuidString.prefix(6))",
            isDirectory: true
        )
        do {
            try fileManager.createDirectory(at: folder, withIntermediateDirectories: true)
        } catch {
            return EngineOutcome(
                status: .failed,
                message: "Could not create the report folder.",
                detail: error.localizedDescription,
                outputPath: nil,
                reportPath: nil
            )
        }

        let base = folder.appendingPathComponent(stem)
        var arguments = [
            action.command,
            file.path,
            "--mode", mode,
            "--report", base.path,
        ]
        if let template {
            arguments += ["--target-template", template.path]
        }
        if mode == "lossy" {
            arguments.append("--allow-lossy")
        }

        let run: EngineRun
        do {
            run = try engine.run(arguments)
        } catch {
            return EngineOutcome(
                status: .failed,
                message: "Engine invocation failed.",
                detail: error.localizedDescription,
                outputPath: nil,
                reportPath: nil
            )
        }

        let reportURL = base.appendingPathExtension("json")
        let report = Self.loadJSON(reportURL)
        let stderr = run.stderr.trimmingCharacters(in: .whitespacesAndNewlines)

        switch action {
        case .dryRun:
            return dryRunOutcome(
                run: run,
                report: report,
                reportURL: reportURL,
                stderr: stderr
            )
        case .convert:
            return convertOutcome(
                run: run,
                report: report,
                reportURL: reportURL,
                file: file,
                stderr: stderr
            )
        }
    }

    private func dryRunOutcome(
        run: EngineRun,
        report: [String: Any]?,
        reportURL: URL,
        stderr: String
    ) -> EngineOutcome {
        let exists = FileManager.default.fileExists(atPath: reportURL.path)
        guard let report else {
            return EngineOutcome(
                status: .failed,
                message: "Dry run did not produce a readable report.",
                detail: stderr.isEmpty ? run.stdout : stderr,
                outputPath: nil,
                reportPath: exists ? reportURL.path : nil
            )
        }

        let verdict = report["verdict"] as? String ?? "UNKNOWN"
        let analysis = report["analysis"] as? [String: Any] ?? [:]
        let features = analysis["features"] as? [String: Any] ?? [:]
        let issues = analysis["issues"] as? [[String: Any]] ?? []
        let errors = issues.filter { ($0["severity"] as? String) == "error" }
        let warnings = issues.filter { ($0["severity"] as? String) == "warning" }
        let strictReady = (analysis["strict_ready"] as? Bool) ?? false

        var lines = [
            "Verdict: \(verdict)",
            "Mode: \(report["mode"] as? String ?? mode)",
            "Source version: \(Self.sourceVersion(report))",
            "Target template: \(report["target_template"] as? String ?? "none (generic Live 12 profile)")",
            "Strict ready: \(strictReady ? "yes" : "no")",
            "",
            "Features:",
        ]
        for (key, label) in Self.featureLabels {
            if let value = features[key] {
                lines.append("  \(label): \(value)")
            }
        }
        if !errors.isEmpty {
            lines.append("")
            lines.append("Blocking issues:")
            for issue in errors.prefix(8) {
                lines.append("  - \(Self.issueLine(issue))")
            }
        }
        if !warnings.isEmpty {
            lines.append("")
            lines.append("Warnings:")
            for issue in warnings.prefix(8) {
                lines.append("  - \(Self.issueLine(issue))")
            }
        }
        if let blockedReason = report["block_reason"] as? String, !blockedReason.isEmpty {
            lines.append("")
            lines.append("Blocked reason: \(blockedReason)")
        }
        lines.append("")
        lines.append("Report: \(reportURL.path)")

        let status: JobStatus
        if run.exitCode == 0 && strictReady {
            status = .ready
        } else if run.exitCode == 2 || !strictReady {
            status = .blocked
        } else {
            status = .failed
        }

        let summary: String
        if status == .ready {
            summary = "Strict ready"
        } else if status == .blocked {
            summary = errors.first.map(Self.issueLine) ?? "Strict mode would block this project"
        } else {
            summary = stderr.isEmpty ? "Dry run failed (exit \(run.exitCode))" : stderr
        }

        return EngineOutcome(
            status: status,
            message: summary,
            detail: lines.joined(separator: "\n"),
            outputPath: nil,
            reportPath: reportURL.path
        )
    }

    private func convertOutcome(
        run: EngineRun,
        report: [String: Any]?,
        reportURL: URL,
        file: URL,
        stderr: String
    ) -> EngineOutcome {
        let reportExists = FileManager.default.fileExists(atPath: reportURL.path)
        let reportPath = reportExists ? reportURL.path : nil

        if run.exitCode != 0 {
            let blocking = report?["blocked"] as? Bool ?? false
            let reason =
                (report?["block_reason"] as? String)
                ?? (report?["error"] as? String)
                ?? stderr
            if blocking || run.exitCode == 2 {
                return EngineOutcome(
                    status: .blocked,
                    message: "Strict mode blocked the conversion.",
                    detail: reason.isEmpty ? run.stdout : reason,
                    outputPath: nil,
                    reportPath: reportPath
                )
            }
            return EngineOutcome(
                status: .failed,
                message: run.exitCode == 3
                    ? "Validation failed; no output was written."
                    : "Conversion failed.",
                detail: reason.isEmpty ? run.stdout : reason,
                outputPath: nil,
                reportPath: reportPath
            )
        }

        guard let report else {
            return EngineOutcome(
                status: .failed,
                message: "Conversion finished but no report was readable.",
                detail: stderr,
                outputPath: nil,
                reportPath: reportPath
            )
        }

        guard
            let outputPath = report["output_path"] as? String,
            !outputPath.isEmpty
        else {
            return EngineOutcome(
                status: .failed,
                message: "Conversion report contains no output path.",
                detail: Self.prettyJSON(report),
                outputPath: nil,
                reportPath: reportPath
            )
        }

        let sourcePath = file.standardizedFileURL.path
        let outputURL = URL(fileURLWithPath: outputPath).standardizedFileURL
        if outputURL.path == sourcePath {
            return EngineOutcome(
                status: .failed,
                message: "Safety check failed: output equals the source file.",
                detail: "LiveBridge refuses to overwrite the original project.",
                outputPath: nil,
                reportPath: reportPath
            )
        }

        let validation = report["validation"] as? [String: Any] ?? [:]
        let content = report["content"] as? [String: Any] ?? [:]
        let rules = report["rules"] as? [[String: Any]] ?? []
        let applied = rules.filter { ($0["applied"] as? Bool) == true }
        let warnings = (report["warnings"] as? [String]) ?? []

        var lines = [
            "Output: \(outputPath)",
            "Mode: \(report["mode"] as? String ?? mode)",
            "Validation: \((validation["ok"] as? Bool) == true ? "passed" : "failed")",
            "Content preservation: \((content["ok"] as? Bool) == true ? "passed" : "failed")",
            "Rules applied: \(applied.count)",
        ]
        for rule in applied.prefix(20) {
            let ruleID = rule["rule_id"] as? String ?? "?"
            let changes = rule["changes"] as? Int ?? 0
            lines.append("  - \(ruleID): \(changes) change(s)")
        }
        if !warnings.isEmpty {
            lines.append("")
            lines.append("Warnings:")
            for warning in warnings.prefix(10) {
                lines.append("  - \(warning)")
            }
        }
        lines.append("")
        lines.append("Original source was not modified: \(sourcePath)")
        lines.append("Report: \(reportURL.path)")

        return EngineOutcome(
            status: .converted,
            message: "Converted → \(outputURL.lastPathComponent)",
            detail: lines.joined(separator: "\n"),
            outputPath: outputPath,
            reportPath: reportPath
        )
    }

    private static let featureLabels: [(String, String)] = [
        ("track_count", "Tracks"),
        ("audio_clip_count", "Audio clips"),
        ("midi_clip_count", "MIDI clips"),
        ("sample_count", "Sample references"),
        ("missing_sample_count", "Missing samples"),
        ("plugin_count", "Plugins"),
        ("automation_envelope_count", "Automation envelopes"),
        ("is_beta", "Live beta project"),
    ]

    private static func sourceVersion(_ report: [String: Any]) -> String {
        let analysis = report["analysis"] as? [String: Any] ?? [:]
        let version = analysis["source_version"] as? [String: Any] ?? [:]
        let label = version["label"] as? String ?? "unknown"
        let beta = version["is_beta"] as? Bool ?? false
        return beta ? "\(label) (beta)" : label
    }

    private static func issueLine(_ issue: [String: Any]) -> String {
        let rule = issue["rule_id"] as? String
        let message = issue["message"] as? String ?? "unknown issue"
        if let rule, !rule.isEmpty {
            return "\(rule): \(message)"
        }
        return message
    }

    private static func loadJSON(_ url: URL) -> [String: Any]? {
        guard let data = try? Data(contentsOf: url) else { return nil }
        return (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
    }

    private static func prettyJSON(_ value: Any) -> String {
        guard
            JSONSerialization.isValidJSONObject(value),
            let data = try? JSONSerialization.data(
                withJSONObject: value, options: [.prettyPrinted, .sortedKeys]
            )
        else {
            return String(describing: value)
        }
        return String(data: data, encoding: .utf8) ?? ""
    }

    private static func timestamp() -> String {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.dateFormat = "yyyyMMdd-HHmmss"
        return formatter.string(from: Date())
    }
}
