// Reachy.app's launcher: installs the robot software on first launch, runs `reachy dashboard`,
// opens the browser, and stops the server cleanly (robot asleep, serial port freed) on Quit.
//
// One small AppKit program, no Xcode project: `packaging/macos/build.sh` compiles it with swiftc.
//
// Layout it relies on (all made by build.sh):
//   Contents/Resources/bootstrap.sh   first-run install / update (prints "STEP <text>" lines)
//   Contents/Resources/uv/uv          pinned uv (universal)
//   Contents/Resources/payload/       the wheel, requirements.txt, defaults (see packaging/common/stage.py)
//
// Paths (each can be overridden by the environment, for tests):
//   ~/Library/Application Support/Reachy   venv, Python, uv cache, moves data   ($REACHY_APP_SUPPORT)
//   ~/Library/Logs/Reachy                  launcher.log, server.log             ($REACHY_LOG_DIR)
//   ~/.reachy                              settings, calibration.json, app.env  ($REACHY_HOME)
// $HOME is honoured, so a test can run the app against a scratch home folder.
//
// ~/.reachy/app.env holds optional KEY=VALUE lines passed to the server, e.g. REACHY_SIM=1 (no
// hardware), REACHY_PORT=8780 (first port to try), REACHY_CAMERA=1. The real environment wins.
// REACHY_NO_BROWSER=1 (environment only) starts everything but never opens the browser: for tests.

import Cocoa
import Darwin

// MARK: - paths and settings

struct Paths {
    let home: String
    let support: String
    let logs: String
    let reachyHome: String
    let resources: String

    init() {
        let env = ProcessInfo.processInfo.environment
        let home = env["HOME"].flatMap { $0.isEmpty ? nil : $0 } ?? NSHomeDirectory()
        self.home = home
        support = env["REACHY_APP_SUPPORT"] ?? home + "/Library/Application Support/Reachy"
        logs = env["REACHY_LOG_DIR"] ?? home + "/Library/Logs/Reachy"
        reachyHome = env["REACHY_HOME"] ?? home + "/.reachy"
        resources = Bundle.main.resourcePath ?? ""
    }

    var venvReachy: String { support + "/venv/bin/reachy" }
    var stateFile: String { support + "/server.json" }
    var serverLog: String { logs + "/server.log" }
    var launcherLog: String { logs + "/launcher.log" }
}

func readAppEnv(_ path: String) -> [String: String] {
    guard let text = try? String(contentsOfFile: path, encoding: .utf8) else { return [:] }
    var out: [String: String] = [:]
    for raw in text.split(whereSeparator: \.isNewline) {
        let line = raw.trimmingCharacters(in: .whitespaces)
        if line.isEmpty || line.hasPrefix("#") { continue }
        guard let eq = line.firstIndex(of: "=") else { continue }
        let key = line[..<eq].trimmingCharacters(in: .whitespaces)
        var value = line[line.index(after: eq)...].trimmingCharacters(in: .whitespaces)
        if value.count >= 2, let f = value.first, f == value.last, f == "\"" || f == "'" {
            value = String(value.dropFirst().dropLast())
        }
        if !key.isEmpty { out[key] = value }
    }
    return out
}

/// True when nothing listens on 127.0.0.1:port (also catches a server on all interfaces) and the
/// port can be bound the way uvicorn binds it (SO_REUSEADDR, so a just-stopped server's
/// TIME_WAIT connections do not move Reachy to another port and break bookmarks).
func portIsFree(_ port: Int) -> Bool {
    var addr = sockaddr_in()
    addr.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
    addr.sin_family = sa_family_t(AF_INET)
    addr.sin_port = in_port_t(UInt16(port).bigEndian)
    addr.sin_addr.s_addr = inet_addr("127.0.0.1")
    func withAddr(_ body: (UnsafePointer<sockaddr>, socklen_t) -> Int32) -> Int32 {
        withUnsafePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { body($0, socklen_t(MemoryLayout<sockaddr_in>.size)) }
        }
    }
    let probe = socket(AF_INET, SOCK_STREAM, 0)
    if probe < 0 { return false }
    let answered = withAddr { connect(probe, $0, $1) } == 0  // loopback: refused or accepted at once
    close(probe)
    if answered { return false }
    let fd = socket(AF_INET, SOCK_STREAM, 0)
    if fd < 0 { return false }
    defer { close(fd) }
    var one: Int32 = 1
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, socklen_t(MemoryLayout<Int32>.size))
    return withAddr { bind(fd, $0, $1) } == 0
}

