import Foundation
import XCTest

@_silgen_name("WalkSynthesizeLongPressDrag")
private func WalkSynthesizeLongPressDrag(
    _ startX: Double, _ pressY: Double,
    _ endX: Double, _ dragY: Double,
    _ holdBeforeMoveSec: Double,
    _ stepPt: Double, _ stepSec: Double,
    _ endHoldSec: Double,
    _ orientationRaw: Int32
) -> Int32

@_silgen_name("WalkSynthesizeHold")
private func WalkSynthesizeHold(
    _ x: Double, _ y: Double,
    _ durationSec: Double,
    _ orientationRaw: Int32
) -> Int32

/// Real-chat walk of build 100.1 (`15dc83a5`) through the real `Avibe.app` +
/// `WebViewController` against a local loopback Avibe instance (23602 + 23611).
final class Walk100UITests: XCTestCase {
    private var appPort: Int = 18781
    private var coordPort: Int = 18782
    private var app: XCUIApplication!
    private var wvOriginX: Double = 0
    private var wvOriginY: Double = 0

    override func setUp() {
        super.setUp()
        continueAfterFailure = true
        if let raw = ProcessInfo.processInfo.environment["WALK_APP_PORT"], let v = Int(raw) { appPort = v }
        if let raw = ProcessInfo.processInfo.environment["WALK_COORD_PORT"], let v = Int(raw) { coordPort = v }
    }

