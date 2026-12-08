// App entry point, menu and headless self-test for the macOS alpha bundle.

import AppKit
import SwiftUI

@main
struct LiveBridgeMain {
    static func main() {
        if CommandLine.arguments.contains("--self-test")
            || CommandLine.arguments.contains("--engine-smoke") {
            SelfTest.run()
        }
        let application = NSApplication.shared
        let delegate = AppDelegate()
        application.delegate = delegate
        application.setActivationPolicy(.regular)
        application.run()
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    private var window: NSWindow?
    private var model: AppModel?
    private var pendingURLs: [URL] = []

    func applicationDidFinishLaunching(_ notification: Notification) {
        let model = AppModel()
        self.model = model
        if !pendingURLs.isEmpty {
            model.add(urls: pendingURLs)
            pendingURLs.removeAll()
        }

        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 1060, height: 720),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "LiveBridge Alpha"
        window.minSize = NSSize(width: 980, height: 640)
        window.contentView = NSHostingView(rootView: ContentView(model: model))
        if let screen = NSScreen.screens.first {
            let visible = screen.visibleFrame
            let width = min(1060, visible.width - 40)
            let height = min(720, visible.height - 40)
            window.setFrame(
                NSRect(
                    x: visible.midX - width / 2,
                    y: visible.midY - height / 2,
                    width: width,
                    height: height
                ),
                display: false
            )
        } else {
            window.center()
        }
        window.makeKeyAndOrderFront(nil)
        self.window = window

        buildMenu(model: model)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }

    func application(_ application: NSApplication, open urls: [URL]) {
        if let model {
            model.add(urls: urls)
        } else {
            // LaunchServices can deliver open events before the model exists.
            pendingURLs.append(contentsOf: urls)
        }
    }

    private func buildMenu(model: AppModel) {
        let mainMenu = NSMenu()

        let appMenuItem = NSMenuItem()
        mainMenu.addItem(appMenuItem)
        let appMenu = NSMenu()
        appMenuItem.submenu = appMenu

        let about = NSMenuItem(
            title: "About LiveBridge Alpha",
            action: #selector(showAbout(_:)),
            keyEquivalent: ""
        )
        about.target = self
        appMenu.addItem(about)
        appMenu.addItem(.separator())

        let hide = NSMenuItem(
            title: "Hide LiveBridge Alpha", action: #selector(NSApplication.hide(_:)),
            keyEquivalent: "h"
        )
        appMenu.addItem(hide)
        appMenu.addItem(.separator())

        let quit = NSMenuItem(
            title: "Quit LiveBridge Alpha", action: #selector(NSApplication.terminate(_:)),
            keyEquivalent: "q"
        )
        appMenu.addItem(quit)

        let fileMenuItem = NSMenuItem()
        mainMenu.addItem(fileMenuItem)
        let fileMenu = NSMenu(title: "File")
        fileMenuItem.submenu = fileMenu

        let addFiles = NSMenuItem(
            title: "Add Files…", action: #selector(addFiles(_:)), keyEquivalent: "o"
        )
        addFiles.target = self
        fileMenu.addItem(addFiles)

        let reports = NSMenuItem(
            title: "Show Reports Folder", action: #selector(showReports(_:)),
            keyEquivalent: "r"
        )
        reports.keyEquivalentModifierMask = [.command, .shift]
        reports.target = self
        fileMenu.addItem(reports)
        fileMenu.addItem(.separator())

        let close = NSMenuItem(
            title: "Close Window", action: #selector(NSWindow.performClose(_:)),
            keyEquivalent: "w"
        )
        fileMenu.addItem(close)

        let projectMenuItem = NSMenuItem()
        mainMenu.addItem(projectMenuItem)
        let projectMenu = NSMenu(title: "Project")
        projectMenuItem.submenu = projectMenu

        let dryRun = NSMenuItem(
            title: "Dry Run All", action: #selector(dryRunAll(_:)), keyEquivalent: "d"
        )
        dryRun.target = self
        projectMenu.addItem(dryRun)

        let convert = NSMenuItem(
            title: "Convert All", action: #selector(convertAll(_:)), keyEquivalent: "\r"
        )
        convert.keyEquivalentModifierMask = [.command]
        convert.target = self
        projectMenu.addItem(convert)

        NSApp.mainMenu = mainMenu
    }