func openPage(_ u: URL) {
    if ProcessInfo.processInfo.environment["REACHY_NO_BROWSER"] == "1" { return }
    NSWorkspace.shared.open(u)
}

func httpAnswers(_ url: URL, timeout: TimeInterval = 1.0) -> Bool {
    var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: timeout)
    req.httpMethod = "GET"
    let done = DispatchSemaphore(value: 0)
    var ok = false
    let task = URLSession.shared.dataTask(with: req) { _, resp, _ in
        ok = ((resp as? HTTPURLResponse)?.statusCode ?? 0) == 200
        done.signal()
    }
    task.resume()
    _ = done.wait(timeout: .now() + timeout + 0.5)
    task.cancel()
    return ok
}

// MARK: - log

final class Log {
    private let q = DispatchQueue(label: "log")
    private let handle: FileHandle?

    init(path: String) {
        Log.rotate(path)
        if !FileManager.default.fileExists(atPath: path) {  // (createFile would empty an existing one)
            FileManager.default.createFile(atPath: path, contents: nil)
        }
        handle = FileHandle(forWritingAtPath: path)
        handle?.seekToEndOfFile()
    }

    static func rotate(_ path: String, limit: Int = 5_000_000) {
        let fm = FileManager.default
        if let size = (try? fm.attributesOfItem(atPath: path))?[.size] as? Int, size > limit {
            try? fm.removeItem(atPath: path + ".1")
            try? fm.moveItem(atPath: path, toPath: path + ".1")
        }
    }

    func write(_ s: String) {
        let stamp = ISO8601DateFormatter().string(from: Date())
        q.sync { self.handle?.write("\(stamp) \(s)\n".data(using: .utf8)!) }  // sync: nothing lost at quit
    }
}

// MARK: - the small progress window

final class ProgressWindow {
    let window: NSWindow
    private let title = NSTextField(labelWithString: "Reachy")
    private let step = NSTextField(labelWithString: "")
    private let detail = NSTextField(labelWithString: "")
    private let bar = NSProgressIndicator()

    init() {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 460, height: 150),
                          styleMask: [.titled], backing: .buffered, defer: false)
        window.title = "Reachy"
        window.isReleasedWhenClosed = false
        let v = window.contentView!
        let icon = NSImageView(frame: NSRect(x: 20, y: 43, width: 64, height: 64))
        icon.image = NSApp.applicationIconImage
        v.addSubview(icon)
        title.font = .boldSystemFont(ofSize: 14)
        title.frame = NSRect(x: 100, y: 102, width: 340, height: 20)
        step.frame = NSRect(x: 100, y: 78, width: 340, height: 20)
        step.lineBreakMode = .byTruncatingTail
        bar.frame = NSRect(x: 100, y: 52, width: 340, height: 20)
        bar.style = .bar
        bar.isIndeterminate = true
        detail.frame = NSRect(x: 100, y: 22, width: 340, height: 16)
        detail.font = .systemFont(ofSize: 10)
        detail.textColor = .secondaryLabelColor
        detail.lineBreakMode = .byTruncatingTail
        for s in [title, step, bar, detail] as [NSView] { v.addSubview(s) }
    }

    func show(title t: String, step s: String) {
        title.stringValue = t
        step.stringValue = s
        detail.stringValue = ""
        bar.startAnimation(nil)
        if !window.isVisible { window.center() }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func setStep(_ s: String) { step.stringValue = s }
    func setDetail(_ s: String) { detail.stringValue = s }

    func hide() {
        bar.stopAnimation(nil)
        window.orderOut(nil)
    }
}

// MARK: - the app

final class AppDelegate: NSObject, NSApplicationDelegate {
    let paths = Paths()
    var log: Log!
    let progress = ProgressWindow()
    var lockFD: Int32 = -1