    func testRealChatWalk100() {
        launchWalkApp(guardOff: false)

        // ============================================================
        // STEP a: Open the page: the list, then a chat
        // ============================================================
        log("=== STEP a: LIST -> CHAT ===")
        let shellLoaded = waitUntil(timeout: 35) {
            self.evalJSON("""
            (() => {
              const inbox = document.querySelector('a[href="/inbox"]');
              const txt = document.body ? document.body.innerText : '';
              return JSON.stringify({ ok: Boolean(inbox) || txt.includes('Walk Chat'), path: location.pathname });
            })()
            """)?["ok"] as? Bool == true
        }
        log("STEP_a shellLoaded=\(shellLoaded) path=\(currentPath())")
        if let inboxPt = findElementRectJS("""
        (() => {
          const el = document.querySelector('a[href="/inbox"]');
          if (!el) return JSON.stringify({ found: false });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: inboxPt.x, y: inboxPt.y)
        }
        let listLoaded = waitUntil(timeout: 25) {
            self.evalJSON("""
            (() => {
              const txt = document.body ? document.body.innerText : '';
              return JSON.stringify({ hasWalk: txt.includes('Walk Chat'), path: location.pathname, len: txt.length });
            })()
            """)?["hasWalk"] as? Bool == true
        }
        RunLoop.current.run(until: Date().addingTimeInterval(0.4))
        screenshot("a1_list")
        log("STEP_a listLoaded=\(listLoaded) path=\(currentPath())")
        record(["step": "a_list", "passed": listLoaded, "path": currentPath()])
        guard listLoaded else {
            log("STOP: list did not load")
            app.terminate()
            return
        }

        // Tap "Walk Chat" in the real list
        if let itemRect = findElementRectJS("""
        (() => {
          const all = [...document.querySelectorAll('a, button, [role="button"], li, div')];
          const el = all.find(e => e.children.length <= 4 && e.innerText && e.innerText.includes('Walk Chat') && e.getBoundingClientRect().height > 20 && e.getBoundingClientRect().height < 140);
          if (!el) return JSON.stringify({ found: false });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: itemRect.x, y: itemRect.y)
        } else {
            let link = app.staticTexts["Walk Chat"].firstMatch
            if link.waitForExistence(timeout: 5) { link.tap() }
        }

        let chatLoaded = waitUntil(timeout: 20) {
            self.evalJSON("""
            (() => {
              const p = location.pathname;
              const bubbles = document.querySelectorAll('[data-message-bubble]').length;
              const ta = document.querySelector('textarea');
              return JSON.stringify({ ok: p.includes('/chat/') && bubbles >= 2 && Boolean(ta), p, bubbles });
            })()
            """)?["ok"] as? Bool == true
        }
        RunLoop.current.run(until: Date().addingTimeInterval(0.6))
        screenshot("a2_chat")
        log("STEP_a chatLoaded=\(chatLoaded) path=\(currentPath())")
        record(["step": "a_chat", "passed": chatLoaded, "path": currentPath()])
        guard chatLoaded else {
            log("STOP: chat did not open")
            app.terminate()
            return
        }

        // ============================================================
        // STEP b: Type and send 「回程哪天？晚两天走」
        // ============================================================
        log("=== STEP b: TYPE AND SEND 「回程哪天？晚两天走」 ===")
        if let taRect = findElementRectJS("""
        (() => {
          const ta = document.querySelector('textarea');
          if (!ta) return JSON.stringify({ found: false });
          const r = ta.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: taRect.x, y: taRect.y)
            RunLoop.current.run(until: Date().addingTimeInterval(0.5))
        }
        // Insert CJK text into the focused real composer textarea via native execCommand('insertText')
        // so English simulator keyboard never drops CJK characters, without touching UIPasteboard.
        let inserted = evalJSON("""
        (() => {
          const ta = document.querySelector('textarea');
          if (!ta) return JSON.stringify({ ok: false });
          ta.focus();
          document.execCommand('insertText', false, '回程哪天？晚两天走');
          if (ta.value !== '回程哪天？晚两天走') {
            const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
            setter.call(ta, '回程哪天？晚两天走');
            ta.dispatchEvent(new Event('input', { bubbles: true }));
          }
          return JSON.stringify({ ok: ta.value === '回程哪天？晚两天走', val: ta.value });
        })()
        """)
        log("STEP_b inserted=\(inserted ?? [:])")
        RunLoop.current.run(until: Date().addingTimeInterval(0.35))

        // Tap the real Send button
        if let sendRect = findElementRectJS("""
        (() => {
          const root = document.querySelector('[data-composer-root]') || document.body;
          const btns = [...root.querySelectorAll('button')];
          const btn = btns.find(b => {
            const label = ((b.getAttribute('aria-label') || '') + ' ' + (b.innerText || '')).toLowerCase();
            return !b.disabled && (label.includes('send') || label.includes('发送'));
          });
          if (!btn) return JSON.stringify({ found: false, count: btns.length });
          const r = btn.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: sendRect.x, y: sendRect.y)
        } else {
            let sendBtn = app.buttons["Send"].firstMatch
            if sendBtn.waitForExistence(timeout: 3) { sendBtn.tap() }
        }

        // Wait for 「回程哪天？晚两天走」 to stand inside a real [data-own-bubble] inside ChatTranscript
        let ownSent = waitUntil(timeout: 20) {
            self.evalJSON("""
            (() => {
              const bs = [...document.querySelectorAll('[data-own-bubble]')];
              const match = bs.find(b => (b.innerText || '').includes('回程哪天？晚两天走'));
              const inScroll = match ? Boolean(match.closest('.overflow-y-auto')) : false;
              return JSON.stringify({ ok: Boolean(match), inScroll, count: bs.length });
            })()
            """)?["ok"] as? Bool == true
        }
        // Dismiss software keyboard if still up by tapping transcript blank area
        dismissKeyboardIfUp()
        RunLoop.current.run(until: Date().addingTimeInterval(0.6))
        screenshot("b_sent_own_bubble")
        log("STEP_b ownSent=\(ownSent)")
        record(["step": "b_send", "passed": ownSent])
        guard ownSent else {
            log("STOP: sent own bubble did not appear")
            app.terminate()
            return
        }

        // ============================================================
        // STEPS c & d (n = 3 each): Drag 「回」-> behind 「？」 + OUR bar + OUR Copy -> pasteboard
        // ============================================================
        log("=== STEPS c & d (n=3): OWN BUBBLE DRAG + OUR BAR + OUR COPY ===")
        var cPassed = 0
        var dPassed = 0
        for rep in 1...3 {
            clearSelection()
            let cRes = runDragAndCheckToolbar(
                bubbleSelector: "[data-own-bubble]",
                targetSubstring: "回程哪天？晚两天走",
                pressCharIdx: 0,
                targetEndOffset: 5,
                expectedText: "回程哪天？",
                shotName: "c_r\(rep)"
            )
            if cRes.endOk && cRes.barVisible && !cRes.barOverlapsHandles { cPassed += 1 }
            record([
                "step": "c", "rep": rep, "endOk": cRes.endOk, "selText": cRes.selText,
                "barVisible": cRes.barVisible, "barOverlapsHandles": cRes.barOverlapsHandles,
                "barRect": cRes.barRectDesc, "selRect": cRes.selRectDesc,
            ])

            // Step d: Clear pasteboard, tap OUR Copy in SelectionQuoteToolbar, read simulator pasteboard!
            _ = sendCoord(action: "pasteboard_set", params: ["text": ""])
            var pasted = ""
            if let copyPt = cRes.copyButtonPoint {
                tapWeb(x: copyPt.x, y: copyPt.y)
                RunLoop.current.run(until: Date().addingTimeInterval(0.45))
                if let pb = sendCoord(action: "pasteboard_read", params: [:]),
                   let s = pb["string"] as? String {
                    pasted = s
                }
            }
            let dOk = (pasted == "回程哪天？")
            if dOk { dPassed += 1 }
            if rep == 1 { screenshot("d_copy_r1") }
            log("STEP_d rep=\(rep) pasted=\"\(pasted)\" ok=\(dOk)")
            record(["step": "d", "rep": rep, "pasted": pasted, "passed": dOk])
        }
        log("SUMMARY_cd c=\(cPassed)/3 d=\(dPassed)/3")

        // ============================================================
        // STEP e: Agent message with bold + list -> drag + Copy + Quote
        // ============================================================
        log("=== STEP e: AGENT MESSAGE (BOLD + LIST) DRAG + COPY + QUOTE ===")
        scrollBubbleIntoView(selector: "[data-message-bubble]", substring: "行程确认")
        RunLoop.current.run(until: Date().addingTimeInterval(0.4))
        clearSelection()
        let eDrag = runDragAndCheckToolbar(
            bubbleSelector: "[data-message-bubble]",
            targetSubstring: "回程哪天？晚两天走",
            pressCharIdx: 0,
            targetEndOffset: 5,
            expectedText: "回程哪天？",
            shotName: "e1_agent_sel"
        )
        _ = sendCoord(action: "pasteboard_set", params: ["text": ""])
        var eCopied = ""
        if let copyPt = eDrag.copyButtonPoint {
            tapWeb(x: copyPt.x, y: copyPt.y)
            RunLoop.current.run(until: Date().addingTimeInterval(0.45))
            eCopied = (sendCoord(action: "pasteboard_read", params: [:])?["string"] as? String) ?? ""
        }
        let eCopyOk = (eCopied == "回程哪天？")
        log("STEP_e copy pasted=\"\(eCopied)\" ok=\(eCopyOk)")

        // Repeat drag once and tap OUR Quote button -> check quoted words in composer!
        clearSelection()
        let eDrag2 = runDragAndCheckToolbar(
            bubbleSelector: "[data-message-bubble]",
            targetSubstring: "回程哪天？晚两天走",
            pressCharIdx: 0,
            targetEndOffset: 5,
            expectedText: "回程哪天？",
            shotName: nil
        )
        var eQuoteFound = false
        var eComposerQuoteText = ""
        if let quotePt = eDrag2.quoteButtonPoint {
            tapWeb(x: quotePt.x, y: quotePt.y)
            RunLoop.current.run(until: Date().addingTimeInterval(0.6))
            dismissKeyboardIfUp()
            RunLoop.current.run(until: Date().addingTimeInterval(0.3))
            if let qInfo = evalJSON("""
            (() => {
              const root = document.querySelector('[data-composer-root]') || document.body;
              const txt = root.innerText || '';
              const ta = root.querySelector('textarea');
              const combined = txt + ' | ' + (ta ? ta.value : '');
              return JSON.stringify({ hasQuoted: combined.includes('回程哪天？'), text: combined.slice(0, 200) });
            })()
            """) {
                eQuoteFound = (qInfo["hasQuoted"] as? Bool) ?? false
                eComposerQuoteText = (qInfo["text"] as? String) ?? ""
            }
        }
        screenshot("e2_agent_quote")
        log("STEP_e quoteFound=\(eQuoteFound) composer=\"\(eComposerQuoteText)\"")
        record([
            "step": "e", "dragOk": eDrag.endOk, "barOk": eDrag.barVisible && !eDrag.barOverlapsHandles,
            "copyOk": eCopyOk, "pasted": eCopied, "quoteOk": eQuoteFound, "composerText": eComposerQuoteText,
        ])
        // Clear any draft quote before continuing so composer returns to empty/clean state
        _ = evalJSON("""
        (() => {
          const root = document.querySelector('[data-composer-root]');
          if (!root) return JSON.stringify({ ok: false });
          const btns = [...root.querySelectorAll('button')];
          for (const b of btns) {
            const al = (b.getAttribute('aria-label') || '').toLowerCase();
            if (al.includes('remove') || al.includes('clear') || al.includes('close') || al.includes('dismiss')) b.click();
          }
          return JSON.stringify({ ok: true });
        })()
        """)
        RunLoop.current.run(until: Date().addingTimeInterval(0.3))

        // ============================================================
        // STEP f (n = 3): Show Page link in chat -> popup opens -> close -> do c again
        // ============================================================
        log("=== STEP f (n=3): SHOW PAGE LINK POPUP -> CLOSE -> STEP c AGAIN ===")
        var fPassed = 0
        for rep in 1...3 {
            scrollBubbleIntoView(selector: "[data-message-bubble]", substring: "行程单")
            RunLoop.current.run(until: Date().addingTimeInterval(0.35))
            clearSelection()
            var popupOpened = false
            var popupClosed = false
            if let linkPt = findElementRectJS("""
            (() => {
              const a = [...document.querySelectorAll('a')].find(x => (x.getAttribute('href') || '').includes('/show/ses_walk_show'));
              if (!a) return JSON.stringify({ found: false });
              a.scrollIntoView({ block: 'center' });
              const r = a.getBoundingClientRect();
              return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
            })()
            """) {
                tapWeb(x: linkPt.x, y: linkPt.y)
                popupOpened = waitUntil(timeout: 10) {
                    (self.sendCoord(action: "popup_state", params: [:])?["presented"] as? Bool) == true
                }
                RunLoop.current.run(until: Date().addingTimeInterval(0.8))
                if rep == 1 { screenshot("f1_popup_open") }
                if popupOpened {
                    let doneBtn = app.buttons["Done"].firstMatch
                    if doneBtn.waitForExistence(timeout: 5) {
                        doneBtn.tap()
                    } else {
                        let navBtn = app.navigationBars.buttons.firstMatch
                        if navBtn.exists { navBtn.tap() }
                    }
                    popupClosed = waitUntil(timeout: 10) {
                        (self.sendCoord(action: "popup_state", params: [:])?["presented"] as? Bool) == false
                    }
                    RunLoop.current.run(until: Date().addingTimeInterval(0.45))
                }
            }
            scrollBubbleIntoView(selector: "[data-own-bubble]", substring: "回程哪天？晚两天走")
            RunLoop.current.run(until: Date().addingTimeInterval(0.35))
            clearSelection()
            let fDrag = runDragAndCheckToolbar(
                bubbleSelector: "[data-own-bubble]",
                targetSubstring: "回程哪天？晚两天走",
                pressCharIdx: 0,
                targetEndOffset: 5,
                expectedText: "回程哪天？",
                shotName: (rep == 1 ? "f2_after_popup_c" : nil)
            )
            let ok = popupOpened && popupClosed && fDrag.endOk && fDrag.barVisible
            if ok { fPassed += 1 }
            log("STEP_f rep=\(rep) opened=\(popupOpened) closed=\(popupClosed) endOk=\(fDrag.endOk) bar=\(fDrag.barVisible) sel=\"\(fDrag.selText)\"")
            record(["step": "f", "rep": rep, "opened": popupOpened, "closed": popupClosed, "endOk": fDrag.endOk, "selText": fDrag.selText, "passed": ok])
        }
        log("SUMMARY_f \(fPassed)/3")

        // ============================================================
        // STEP i (23611): Thumb hangs 10, 20, 30, 40 pt under the line, continuous sweep
        // ============================================================
        log("=== STEP i (23611): THUMB 10/20/30/40 pt UNDER LINE SWEEP ===")
        // i-1: own bubble 「回程哪天？晚两天走」
        scrollBubbleIntoView(selector: "[data-own-bubble]", substring: "回程哪天？晚两天走")
        RunLoop.current.run(until: Date().addingTimeInterval(0.35))
        for dy in [10, 20, 30, 40] {
            runThumbSweepTrial(
                label: "own_zh_q",
                bubbleSelector: "[data-own-bubble]",
                targetSubstring: "回程哪天？晚两天走",
                markEndOffset: 5,
                dyUnderBottom: Double(dy),
                shotName: (dy == 20 ? "i_own_dy20" : nil)
            )
        }
        // i-2: two-line Agent message whose LAST line has 「，」 in its middle
        scrollBubbleIntoView(selector: "[data-message-bubble]", substring: "进度安排，准备好了吗")
        RunLoop.current.run(until: Date().addingTimeInterval(0.35))
        for dy in [10, 20, 30, 40] {
            runTwoLineLastLineSweepTrial(dyUnderBottom: Double(dy), shotName: (dy == 20 ? "i_agent2line_dy20" : nil))
        }

        // ============================================================
        // STEP k (23611) — GUARD ON: "Take all the rest" on 2-line Agent message
        // ============================================================
        log("=== STEP k (23611) GUARD ON: TAKE ALL THE REST ===")
        runStepKMatrix(armed: true)

        // ============================================================
        // STEP g: Open Vaults page
        // ============================================================
        log("=== STEP g: VAULTS PAGE ===")
        clearSelection()
        // Navigate back from Chat to list
        if let backPt = findElementRectJS("""
        (() => {
          const btn = [...document.querySelectorAll('button, a')].find(b => {
            const al = (b.getAttribute('aria-label') || '').toLowerCase();
            return al.includes('back') || al.includes('返回');
          });
          if (!btn) return JSON.stringify({ found: false });
          const r = btn.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: backPt.x, y: backPt.y)
            RunLoop.current.run(until: Date().addingTimeInterval(0.8))
        }
        // Tap Capabilities bottom tab, then Vaults pill
        if let capPt = findElementRectJS("""
        (() => {
          const el = [...document.querySelectorAll('a, button')].find(e => {
            const href = e.getAttribute('href') || '';
            const txt = (e.innerText || '').toLowerCase();
            return href === '/agents' || txt.includes('capabilities') || txt.includes('abilities') || txt.includes('能力');
          });
          if (!el) return JSON.stringify({ found: false });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: capPt.x, y: capPt.y)
            RunLoop.current.run(until: Date().addingTimeInterval(0.8))
        }
        if let vaultPt = findElementRectJS("""
        (() => {
          const el = [...document.querySelectorAll('a, button')].find(e => {
            const href = e.getAttribute('href') || '';
            const txt = (e.innerText || '').toLowerCase();
            return href === '/vaults' || txt.includes('vault') || txt.includes('保险库');
          });
          if (!el) return JSON.stringify({ found: false });
          el.scrollIntoView({ inline: 'center' });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: vaultPt.x, y: vaultPt.y)
            RunLoop.current.run(until: Date().addingTimeInterval(1.0))
        }
        let vaultsOk = waitUntil(timeout: 10) {
            self.currentPath().contains("/vaults")
        }
        screenshot("g_vaults")
        log("STEP_g vaultsOk=\(vaultsOk) path=\(currentPath())")
        record(["step": "g_vaults", "passed": vaultsOk, "path": currentPath()])

        // ============================================================
        // STEP h: Hold talk button for 10 seconds
        // ============================================================
        log("=== STEP h: 10-SECOND PRESS-TO-TALK HOLD ===")
        // Go back to Inbox -> Walk Chat
        if let inboxPt = findElementRectJS("""
        (() => {
          const el = [...document.querySelectorAll('a, button')].find(e => (e.getAttribute('href') || '') === '/inbox');
          if (!el) return JSON.stringify({ found: false });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: inboxPt.x, y: inboxPt.y)
            RunLoop.current.run(until: Date().addingTimeInterval(0.8))
        }
        if let chatPt = findElementRectJS("""
        (() => {
          const all = [...document.querySelectorAll('a, button, [role="button"], li, div')];
          const el = all.find(e => e.children.length <= 4 && e.innerText && e.innerText.includes('Walk Chat') && e.getBoundingClientRect().height > 20 && e.getBoundingClientRect().height < 140);
          if (!el) return JSON.stringify({ found: false });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: chatPt.x, y: chatPt.y)
            RunLoop.current.run(until: Date().addingTimeInterval(0.9))
        }

        // Locate composer hold-to-talk box (empty textarea / [data-hold-to-talk="ready"])
        let holdInfo = evalJSON("""
        (() => {
          const box = document.querySelector('[data-hold-to-talk="ready"]') || document.querySelector('[data-composer-root] textarea');
          if (!box) return JSON.stringify({ found: false });
          const r = box.getBoundingClientRect();
          return JSON.stringify({ found: true, attr: box.getAttribute('data-hold-to-talk') || '', x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """)
        log("STEP_h holdBox=\(holdInfo ?? [:])")
        var holdLines: [String] = []
        if let hx = holdInfo?["x"] as? Double, let hy = holdInfo?["y"] as? Double {
            let sx = wvOriginX + hx
            let sy = wvOriginY + hy
            // Schedule a mid-hold screenshot at +4.0 s from background queue while touch is down!
            DispatchQueue.global().asyncAfter(deadline: .now() + 4.0) {
                self.screenshot("h1_hold_mid_4s")
            }
            let rc = WalkSynthesizeHold(sx, sy, 10.2, 1)
            RunLoop.current.run(until: Date().addingTimeInterval(1.2))
            screenshot("h2_hold_after")
            if let ht = sendCoord(action: "hold_timings", params: [:]),
               let lines = ht["lines"] as? [String] {
                holdLines = lines
            }
            log("STEP_h rc=\(rc) holdTimings=\(holdLines)")
        } else {
            log("STEP_h hold box not found")
        }
        record(["step": "h_hold_10s", "lines": holdLines])

        app.terminate()

        // ============================================================
        // CONTROL ARM (AVIBE_WALK_GUARD_OFF=1): Step c once + Step k OFF matrix
        // ============================================================
        log("=== CONTROL ARM (GUARD OFF): STEP c + STEP k OFF ===")
        launchWalkApp(guardOff: true)
        _ = waitUntil(timeout: 30) {
            self.evalJSON("JSON.stringify({ ok: Boolean(document.querySelector('a[href=\"/inbox\"]')) || (document.body?.innerText || '').includes('Walk Chat') })")?["ok"] as? Bool == true
        }
        if let inboxPt = findElementRectJS("""
        (() => {
          const el = document.querySelector('a[href="/inbox"]');
          if (!el) return JSON.stringify({ found: false });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: inboxPt.x, y: inboxPt.y)
        }
        _ = waitUntil(timeout: 25) {
            self.evalJSON("JSON.stringify({ ok: (document.body?.innerText || '').includes('Walk Chat') })")?["ok"] as? Bool == true
        }
        if let itemRect = findElementRectJS("""
        (() => {
          const all = [...document.querySelectorAll('a, button, [role="button"], li, div')];
          const el = all.find(e => e.children.length <= 4 && e.innerText && e.innerText.includes('Walk Chat') && e.getBoundingClientRect().height > 20 && e.getBoundingClientRect().height < 140);
          if (!el) return JSON.stringify({ found: false });
          const r = el.getBoundingClientRect();
          return JSON.stringify({ found: true, x: r.left + r.width/2, y: r.top + r.height/2 });
        })()
        """) {
            tapWeb(x: itemRect.x, y: itemRect.y)
        }
        _ = waitUntil(timeout: 20) {
            self.evalJSON("JSON.stringify({ ok: location.pathname.includes('/chat/') && document.querySelectorAll('[data-own-bubble]').length >= 1 })")?["ok"] as? Bool == true
        }
        RunLoop.current.run(until: Date().addingTimeInterval(0.6))

        // Control c: guard OFF -> expect end at 6 ("回程哪天？晚")!
        clearSelection()
        let ctrlC = runDragAndCheckToolbar(
            bubbleSelector: "[data-own-bubble]",
            targetSubstring: "回程哪天？晚两天走",
            pressCharIdx: 0,
            targetEndOffset: 5,
            expectedText: "回程哪天？晚",
            shotName: "ctrl_c_off"
        )
        log("CONTROL_c_OFF sel=\"\(ctrlC.selText)\" endOk(exp 6)=\(ctrlC.endOk)")
        record(["step": "control_c_off", "selText": ctrlC.selText, "passed": ctrlC.endOk])

        // Control Step k (Guard OFF)
        runStepKMatrix(armed: false)

        app.terminate()
    }

    // MARK: - Step Helpers

    private struct DragCheckResult {
        let endOk: Bool
        let selText: String
        let barVisible: Bool
        let barOverlapsHandles: Bool
        let barRectDesc: String
        let selRectDesc: String
        let copyButtonPoint: CGPoint?
        let quoteButtonPoint: CGPoint?
    }

    private func runDragAndCheckToolbar(
        bubbleSelector: String,
        targetSubstring: String,
        pressCharIdx: Int,
        targetEndOffset: Int,
        expectedText: String,
        shotName: String?
    ) -> DragCheckResult {
        guard let geo = measureTextNodeChars(bubbleSelector: bubbleSelector, substring: targetSubstring),
              geo.count > targetEndOffset else {
            log("DRAG_GEO_MISSING sel=\(bubbleSelector) sub=\(targetSubstring)")
            return DragCheckResult(endOk: false, selText: "", barVisible: false, barOverlapsHandles: false, barRectDesc: "none", selRectDesc: "none", copyButtonPoint: nil, quoteButtonPoint: nil)
        }
        let s = geo[pressCharIdx]
        let mark = geo[targetEndOffset - 1]
        let next = geo[targetEndOffset]
        let startX = wvOriginX + (s.left + s.right) * 0.5
        let pressY = wvOriginY + (s.top + s.bottom) * 0.5
        let endX = wvOriginX + (mark.right + next.left) * 0.5
        let dragY = wvOriginY + (mark.top + mark.bottom) * 0.5

        _ = WalkSynthesizeLongPressDrag(startX, pressY, endX, dragY, 0.80, 2.0, 0.045, 0.0, 1)
        RunLoop.current.run(until: Date().addingTimeInterval(0.65))
        if let shotName { screenshot(shotName) }

        let info = evalJSON("""
        (() => {
          const sel = window.getSelection();
          const selText = sel ? sel.toString() : '';
          let selRects = [];
          if (sel && sel.rangeCount > 0 && !sel.isCollapsed) {
            selRects = [...sel.getRangeAt(0).getClientRects()].map(r => ({ l: r.left, r: r.right, t: r.top, b: r.bottom }));
          }
          const items = document.querySelector('[data-selection-items]');
          const barEl = items ? (items.closest('[role="toolbar"]') || items.parentElement) : null;
          let barRect = null, copyPt = null, quotePt = null, overlaps = false;
          if (barEl) {
            const br = barEl.getBoundingClientRect();
            if (br.width > 10 && br.height > 10) {
              barRect = { l: Math.round(br.left), r: Math.round(br.right), t: Math.round(br.top), b: Math.round(br.bottom) };
              for (const btn of items.querySelectorAll('button')) {
                const txt = (btn.innerText || '').trim().toLowerCase();
                const r = btn.getBoundingClientRect();
                if ((txt === 'copy' || txt === '复制') && r.width > 0) copyPt = { x: r.left + r.width/2, y: r.top + r.height/2 };
                if ((txt === 'quote' || txt === '引用') && r.width > 0) quotePt = { x: r.left + r.width/2, y: r.top + r.height/2 };
              }
              if (selRects.length > 0) {
                const first = selRects[0], last = selRects[selRects.length - 1];
                // Selection handle boxes: ~16x22 around start lollipop (top-left) and end lollipop (bottom-right)
                const handles = [
                  { l: first.l - 8, r: first.l + 8, t: first.t - 16, b: first.b },
                  { l: last.r - 8, r: last.r + 8, t: last.t, b: last.b + 16 },
                ];
                for (const h of handles) {
                  if (br.left < h.r && br.right > h.l && br.top < h.b && br.bottom > h.t) overlaps = true;
                }
              }
            }
          }
          return JSON.stringify({ selText, barRect, copyPt, quotePt, overlaps, selRect: selRects.length ? { l: Math.round(selRects[0].l), r: Math.round(selRects[selRects.length-1].r), t: Math.round(selRects[0].t), b: Math.round(selRects[selRects.length-1].b) } : null });
        })()
        """)
        let selText = (info?["selText"] as? String) ?? ""
        let barVisible = (info?["barRect"] as? [String: Any]) != nil
        let overlaps = (info?["overlaps"] as? Bool) ?? false
        let copyPtDict = info?["copyPt"] as? [String: Any]
        let quotePtDict = info?["quotePt"] as? [String: Any]
        let copyPt = copyPtDict.flatMap { d -> CGPoint? in
            guard let x = d["x"] as? Double, let y = d["y"] as? Double else { return nil }
            return CGPoint(x: x, y: y)
        }
        let quotePt = quotePtDict.flatMap { d -> CGPoint? in
            guard let x = d["x"] as? Double, let y = d["y"] as? Double else { return nil }
            return CGPoint(x: x, y: y)
        }
        let endOk = (selText == expectedText)
        let barDesc = "\(info?["barRect"] ?? "nil")"
        let selDesc = "\(info?["selRect"] ?? "nil")"
        log("DRAG_RESULT sub=\(targetSubstring) sel=\"\(selText)\" exp=\"\(expectedText)\" ok=\(endOk) bar=\(barVisible) overlaps=\(overlaps) barRect=\(barDesc) selRect=\(selDesc)")
        return DragCheckResult(
            endOk: endOk, selText: selText, barVisible: barVisible, barOverlapsHandles: overlaps,
            barRectDesc: barDesc, selRectDesc: selDesc, copyButtonPoint: copyPt, quoteButtonPoint: quotePt
        )
    }

    private func runThumbSweepTrial(
        label: String, bubbleSelector: String, targetSubstring: String,
        markEndOffset: Int, dyUnderBottom: Double, shotName: String?
    ) {
        clearSelection()
        guard let geo = measureTextNodeChars(bubbleSelector: bubbleSelector, substring: targetSubstring),
              geo.count >= markEndOffset + 2 else {
            log("SWEEP_GEO_MISSING \(label)")
            return
        }
        let first = geo[0]
        let last = geo[geo.count - 1]
        let startX = wvOriginX + (first.left + first.right) * 0.5
        let pressY = wvOriginY + (first.top + first.bottom) * 0.5
        let endX = wvOriginX + last.right + 6.0
        let dragY = wvOriginY + first.bottom + dyUnderBottom

        let sampleJS = """
        (() => {
          const s = window.getSelection();
          if (!s || s.rangeCount === 0 || s.isCollapsed) return '';
          return s.toString();
        })()
        """
        _ = sendCoord(action: "start_sel_sample", params: ["js": sampleJS])
        let t0 = Date().timeIntervalSince1970 * 1000.0
        // Normal speed (~100 pt/s): 2.5 pt / 25 ms
        let stepPt = 2.5
        let stepSec = 0.025
        let holdSec = 0.80
        _ = WalkSynthesizeLongPressDrag(startX, pressY, endX, dragY, holdSec, stepPt, stepSec, 0.0, 1)
        let tEnd = Date().timeIntervalSince1970 * 1000.0
        RunLoop.current.run(until: Date().addingTimeInterval(0.35))
        if let shotName { screenshot(shotName) }
        let sampleResp = sendCoord(action: "stop_sel_sample", params: [:])
        let finalText = (evalJSON("JSON.stringify({ t: (window.getSelection() || '').toString() })")?["t"] as? String) ?? ""

        let rawSamples = sampleResp?["samples"] as? [[String: Any]] ?? []
        let dragStartMs = t0 + holdSec * 1000.0
        let dragDurMs = max(1.0, (tEnd - dragStartMs))
        var stickXs: [Double] = []
        var maxLenSeen = 0
        var releasedAfterStick = false
        for item in rawSamples {
            guard let ms = item["ms"] as? Double, let txt = item["v"] as? String else { continue }
            let frac = max(0.0, min(1.0, (ms - dragStartMs) / dragDurMs))
            let fx = startX + (endX - startX) * frac
            if txt.count > maxLenSeen { maxLenSeen = txt.count }
            if txt.count == markEndOffset {
                stickXs.append(fx)
            } else if !stickXs.isEmpty && txt.count > markEndOffset {
                releasedAfterStick = true
            }
        }
        let stickWidth = (stickXs.count >= 2) ? ((stickXs.max()! - stickXs.min()!) * 10.0).rounded() / 10.0 : (stickXs.isEmpty ? 0.0 : 2.5)
        log("STEP_i \(label) dy=\(Int(dyUnderBottom)) finalLen=\(finalText.count)/\(geo.count) final=\"\(finalText)\" stickSamples=\(stickXs.count) stickWidthPt=\(stickWidth) released=\(releasedAfterStick)")
        record([
            "step": "i_sweep", "label": label, "dy": Int(dyUnderBottom),
            "totalChars": geo.count, "markEnd": markEndOffset,
            "finalLen": finalText.count, "finalText": finalText,
            "stickSamples": stickXs.count, "stickWidthPt": stickWidth,
            "stickMinX": stickXs.min() ?? -1, "stickMaxX": stickXs.max() ?? -1,
            "releasedAfterStick": releasedAfterStick,
        ])
    }

    private func runTwoLineLastLineSweepTrial(dyUnderBottom: Double, shotName: String?) {
        clearSelection()
        guard let geo = measureTextNodeChars(bubbleSelector: "[data-message-bubble]", substring: "进度安排，准备好了吗") else {
            log("SWEEP_2LINE_GEO_MISSING")
            return
        }
        // Identify line 2 chars (top > line1.top + 8) and index of `，` on line 2!
        let l1Top = geo[0].top
        let l2Chars = geo.enumerated().filter { $0.element.top > l1Top + 8.0 }
        guard let firstL2 = l2Chars.first, let lastL2 = l2Chars.last,
              let commaIdx = geo.firstIndex(where: { $0.ch == "，" }) else {
            log("SWEEP_2LINE_WRAP_FAILED count=\(geo.count) l2Count=\(l2Chars.count)")
            return
        }
        let markEndOffset = commaIdx + 1 // full text offset after `，`
        let startX = wvOriginX + (firstL2.element.left + firstL2.element.right) * 0.5
        let pressY = wvOriginY + (firstL2.element.top + firstL2.element.bottom) * 0.5
        let endX = wvOriginX + lastL2.element.right + 6.0
        let dragY = wvOriginY + firstL2.element.bottom + dyUnderBottom

        let sampleJS = "(() => { const s = window.getSelection(); return (!s || s.isCollapsed) ? '' : s.toString(); })()"
        _ = sendCoord(action: "start_sel_sample", params: ["js": sampleJS])
        let t0 = Date().timeIntervalSince1970 * 1000.0
        _ = WalkSynthesizeLongPressDrag(startX, pressY, endX, dragY, 0.80, 2.5, 0.025, 0.0, 1)
        let tEnd = Date().timeIntervalSince1970 * 1000.0
        RunLoop.current.run(until: Date().addingTimeInterval(0.35))
        if let shotName { screenshot(shotName) }
        let sampleResp = sendCoord(action: "stop_sel_sample", params: [:])
        let finalText = (evalJSON("JSON.stringify({ t: (window.getSelection() || '').toString() })")?["t"] as? String) ?? ""

        // Since we started on line 2 (`firstL2.offset`), the substring up to `，` has length `markEndOffset - firstL2.offset`.
        let markLenFromL2Start = markEndOffset - firstL2.offset
        let expectedFullL2Len = geo.count - firstL2.offset
        let rawSamples = sampleResp?["samples"] as? [[String: Any]] ?? []
        let dragStartMs = t0 + 800.0
        let dragDurMs = max(1.0, tEnd - dragStartMs)
        var stickXs: [Double] = []
        var releasedAfterStick = false
        for item in rawSamples {
            guard let ms = item["ms"] as? Double, let txt = item["v"] as? String else { continue }
            let frac = max(0.0, min(1.0, (ms - dragStartMs) / dragDurMs))
            let fx = startX + (endX - startX) * frac
            if txt.hasSuffix("，") {
                stickXs.append(fx)
            } else if !stickXs.isEmpty && txt.count > markLenFromL2Start {
                releasedAfterStick = true
            }
        }
        let stickWidth = (stickXs.count >= 2) ? ((stickXs.max()! - stickXs.min()!) * 10.0).rounded() / 10.0 : (stickXs.isEmpty ? 0.0 : 2.5)
        log("STEP_i agent_2line_last dy=\(Int(dyUnderBottom)) l2Start=\(firstL2.offset) commaIdx=\(commaIdx) finalLen=\(finalText.count)/\(expectedFullL2Len) final=\"\(finalText)\" stickSamples=\(stickXs.count) stickWidthPt=\(stickWidth) released=\(releasedAfterStick)")
        record([
            "step": "i_sweep", "label": "agent_2line_last", "dy": Int(dyUnderBottom),
            "l2Start": firstL2.offset, "commaIdx": commaIdx, "totalL2Chars": expectedFullL2Len,
            "finalLen": finalText.count, "finalText": finalText,
            "stickSamples": stickXs.count, "stickWidthPt": stickWidth,
            "releasedAfterStick": releasedAfterStick,
        ])
    }

    private func runStepKMatrix(armed: Bool) {
        scrollBubbleIntoView(selector: "[data-message-bubble]", substring: "进度安排，准备好了吗")
        RunLoop.current.run(until: Date().addingTimeInterval(0.35))
        guard let geo = measureTextNodeChars(bubbleSelector: "[data-message-bubble]", substring: "进度安排，准备好了吗"),
              let commaIdx = geo.firstIndex(where: { $0.ch == "，" }),
              commaIdx > 0, commaIdx + 1 < geo.count else {
            log("STEP_k GEO_MISSING")
            return
        }
        let bubbleRight = (evalJSON("""
        (() => {
          const b = [...document.querySelectorAll('[data-message-bubble]')].find(x => (x.innerText || '').includes('进度安排，准备好了吗'));
          return JSON.stringify({ right: b ? b.getBoundingClientRect().right : 350 });
        })()
        """)?["right"] as? Double) ?? 350.0

        let startChar = geo[0] // word in line 1 ("我们")
        let comma = geo[commaIdx]
        let leftChar = geo[commaIdx - 1]
        let rightChar = geo[commaIdx + 1]
        let lastLineBottom = comma.bottom
        let startX = wvOriginX + (startChar.left + startChar.right) * 0.5
        let pressY = wvOriginY + (startChar.top + startChar.bottom) * 0.5

        let places: [(String, Double)] = [
            ("left_1char", wvOriginX + (leftChar.left + leftChar.right) * 0.5),
            ("under_mark", wvOriginX + (comma.left + comma.right) * 0.5),
            ("right_1char", wvOriginX + (rightChar.left + rightChar.right) * 0.5),
            ("right_edge", wvOriginX + bubbleRight - 4.0),
        ]

        for dy in [10, 20, 30, 40] {
            let dragY = wvOriginY + lastLineBottom + Double(dy)
            for (place, destX) in places {
                clearSelection()
                _ = WalkSynthesizeLongPressDrag(startX, pressY, destX, dragY, 0.80, 3.0, 0.030, 0.0, 1)
                RunLoop.current.run(until: Date().addingTimeInterval(0.45))
                let fin = (evalJSON("JSON.stringify({ t: (window.getSelection() || '').toString() })")?["t"] as? String) ?? ""
                if armed && dy == 20 && place == "under_mark" { screenshot("k_on_dy20_under_mark") }
                if armed && dy == 30 && place == "under_mark" { screenshot("k_on_dy30_under_mark") }
                log("STEP_k armed=\(armed) dy=\(dy) place=\(place) endLen=\(fin.count)/\(geo.count) tail=\"\(fin.suffix(6))\"")
                record([
                    "step": "k_take_rest", "armed": armed, "dy": dy, "place": place,
                    "endLen": fin.count, "totalChars": geo.count, "commaEndLen": commaIdx + 1,
                    "tail": String(fin.suffix(8)), "finalText": fin,
                ])
            }
        }
    }

    // MARK: - Low-Level Helpers

    private struct CharBox {
        let ch: String; let left: Double; let right: Double; let top: Double; let bottom: Double
    }

    private func measureTextNodeChars(bubbleSelector: String, substring: String) -> [CharBox]? {
        let escapedSub = substring.replacingOccurrences(of: "\\", with: "\\\\").replacingOccurrences(of: "'", with: "\\'")
        let js = """
        (() => {
          const bubbles = [...document.querySelectorAll('\(bubbleSelector)')];
          const bubble = bubbles.find(b => (b.innerText || '').includes('\(escapedSub)'));
          if (!bubble) return JSON.stringify({ ok: false });
          const walker = document.createTreeWalker(bubble, NodeFilter.SHOW_TEXT);
          let node = null;
          while ((node = walker.nextNode())) {
            if (node.data && node.data.includes('\(escapedSub)')) break;
          }
          if (!node) return JSON.stringify({ ok: false });
          const startIdx = node.data.indexOf('\(escapedSub)');
          const chars = [];
          const r = document.createRange();
          for (let i = 0; i < '\(escapedSub)'.length; i++) {
            r.setStart(node, startIdx + i);
            r.setEnd(node, startIdx + i + 1);
            const rect = r.getBoundingClientRect();
            chars.push({ ch: node.data[startIdx + i], l: rect.left, r: rect.right, t: rect.top, b: rect.bottom });
          }
          return JSON.stringify({ ok: true, chars });
        })()
        """
        guard let obj = evalJSON(js), (obj["ok"] as? Bool) == true,
              let arr = obj["chars"] as? [[String: Any]] else { return nil }
        return arr.compactMap { item in
            guard let ch = item["ch"] as? String,
                  let l = item["l"] as? Double, let r = item["r"] as? Double,
                  let t = item["t"] as? Double, let b = item["b"] as? Double else { return nil }
            return CharBox(ch: ch, left: l, right: r, top: t, bottom: b)
        }
    }

    private func scrollBubbleIntoView(selector: String, substring: String) {
        let escapedSub = substring.replacingOccurrences(of: "\\", with: "\\\\").replacingOccurrences(of: "'", with: "\\'")
        _ = evalJSON("""
        (() => {
          const b = [...document.querySelectorAll('\(selector)')].find(x => (x.innerText || '').includes('\(escapedSub)'));
          if (b) b.scrollIntoView({ block: 'center' });
          return JSON.stringify({ ok: Boolean(b) });
        })()
        """)
    }

    private func clearSelection() {
        _ = evalJSON("(() => { window.getSelection()?.removeAllRanges(); return JSON.stringify({ ok: true }); })()")
        RunLoop.current.run(until: Date().addingTimeInterval(0.18))
    }

    private func dismissKeyboardIfUp() {
        _ = evalJSON("(() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); return JSON.stringify({ ok: true }); })()")
        RunLoop.current.run(until: Date().addingTimeInterval(0.25))
    }

    private func currentPath() -> String {
        (evalJSON("JSON.stringify({ p: location.pathname })")?["p"] as? String) ?? ""
    }

    private func findElementRectJS(_ js: String) -> CGPoint? {
        guard let obj = evalJSON(js), (obj["found"] as? Bool) == true,
              let x = obj["x"] as? Double, let y = obj["y"] as? Double else { return nil }
        return CGPoint(x: x, y: y)
    }

    private func tapWeb(x: Double, y: Double) {
        let pt = CGPoint(x: wvOriginX + x, y: wvOriginY + y)
        app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0)).withOffset(CGVector(dx: pt.x, dy: pt.y)).tap()
    }

    private func launchWalkApp(guardOff: Bool) {
        _ = coordRequest("POST", path: "/reset-host")
        app = XCUIApplication()
        app.launchEnvironment["AVIBE_WALK_ORIGIN"] = "http://127.0.0.1:\(appPort)"
        app.launchEnvironment["AVIBE_WALK_COORD_PORT"] = "\(coordPort)"
        if guardOff {
            app.launchEnvironment["AVIBE_WALK_GUARD_OFF"] = "1"
        }
        app.launch()
        let ok = waitUntil(timeout: 30) {
            guard let res = self.sendCoord(action: "ping", params: [:]),
                  (res["ok"] as? Bool) == true else { return false }
            self.wvOriginX = (res["originX"] as? Double) ?? 0
            self.wvOriginY = (res["originY"] as? Double) ?? 0
            return true
        }
        log("LAUNCH guardOff=\(guardOff) ok=\(ok) wvOrigin=(\(wvOriginX),\(wvOriginY))")
    }

    private func waitUntil(timeout: TimeInterval, condition: () -> Bool) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            if condition() { return true }
            RunLoop.current.run(until: Date().addingTimeInterval(0.25))
        }
        return false
    }

    private func evalJSON(_ js: String) -> [String: Any]? {
        guard let res = sendCoord(action: "eval", params: ["js": js]),
              (res["ok"] as? Bool) == true,
              let raw = res["value"] as? String,
              let data = raw.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            return nil
        }
        return obj
    }

    private func sendCoord(action: String, params: [String: Any]) -> [String: Any]? {
        guard let body = try? JSONSerialization.data(withJSONObject: ["action": action, "params": params]) else { return nil }
        let (code, data) = coordRequest("POST", path: "/cmd", body: body)
        guard code == 200,
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let cmd = obj["cmd"] as? [String: Any],
              let cmdId = cmd["cmdId"] as? Int else { return nil }
        let deadline = Date().addingTimeInterval(15)
        while Date() < deadline {
            let (ac, ad) = coordRequest("GET", path: "/ack?cmdId=\(cmdId)")
            if ac == 200,
               let aobj = try? JSONSerialization.jsonObject(with: ad) as? [String: Any],
               (aobj["found"] as? Bool) == true {
                return aobj["result"] as? [String: Any]
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.05))
        }
        return nil
    }

    private func log(_ msg: String) {
        print("[walk-100] \(msg)")
        _ = coordRequest("POST", path: "/log", body: Data(msg.utf8), contentType: "text/plain; charset=utf-8")
    }

    private func record(_ payload: [String: Any]) {
        guard let data = try? JSONSerialization.data(withJSONObject: payload) else { return }
        _ = coordRequest("POST", path: "/record", body: data)
    }

    private func screenshot(_ name: String) {
        let enc = name.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? name
        _ = coordRequest("POST", path: "/screenshot?name=\(enc)")
    }

    private func coordRequest(_ method: String, path: String, body: Data? = nil, contentType: String = "application/json") -> (Int, Data) {
        guard let url = URL(string: "http://127.0.0.1:\(coordPort)\(path)") else { return (0, Data()) }
        var req = URLRequest(url: url)
        req.httpMethod = method
        req.timeoutInterval = 25
        if let body {
            req.httpBody = body
            req.setValue(contentType, forHTTPHeaderField: "Content-Type")
        }
        let sem = DispatchSemaphore(value: 0)
        var status = 0
        var respData = Data()
        URLSession.shared.dataTask(with: req) { data, resp, _ in
            if let http = resp as? HTTPURLResponse { status = http.statusCode }
            if let data { respData = data }
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 30)
        return (status, respData)
    }
}
