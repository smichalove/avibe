import AVFoundation
import SwiftUI
import UIKit
import WebKit

/// Temporary walk-only host for `probe/ios-walk-100`.
/// Wraps the real `WebViewController` (zero copy of App code) against a loopback
/// instance URL (`AVIBE_WALK_ORIGIN`) and answers read-only DOM/pasteboard/hold
/// inspection queries from the runner coordinator (`AVIBE_WALK_COORD_PORT`) using
/// `.defaultClient` content world so neither `.page` nor `avibe.selectionEnd` is touched.
@MainActor
struct WalkHostView: UIViewControllerRepresentable {
    let originURL: URL

    func makeUIViewController(context: Context) -> WalkHostController {
        WalkHostController(originURL: originURL)
    }

    func updateUIViewController(_ uiViewController: WalkHostController, context: Context) {}
}

@MainActor
final class WalkHostController: UIViewController {
    private let originURL: URL
    private var webViewController: WebViewController?
    private var pollTimer: Timer?
    private var sampleTimer: Timer?
    private var sampleJS: String?
    private var samples: [[String: Any]] = []
    private var lastCmdId = 0
    private var busy = false
    private let coordPort: Int

    init(originURL: URL) {
        self.originURL = originURL
        if let raw = ProcessInfo.processInfo.environment["AVIBE_WALK_COORD_PORT"], let parsed = Int(raw) {
            self.coordPort = parsed
        } else {
            self.coordPort = 18782
        }
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Programmatic walk host")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        UserDefaults.standard.removeObject(forKey: NativeHoldTimings.key)
        UserDefaults.standard.removeObject(forKey: NativeHoldTaps.key)
        AVAudioApplication.requestRecordPermission { _ in }

        guard let origin = WebOrigin(url: originURL, requiresHTTPS: false) else {
            preconditionFailure("Invalid walk origin: \(originURL)")
        }

        let controller = WebViewController(
            instanceOrigin: origin,
            websiteDataStore: .nonPersistent(),
            instanceName: { "WalkInstance" },
            didStartLoading: {},
            didFinishLoading: {},
            didFailLoading: {}
        )
        addChild(controller)
        controller.view.frame = view.bounds
        controller.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(controller.view)
        controller.didMove(toParent: self)
        self.webViewController = controller

        pollTimer = Timer.scheduledTimer(withTimeInterval: 0.08, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated {
                self?.pollOnce()
            }
        }
    }

    private func primaryWebView() -> WKWebView? {
        guard let root = webViewController?.view else { return nil }
        return Self.findWebView(in: root)
    }

    private static func findWebView(in view: UIView) -> WKWebView? {
        if let wv = view as? WKWebView { return wv }
        for sub in view.subviews {
            if let found = findWebView(in: sub) { return found }
        }
        return nil
    }

    private func pollOnce() {
        guard !busy else { return }
        guard let url = URL(string: "http://127.0.0.1:\(coordPort)/cmd?after=\(lastCmdId)") else { return }
        busy = true
        URLSession.shared.dataTask(with: url) { [weak self] data, _, _ in
            DispatchQueue.main.async {
                guard let self else { return }
                guard
                    let data,
                    let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                    let cmd = obj["cmd"] as? [String: Any],
                    let cmdId = cmd["cmdId"] as? Int,
                    let action = cmd["action"] as? String
                else {
                    self.busy = false
                    return
                }
                self.lastCmdId = cmdId
                let params = cmd["params"] as? [String: Any] ?? [:]
                self.handleCommand(cmdId: cmdId, action: action, params: params)
            }
        }.resume()
    }

    private func ack(cmdId: Int, result: Any) {
        guard let url = URL(string: "http://127.0.0.1:\(coordPort)/ack") else {
            busy = false
            return
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["cmdId": cmdId, "result": result])
        URLSession.shared.dataTask(with: req) { [weak self] _, _, _ in
            DispatchQueue.main.async {
                self?.busy = false
            }
        }.resume()
    }

    private func handleCommand(cmdId: Int, action: String, params: [String: Any]) {
        switch action {
        case "ping":
            let wv = primaryWebView()
            let frame = wv.map { $0.convert($0.bounds, to: nil) } ?? .zero
            ack(cmdId: cmdId, result: [
                "ok": wv != nil,
                "url": wv?.url?.absoluteString ?? "",
                "originX": Double(frame.origin.x),
                "originY": Double(frame.origin.y),
                "width": Double(frame.size.width),
                "height": Double(frame.size.height),
                "presented": webViewController?.presentedViewController != nil,
            ])

        case "eval":
            guard let wv = primaryWebView(), let js = params["js"] as? String else {
                ack(cmdId: cmdId, result: ["ok": false, "error": "no webview or js"])
                return
            }
            // Isolated `.defaultClient` world: shares DOM, never touches `.page` or `avibe.selectionEnd`.
            wv.evaluateJavaScript(js, in: nil, in: .defaultClient) { [weak self] res in
                MainActor.assumeIsolated {
                    switch res {
                    case .success(let val):
                        let text: String
                        if let s = val as? String {
                            text = s
                        } else if let n = val as? NSNumber {
                            text = n.stringValue
                        } else {
                            text = ""
                        }
                        self?.ack(cmdId: cmdId, result: ["ok": true, "value": text])
                    case .failure(let err):
                        self?.ack(cmdId: cmdId, result: ["ok": false, "error": err.localizedDescription])
                    }
                }
            }

        case "start_sel_sample":
            sampleTimer?.invalidate()
            samples.removeAll()
            sampleJS = params["js"] as? String
            sampleTimer = Timer.scheduledTimer(withTimeInterval: 0.030, repeats: true) { [weak self] _ in
                MainActor.assumeIsolated {
                    guard let self, let wv = self.primaryWebView(), let js = self.sampleJS else { return }
                    let tsMs = (Date().timeIntervalSince1970 * 1000.0).rounded()
                    wv.evaluateJavaScript(js, in: nil, in: .defaultClient) { [weak self] res in
                        MainActor.assumeIsolated {
                            if case .success(let val) = res, let s = val as? String {
                                self?.samples.append(["ms": tsMs, "v": s])
                            }
                        }
                    }
                }
            }
            ack(cmdId: cmdId, result: ["ok": true])

        case "stop_sel_sample":
            sampleTimer?.invalidate()
            sampleTimer = nil
            let out = samples
            samples.removeAll()
            ack(cmdId: cmdId, result: ["ok": true, "samples": out])

        case "pasteboard_read":
            ack(cmdId: cmdId, result: [
                "ok": true,
                "string": UIPasteboard.general.string ?? "",
            ])

        case "pasteboard_set":
            let text = params["text"] as? String ?? ""
            UIPasteboard.general.string = text
            ack(cmdId: cmdId, result: ["ok": true])

        case "hold_timings":
            ack(cmdId: cmdId, result: [
                "ok": true,
                "followsPress": NativeHoldCapture.shared.followsPress,
                "lines": NativeHoldTimings.lines,
            ])

        case "popup_state":
            let presented = webViewController?.presentedViewController != nil
            ack(cmdId: cmdId, result: ["ok": true, "presented": presented])

        default:
            ack(cmdId: cmdId, result: ["ok": false, "error": "unknown action \(action)"])
        }
    }
}