    var bootstrap: Process?
    var server: Process?
    var serverStdin: Pipe?
    var url: URL?
    var ready = false
    var quitting = false

    // --- start-up -------------------------------------------------------------------------

    func applicationDidFinishLaunching(_ note: Notification) {
        let fm = FileManager.default
        for d in [paths.support, paths.logs] {
            try? fm.createDirectory(atPath: d, withIntermediateDirectories: true)
        }
        log = Log(path: paths.launcherLog)
        buildMenu()
        log.write("launch \(Bundle.main.bundlePath) pid \(getpid())")

        // One instance per user: an flock that the OS drops when this process ends, even on a crash.
        lockFD = open(paths.support + "/launcher.lock", O_CREAT | O_RDWR, 0o644)
        if lockFD < 0 || flock(lockFD, LOCK_EX | LOCK_NB) != 0 {
            log.write("another Reachy is running: opening its page and leaving")
            openRunningInstance()
            NSApp.terminate(nil)
            return
        }
        start()
    }

    func openRunningInstance() {
        if let data = FileManager.default.contents(atPath: paths.stateFile),
           let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           let s = obj["url"] as? String, let u = URL(string: s) {
            openPage(u)
        }
        let me = ProcessInfo.processInfo.processIdentifier
        for app in NSRunningApplication.runningApplications(withBundleIdentifier: Bundle.main.bundleIdentifier ?? "")
        where app.processIdentifier != me {
            app.activate()
        }
    }