    @objc private func showAbout(_ sender: Any?) {
        NSApp.orderFrontStandardAboutPanel(options: [
            .applicationName: "LiveBridge Alpha",
            .applicationVersion: "0.1.0-alpha",
            .version: "0.1.0-alpha",
            .credits: NSAttributedString(
                string: "Local-first Live 13 → Live 12 converter. "
                    + "Alpha build; not a compatibility guarantee. "
                    + "Original projects are never overwritten."
            ),
        ])
    }

    @objc private func addFiles(_ sender: Any?) {
        model?.chooseFiles()
    }

    @objc private func dryRunAll(_ sender: Any?) {
        model?.dryRunAll()
    }

    @objc private func convertAll(_ sender: Any?) {
        model?.requestConvertAll()
    }

    @objc private func showReports(_ sender: Any?) {
        model?.openReportsFolder()
    }
}

enum SelfTest {
    static func run() -> Never {
        let arguments = CommandLine.arguments
        if let index = arguments.firstIndex(of: "--engine-smoke"),
           index + 1 < arguments.count {
            runEngineSmoke(path: arguments[index + 1])
        }
        if let index = arguments.firstIndex(of: "--engine-smoke") {
            emit(["ok": false, "error": "--engine-smoke needs a file path"], code: 2)
        }

        var payload: [String: Any] = [:]
        if let engine = Engine.locate() {
            let run = try? engine.run(["--version"], timeout: 60)
            let version = (run?.stdout ?? "")
                .trimmingCharacters(in: .whitespacesAndNewlines)
            payload = [
                "ok": run?.exitCode == 0,
                "engine": engine.executable.path,
                "root": engine.projectRoot?.path ?? "",
                "working_directory": engine.workingDirectory.path,
                "version": version,
                "live12": AppModel.live12Application()?.path ?? "",
            ]
        } else {
            payload = ["ok": false, "error": "engine not found"]
        }
        emit(payload, code: (payload["ok"] as? Bool) == true ? 0 : 2)
    }

    /// Exercises the exact worker used by the UI: dry run, then strict
    /// conversion of a caller-provided disposable copy.
    private static func runEngineSmoke(path: String) -> Never {
        var payload: [String: Any] = ["file": path, "ok": false]
        guard let engine = Engine.locate() else {
            payload["error"] = "engine not found"
            emit(payload, code: 2)
        }
        let reportsRoot = FileManager.default.temporaryDirectory
            .appendingPathComponent("livebridge-smoke-\(UUID().uuidString)")
        let worker = EngineWorker(
            engine: engine,
            mode: "strict",
            template: nil,
            reportsRoot: reportsRoot
        )
        let file = URL(fileURLWithPath: path)
        let dryRun = worker.perform(.dryRun, file: file)
        payload["dry_run_status"] = dryRun.status.rawValue
        payload["dry_run_message"] = dryRun.message
        payload["dry_run_report"] = dryRun.reportPath ?? ""

        guard dryRun.status == .ready else {
            emit(payload, code: 3)
        }

        let conversion = worker.perform(.convert, file: file)
        payload["convert_status"] = conversion.status.rawValue
        payload["convert_message"] = conversion.message
        payload["output_path"] = conversion.outputPath ?? ""
        payload["report_path"] = conversion.reportPath ?? ""
        payload["ok"] = conversion.status == .converted
        emit(payload, code: conversion.status == .converted ? 0 : 3)
    }

    private static func emit(_ payload: [String: Any], code: Int32) -> Never {
        let data =
            (try? JSONSerialization.data(
                withJSONObject: payload, options: [.prettyPrinted, .sortedKeys]
            )) ?? Data()
        FileHandle.standardOutput.write(data)
        FileHandle.standardOutput.write(Data("\n".utf8))
        exit(code)
    }
}
