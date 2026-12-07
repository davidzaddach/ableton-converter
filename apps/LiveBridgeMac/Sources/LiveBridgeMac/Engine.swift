// Engine discovery and execution for the LiveBridge macOS alpha.
//
// The app deliberately stays a thin shell around the existing Python
// conversion engine.  No conversion logic is reimplemented in Swift.

import Foundation

enum EngineError: LocalizedError {
    case notFound
    case launchFailed(String)
    case timedOut(TimeInterval)

    var errorDescription: String? {
        switch self {
        case .notFound:
            return """
            The LiveBridge Python engine was not found. Build or run the app from \
            the repository checkout, or set LIVEBRIDGE_ENGINE to the livebridge \
            executable.
            """
        case .launchFailed(let message):
            return "Could not start the engine: \(message)"
        case .timedOut(let seconds):
            return "The engine did not finish within \(Int(seconds)) seconds."
        }
    }
}

struct EngineRun {
    let exitCode: Int32
    let stdout: String
    let stderr: String
}

struct Engine {
    let executable: URL
    let prefixArguments: [String]
    let workingDirectory: URL
    let projectRoot: URL?

    var displayPath: String {
        executable.path
    }

    /// Locate the engine in this order:
    /// 1. `LIVEBRIDGE_ENGINE` (path to an executable),
    /// 2. `Contents/Resources/engine/livebridge` inside the app bundle,
    /// 3. the repository checkout that contains the app bundle,
    /// 4. `livebridge` on PATH,
    /// 5. `uv run --project <repo> livebridge` as a fallback.
    static func locate() -> Engine? {
        let environment = ProcessInfo.processInfo.environment
        let fileManager = FileManager.default

        if let override = environment["LIVEBRIDGE_ENGINE"], !override.isEmpty {
            let url = URL(fileURLWithPath: override)
            if fileManager.isExecutableFile(atPath: url.path) {
                let root = repoRoot(startingAt: url.deletingLastPathComponent())
                return Engine(
                    executable: url,
                    prefixArguments: [],
                    workingDirectory: root ?? url.deletingLastPathComponent(),
                    projectRoot: root
                )
            }
        }

        if let resources = Bundle.main.resourceURL {
            let bundled = resources.appendingPathComponent("engine/livebridge")
            if fileManager.isExecutableFile(atPath: bundled.path) {
                return Engine(
                    executable: bundled,
                    prefixArguments: [],
                    workingDirectory: bundled.deletingLastPathComponent(),
                    projectRoot: nil
                )
            }
        }

        let candidates = [
            Bundle.main.bundleURL,
            URL(fileURLWithPath: FileManager.default.currentDirectoryPath),
        ]
        for candidate in candidates {
            guard let root = repoRoot(startingAt: candidate) else { continue }
            let engine = root.appendingPathComponent(".venv/bin/livebridge")
            if fileManager.isExecutableFile(atPath: engine.path) {
                return Engine(
                    executable: engine,
                    prefixArguments: [],
                    workingDirectory: root,
                    projectRoot: root
                )
            }
            if let uv = executableOnPath("uv") {
                return Engine(
                    executable: uv,
                    prefixArguments: [
                        "run", "--project", root.path, "livebridge",
                    ],
                    workingDirectory: root,
                    projectRoot: root
                )
            }
        }

        if let engine = executableOnPath("livebridge") {
            return Engine(
                executable: engine,
                prefixArguments: [],
                workingDirectory: URL(fileURLWithPath: FileManager.default.currentDirectoryPath),
                projectRoot: nil
            )
        }
        return nil
    }

    func run(_ arguments: [String], timeout: TimeInterval = 900) throws -> EngineRun {
        let fileManager = FileManager.default
        let scratch = fileManager.temporaryDirectory
            .appendingPathComponent("livebridge-engine-\(UUID().uuidString)", isDirectory: true)
        try fileManager.createDirectory(at: scratch, withIntermediateDirectories: true)
        defer { try? fileManager.removeItem(at: scratch) }

        let stdoutURL = scratch.appendingPathComponent("stdout")
        let stderrURL = scratch.appendingPathComponent("stderr")
        fileManager.createFile(atPath: stdoutURL.path, contents: nil)
        fileManager.createFile(atPath: stderrURL.path, contents: nil)
        let stdoutHandle = try FileHandle(forWritingTo: stdoutURL)
        let stderrHandle = try FileHandle(forWritingTo: stderrURL)

        let process = Process()
        process.executableURL = executable
        process.arguments = prefixArguments + arguments
        process.currentDirectoryURL = workingDirectory
        var environment = ProcessInfo.processInfo.environment
        environment["PYTHONUNBUFFERED"] = "1"
        if let root = projectRoot {
            let source = root.appendingPathComponent("src").path
            if let existing = environment["PYTHONPATH"], !existing.isEmpty {
                environment["PYTHONPATH"] = "\(source):\(existing)"
            } else {
                environment["PYTHONPATH"] = source
            }
        }
        process.environment = environment
        process.standardOutput = stdoutHandle
        process.standardError = stderrHandle

        let finished = DispatchSemaphore(value: 0)
        process.terminationHandler = { _ in finished.signal() }

        do {
            try process.run()
        } catch {
            stdoutHandle.closeFile()
            stderrHandle.closeFile()
            throw EngineError.launchFailed(error.localizedDescription)
        }

        if finished.wait(timeout: .now() + timeout) == .timedOut {
            process.terminate()
            _ = finished.wait(timeout: .now() + 5)
            stdoutHandle.closeFile()
            stderrHandle.closeFile()
            throw EngineError.timedOut(timeout)
        }

        stdoutHandle.closeFile()
        stderrHandle.closeFile()
        let stdout = (try? String(contentsOf: stdoutURL, encoding: .utf8)) ?? ""
        let stderr = (try? String(contentsOf: stderrURL, encoding: .utf8)) ?? ""
        return EngineRun(exitCode: process.terminationStatus, stdout: stdout, stderr: stderr)
    }

    private static func repoRoot(startingAt url: URL) -> URL? {
        let fileManager = FileManager.default
        var current = url.standardizedFileURL
        for _ in 0..<12 {
            let project = current.appendingPathComponent("pyproject.toml")
            let source = current.appendingPathComponent("src/livebridge")
            var isDirectory: ObjCBool = false
            if fileManager.fileExists(atPath: project.path, isDirectory: &isDirectory),
               fileManager.fileExists(atPath: source.path, isDirectory: &isDirectory),
               isDirectory.boolValue {
                return current
            }
            let parent = current.deletingLastPathComponent()
            if parent.path == current.path {
                break
            }
            current = parent
        }
        return nil
    }

    private static func executableOnPath(_ name: String) -> URL? {
        guard let path = ProcessInfo.processInfo.environment["PATH"] else { return nil }
        for directory in path.split(separator: ":") {
            let candidate = URL(fileURLWithPath: String(directory))
                .appendingPathComponent(name)
            if FileManager.default.isExecutableFile(atPath: candidate.path) {
                return candidate
            }
        }
        return nil
    }
}