    func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let m = NSMenu(title: "Reachy")
        m.addItem(withTitle: "About Reachy", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        m.addItem(.separator())
        m.addItem(withTitle: "Open Reachy Dashboard", action: #selector(openDashboard), keyEquivalent: "o")
        m.addItem(withTitle: "Show Logs", action: #selector(showLogs), keyEquivalent: "l")
        m.addItem(.separator())
        m.addItem(withTitle: "Hide Reachy", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        m.addItem(.separator())
        m.addItem(withTitle: "Quit Reachy", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = m
        NSApp.mainMenu = main
    }

    func applicationDockMenu(_ sender: NSApplication) -> NSMenu? {
        let m = NSMenu()
        m.addItem(withTitle: "Open Reachy Dashboard", action: #selector(openDashboard), keyEquivalent: "")
        return m
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        openDashboard()  // Dock click or a second double-click: just show the page again
        return false
    }

    @objc func openDashboard() {
        if ready, let u = url { openPage(u) }
    }

    @objc func showLogs() {
        NSWorkspace.shared.open(URL(fileURLWithPath: paths.logs))
    }

    func serverEnv() -> [String: String] {
        var env = readAppEnv(paths.reachyHome + "/app.env")
        for (k, v) in ProcessInfo.processInfo.environment { env[k] = v }  // the real environment wins
        for k in ["VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "CONDA_PREFIX", "UV_PROJECT_ENVIRONMENT"] {
            env.removeValue(forKey: k)
        }
        env["HOME"] = paths.home
        env["REACHY_HOME"] = paths.reachyHome
        env["REACHY_APP_SUPPORT"] = paths.support
        env["REACHY_RESOURCES"] = paths.resources
        if env["REACHY_DATA"] == nil { env["REACHY_DATA"] = paths.support + "/data/hf" }
        if env["REACHY_CALIBRATION"] == nil { env["REACHY_CALIBRATION"] = paths.reachyHome + "/calibration.json" }
        env["PYTHONUNBUFFERED"] = "1"
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin" + ((env["PATH"]).map { ":" + $0 } ?? "")
        return env
    }

    func start() {
        ready = false
        DispatchQueue.global().async { self.runBootstrap() }
    }

    // --- 1. install or update ---------------------------------------------------------------

    func runBootstrap() {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/bash")
        p.arguments = [paths.resources + "/bootstrap.sh"]
        p.environment = serverEnv()
        let out = Pipe()
        p.standardOutput = out
        p.standardError = out
        p.standardInput = FileHandle.nullDevice
        var tail: [String] = []
        var buffer = Data()
        out.fileHandleForReading.readabilityHandler = { h in
            let chunk = h.availableData
            if chunk.isEmpty { return }
            buffer.append(chunk)
            while let nl = buffer.firstIndex(of: 0x0A) {
                let line = String(decoding: buffer[buffer.startIndex..<nl], as: UTF8.self)
                buffer.removeSubrange(buffer.startIndex...nl)
                self.log.write("bootstrap: \(line)")
                tail = Array((tail + [line]).suffix(15))
                DispatchQueue.main.async {
                    if line.hasPrefix("STEP ") {
                        self.progress.show(title: "Getting Reachy ready", step: String(line.dropFirst(5)))
                    } else if self.progress.window.isVisible, !line.isEmpty {
                        self.progress.setDetail(line)
                    }
                }
            }
        }
        bootstrap = p
        do {
            try p.run()
        } catch {
            log.write("bootstrap did not start: \(error)")
            DispatchQueue.main.async { self.failed(title: "Reachy could not start its installer.", info: "\(error)") }
            return
        }
        p.waitUntilExit()
        out.fileHandleForReading.readabilityHandler = nil
        bootstrap = nil
        if quitting { return }
        if p.terminationStatus != 0 {
            log.write("bootstrap failed (\(p.terminationStatus))")
            let last = tail.suffix(4).joined(separator: "\n")
            DispatchQueue.main.async {
                self.failed(title: "Reachy could not finish installing.",
                            info: "Check that this Mac is connected to the internet, then try again.\n\n\(last)")
            }
            return
        }
        startServer()
    }

    // --- 2. the server ----------------------------------------------------------------------

    func startServer() {
        let env = serverEnv()
        let sim = ["1", "true", "yes"].contains((env["REACHY_SIM"] ?? "").lowercased())
        var port = Int(env["REACHY_PORT"] ?? "") ?? 8780
        let first = port
        while !portIsFree(port) && port < first + 100 { port += 1 }
        let u = URL(string: "http://127.0.0.1:\(port)/")!
        url = u

        Log.rotate(paths.serverLog)
        if !FileManager.default.fileExists(atPath: paths.serverLog) {
            FileManager.default.createFile(atPath: paths.serverLog, contents: nil)
        }
        let logHandle = FileHandle(forWritingAtPath: paths.serverLog)
        logHandle?.seekToEndOfFile()
        logHandle?.write("\n=== \(Date()) starting on port \(port)\(sim ? " (simulated robot)" : "")\n".data(using: .utf8)!)

        let p = Process()
        p.executableURL = URL(fileURLWithPath: paths.venvReachy)
        p.arguments = ["dashboard", "--host", "127.0.0.1", "--port", String(port), "--exit-with-stdin"] + (sim ? ["--sim"] : [])
        p.environment = env
        p.currentDirectoryURL = URL(fileURLWithPath: paths.support)
        let stdin = Pipe()
        p.standardInput = stdin
        p.standardOutput = logHandle
        p.standardError = logHandle
        p.terminationHandler = { [weak self] proc in self?.serverExited(proc) }
        log.write("server: \(paths.venvReachy) \(p.arguments!.joined(separator: " "))")
        do {
            try p.run()
        } catch {
            DispatchQueue.main.async { self.failed(title: "Reachy could not start.", info: "\(error)") }
            return
        }
        server = p
        serverStdin = stdin

        // the first start compiles and imports a lot; later ones answer in a second or two
        let deadline = Date().addingTimeInterval(180)
        let info = u.appendingPathComponent("api/info")
        DispatchQueue.main.async {
            if self.progress.window.isVisible { self.progress.setStep("Starting Reachy…") }
        }
        while Date() < deadline && p.isRunning && !quitting {
            if httpAnswers(info) {
                ready = true
                let state: [String: Any] = ["url": u.absoluteString, "pid": Int(p.processIdentifier), "sim": sim]
                if let data = try? JSONSerialization.data(withJSONObject: state) {
                    FileManager.default.createFile(atPath: paths.stateFile, contents: data)
                }
                log.write("server ready at \(u)")
                DispatchQueue.main.async {
                    self.progress.hide()
                    openPage(u)
                }
                return
            }
            Thread.sleep(forTimeInterval: 0.3)
        }
        if quitting { return }
        if p.isRunning {  // never answered: stop it, then say so
            log.write("server did not answer in time")
            stopServer(wait: 10)
            DispatchQueue.main.async {
                self.failed(title: "Reachy took too long to start.", info: self.serverLogTail())
            }
        }
        // if it exited, serverExited() reports it
    }

    func serverExited(_ p: Process) {
        log.write("server exited (\(p.terminationStatus))")
        let wasReady = ready
        ready = false
        server = nil
        try? FileManager.default.removeItem(atPath: paths.stateFile)
        if quitting { return }
        let tail = serverLogTail()
        DispatchQueue.main.async {
            if tail.contains("No RP2040 found") {
                self.robotMissing()
            } else {
                self.failed(title: wasReady ? "Reachy stopped unexpectedly." : "Reachy could not start.", info: tail)
            }
        }
    }

    func serverLogTail(lines: Int = 6) -> String {
        guard let text = try? String(contentsOfFile: paths.serverLog, encoding: .utf8) else { return "" }
        let all = text.split(separator: "\n", omittingEmptySubsequences: true)
        // only this run's lines
        let start = all.lastIndex { $0.hasPrefix("=== ") }.map { all.index(after: $0) } ?? all.startIndex
        return all[start...].suffix(lines).joined(separator: "\n")
    }

    /// Close the server's stdin (it then shuts down and puts the robot to sleep), escalating to
    /// SIGTERM and SIGKILL if it does not finish in time. Blocks; call off the main thread.
    func stopServer(wait: TimeInterval = 15) {
        guard let p = server, p.isRunning else { return }
        log.write("stopping server (closing its stdin)")
        try? serverStdin?.fileHandleForWriting.close()
        func waitFor(_ t: TimeInterval) -> Bool {
            let end = Date().addingTimeInterval(t)
            while p.isRunning && Date() < end { Thread.sleep(forTimeInterval: 0.1) }
            return !p.isRunning
        }
        if waitFor(wait) { log.write("server stopped cleanly"); return }
        log.write("server still running: SIGTERM")
        p.terminate()
        if waitFor(5) { return }
        log.write("server still running: SIGKILL")
        kill(p.processIdentifier, SIGKILL)
        _ = waitFor(2)
    }

    // --- problems ---------------------------------------------------------------------------

    func robotMissing() {
        progress.hide()
        let a = NSAlert()
        a.messageText = "Reachy isn't connected."
        a.informativeText = "Plug the robot's USB cable into this Mac (the cable in the robot's foot), then click Try Again."
        a.addButton(withTitle: "Try Again")
        a.addButton(withTitle: "Quit")
        NSApp.activate(ignoringOtherApps: true)
        if a.runModal() == .alertFirstButtonReturn { start() } else { NSApp.terminate(nil) }
    }

    func failed(title: String, info: String) {
        progress.hide()
        let a = NSAlert()
        a.alertStyle = .warning
        a.messageText = title
        a.informativeText = info.isEmpty ? "See the log for details." : info
        a.addButton(withTitle: "Try Again")
        a.addButton(withTitle: "Show Log")
        a.addButton(withTitle: "Quit")
        NSApp.activate(ignoringOtherApps: true)
        switch a.runModal() {
        case .alertFirstButtonReturn: start()
        case .alertSecondButtonReturn:
            showLogs()
            failed(title: title, info: info)
        default: NSApp.terminate(nil)
        }
    }

    // --- quitting -----------------------------------------------------------------------------

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if quitting { return .terminateLater }
        quitting = true
        let busy = (server?.isRunning ?? false) || (bootstrap?.isRunning ?? false)
        if !busy { return .terminateNow }
        if server?.isRunning ?? false {
            progress.show(title: "Reachy is going to sleep…", step: "Stopping the robot safely")
        }
        DispatchQueue.global().async {
            if let b = self.bootstrap, b.isRunning {
                self.log.write("quit during install: stopping the installer")
                b.terminate()
                b.waitUntilExit()
            }
            self.stopServer()
            try? FileManager.default.removeItem(atPath: self.paths.stateFile)
            self.log.write("quit")
            DispatchQueue.main.async { NSApp.reply(toApplicationShouldTerminate: true) }
        }
        return .terminateLater
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
