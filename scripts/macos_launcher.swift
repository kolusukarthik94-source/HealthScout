import AppKit
import Foundation
import Darwin

// The bundle stays alongside main.py. Every process is launched directly with
// arguments, never through a shell. Stop only signals the child this app owns.
final class Launcher: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private var window: NSWindow!
    private let status = NSTextField(wrappingLabelWithString: "Getting ready…")
    private let address = NSTextField(labelWithString: "Your local classroom demo")
    private var startButton: NSButton!
    private var stopButton: NSButton!
    private var browserButton: NSButton!
    private var pythonButton: NSButton!
    private var process: Process?
    private var output: FileHandle?
    private var runDirectory: URL?
    private var timer: Timer?
    private var serverURL: URL?
    private var stopping = false
    private var quitting = false
    private var timedOut = false
    private var startedAt = Date()
    private let root = Bundle.main.bundleURL.deletingLastPathComponent()
    private var configuration: URL { root.appendingPathComponent(".healthscout-python") }
    private var logURL: URL { root.appendingPathComponent("logs/launcher.log") }

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        let menu = NSMenu()
        let item = NSMenuItem()
        let submenu = NSMenu()
        submenu.addItem(withTitle: "Quit HealthScout", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.submenu = submenu
        menu.addItem(item)
        NSApp.mainMenu = menu

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 540, height: 310),
                          styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
        window.title = "HealthScout"
        window.isReleasedWhenClosed = false
        window.delegate = self
        let title = NSTextField(labelWithString: "HealthScout")
        title.font = .systemFont(ofSize: 29, weight: .bold)
        status.font = .systemFont(ofSize: 14)
        status.maximumNumberOfLines = 4
        status.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        address.textColor = .secondaryLabelColor
        address.font = .monospacedSystemFont(ofSize: 12, weight: .regular)
        address.lineBreakMode = .byTruncatingMiddle
        startButton = button("Start", #selector(start))
        stopButton = button("Stop", #selector(stop))
        browserButton = button("Open Browser", #selector(openBrowser))
        pythonButton = button("Choose Python…", #selector(choosePython))
        let primary = NSStackView(views: [startButton, stopButton, browserButton])
        primary.spacing = 10
        let secondary = NSStackView(views: [button("Project Files", #selector(showFiles)),
                                          button("View Log", #selector(showLog)), pythonButton])
        secondary.spacing = 10
        let note = NSTextField(wrappingLabelWithString: "Closing this window stops its server. Keep the app in your project folder.")
        note.font = .systemFont(ofSize: 12)
        note.textColor = .secondaryLabelColor
        let stack = NSStackView(views: [title, status, address, primary, secondary, note])
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 17
        stack.translatesAutoresizingMaskIntoConstraints = false
        window.contentView!.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: window.contentView!.leadingAnchor, constant: 28),
            stack.trailingAnchor.constraint(equalTo: window.contentView!.trailingAnchor, constant: -28),
            stack.topAnchor.constraint(equalTo: window.contentView!.topAnchor, constant: 25),
            status.widthAnchor.constraint(equalTo: stack.widthAnchor),
            note.widthAnchor.constraint(equalTo: stack.widthAnchor)
        ])
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        updateControls()
        start()
    }

    private func button(_ title: String, _ action: Selector) -> NSButton {
        let result = NSButton(title: title, target: self, action: action)
        result.bezelStyle = .rounded
        return result
    }

    private func pythonURL() -> URL? {
        // A project-local environment is portable; the configured path is local
        // to this Mac and is deliberately omitted from submission archives.
        var paths: [String] = []
        if let chosen = try? String(contentsOf: configuration, encoding: .utf8) {
            paths.append(chosen.trimmingCharacters(in: .whitespacesAndNewlines))
        }
        paths += [root.appendingPathComponent(".venv/bin/python").path,
                  root.appendingPathComponent("venv/bin/python").path]
        return paths.first(where: { FileManager.default.isExecutableFile(atPath: $0) })
            .map { URL(fileURLWithPath: $0) }
    }

    @objc private func start() {
        guard process == nil else { return }
        guard FileManager.default.fileExists(atPath: root.appendingPathComponent("main.py").path) else {
            status.stringValue = "Move HealthScout.app into the project folder containing main.py, then reopen it."
            return
        }
        guard let python = pythonURL() else {
            status.stringValue = "Choose Python 3.12 from an environment with requirements.txt installed, or create a .venv in this folder. See SETUP.md."
            return
        }
        do {
            let fm = FileManager.default
            let run = fm.temporaryDirectory.appendingPathComponent("healthscout-\(UUID().uuidString)", isDirectory: true)
            try fm.createDirectory(at: run, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
            runDirectory = run
            try fm.createDirectory(at: logURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            // Rotate only this launcher's own log. Application logs are separate.
            let oldLog = logURL.appendingPathExtension("previous")
            if fm.fileExists(atPath: oldLog.path) { try fm.removeItem(at: oldLog) }
            if fm.fileExists(atPath: logURL.path) { try fm.moveItem(at: logURL, to: oldLog) }
            guard fm.createFile(atPath: logURL.path, contents: nil, attributes: [.posixPermissions: 0o600]) else {
                throw NSError(domain: "HealthScout", code: 1, userInfo: [NSLocalizedDescriptionKey: "Cannot create the launcher log. Check folder permissions."])
            }
            output = try FileHandle(forWritingTo: logURL)
            let child = Process()
            child.executableURL = python
            child.arguments = ["-u", root.appendingPathComponent("scripts/launcher_server.py").path,
                               "--ready-file", run.appendingPathComponent("ready.json").path]
            child.currentDirectoryURL = root
            var environment = ProcessInfo.processInfo.environment
            environment["PYTHONUNBUFFERED"] = "1"
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            environment["MPLCONFIGDIR"] = root.appendingPathComponent("logs/matplotlib-cache").path
            child.environment = environment
            child.standardOutput = output
            child.standardError = output
            child.standardInput = FileHandle.nullDevice
            child.terminationHandler = { [weak self] child in
                DispatchQueue.main.async { self?.didExit(child) }
            }
            process = child
            stopping = false
            timedOut = false
            serverURL = nil
            startedAt = Date()
            status.stringValue = "Starting HealthScout… Your browser will open when it is ready."
            address.stringValue = "Local access only · 127.0.0.1"
            try child.run()
            timer = Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { [weak self] _ in self?.checkReady() }
            updateControls()
        } catch {
            process = nil
            cleanRun()
            status.stringValue = "Could not launch Python: \(error.localizedDescription)"
            updateControls()
        }
    }

    private func checkReady() {
        guard let child = process, child.isRunning, !stopping, let run = runDirectory else { return }
        if let data = try? Data(contentsOf: run.appendingPathComponent("ready.json")),
           let json = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any],
           (json["pid"] as? Int) == Int(child.processIdentifier),
           let value = json["url"] as? String, let url = URL(string: value),
           url.scheme == "http", url.host == "127.0.0.1", let port = url.port, (1...65535).contains(port) {
            timer?.invalidate()
            timer = nil
            serverURL = url
            status.stringValue = "HealthScout is running. Use Stop when you finish."
            address.stringValue = url.absoluteString
            updateControls()
            openBrowser()
        } else if Date().timeIntervalSince(startedAt) > 60 {
            timedOut = true
            stop()
        }
    }

    @objc private func stop() {
        guard let child = process, !stopping else { return }
        stopping = true
        timer?.invalidate()
        timer = nil
        serverURL = nil
        status.stringValue = "Stopping HealthScout…"
        updateControls()
        if child.isRunning { child.terminate() }
        // The captured Process must still be our current child before escalation.
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self, weak child] in
            guard let self = self, let child = child, self.process === child, child.isRunning else { return }
            kill(child.processIdentifier, SIGKILL)
        }
    }

    private func didExit(_ child: Process) {
        guard process === child else { return }
        let requested = stopping
        process = nil
        serverURL = nil
        cleanRun()
        if timedOut {
            status.stringValue = "Startup took too long. View Log for details, then try Start again."
        } else if requested {
            status.stringValue = "HealthScout is stopped. Click Start to open it again."
        } else {
            status.stringValue = "The server exited (code \(child.terminationStatus)). View Log for details. Check Python and requirements.txt."
        }
        address.stringValue = "Your local classroom demo"
        stopping = false
        updateControls()
        if quitting { NSApp.reply(toApplicationShouldTerminate: true) }
    }

    private func cleanRun() {
        timer?.invalidate()
        timer = nil
        try? output?.close()
        output = nil
        if let run = runDirectory { try? FileManager.default.removeItem(at: run) }
        runDirectory = nil
    }

    private func updateControls() {
        startButton?.isEnabled = process == nil
        stopButton?.isEnabled = process != nil && !stopping
        browserButton?.isEnabled = serverURL != nil && !stopping
        pythonButton?.isEnabled = process == nil
    }

    @objc private func openBrowser() {
        if let url = serverURL, !NSWorkspace.shared.open(url) {
            status.stringValue = "HealthScout is running. Open the address below in your browser."
        }
    }

    @objc private func showFiles() { NSWorkspace.shared.open(root) }
    @objc private func showLog() {
        if FileManager.default.fileExists(atPath: logURL.path) {
            NSWorkspace.shared.open(logURL)
        } else {
            status.stringValue = "No launcher log yet. Choose Python, then click Start."
        }
    }

    @objc private func choosePython() {
        let panel = NSOpenPanel()
        panel.title = "Choose Python 3.12 with HealthScout dependencies installed"
        panel.prompt = "Use Python"
        panel.showsHiddenFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.directoryURL = root
        // Preserve the venv path: resolving the python symlink would lose it.
        panel.resolvesAliases = false
        panel.beginSheetModal(for: window) { [weak self] response in
            guard let self = self, response == .OK, let url = panel.url else { return }
            guard FileManager.default.isExecutableFile(atPath: url.path) else {
                self.status.stringValue = "Select the Python executable inside your environment's bin folder."
                return
            }
            do {
                try (url.path + "\n").write(to: self.configuration, atomically: true, encoding: .utf8)
                self.start()
            } catch {
                self.status.stringValue = "Could not save the Python choice: \(error.localizedDescription)"
            }
        }
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool { NSApp.terminate(nil); return false }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard process != nil else { return .terminateNow }
        quitting = true
        stop()
        return .terminateLater
    }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }
}

let application = NSApplication.shared
let delegate = Launcher()
application.delegate = delegate
application.run()
