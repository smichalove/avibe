/**
 * rc37 Row 5 — Point T: TO-DOS WITH #6847 (WebKit, real service, paired binding).
 *   T1: Partner asks with buttons (`---` + `[Ship blue] | [Wait tomorrow]`), message is on 待办 (:0),
 *       plus user's own whole-message mark (:1) and a selection mark (:2). Press `[Ship blue]`:
 *       BOTH :0 and :1 read as answered (`[data-todo-answered]`, `你回过了`), NEITHER struck;
 *       selection mark (:2) stays UNANSWERED!
 *   T2: Partner asks a question (:0), plus user's own whole-message mark (:1). User quotes a few
 *       words of the question and sends an answer: partner's :0 IS answered (`你回过了`) AND partner
 *       reads it named above that input; user's whole-message mark (:1) stays UNANSWERED!
 *   T3: Answer without a quote: neither partner's :0 nor user's :1 is marked answered!
 *   T4: 收藏: 3 messages saved at different times -> middle one unsaved -> 撤销 puts it back in its
 *       OLD middle place AT ONCE and AFTER A RELOAD; unsaved & saved again by hand -> stands ON TOP!
 *
 * When `RC37_T_EXPECT_RC36_RED=1` (run on rc36 ff34b87f42): asserts that T1 & T4 genuinely FAIL on rc36!
 */

import path from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import {
  assertZeroLoopbackViolations,
  installBrowserLoopbackGuard,
  type EgressViolation,
} from './harnessClient';
import {
  attachIssueTracker,
  DESKTOP,
  gotoWithRetry,
  reloadWithRetry,
  saveShot,
  setUiLanguage,
  signInPage,
  writePointReport,
  type PageIssueLog,
} from './rc34Row7Client';
import { Rc36Row9ManagedHarness, saveDiagnosticBundle, waitAllVisibleImagesLoaded } from './rc36Row9Client';

type TSeed = {
  main_chat_id: string;
  topics: Array<{ id: string; title: string; msg_id: string }>;
};

type StandinReq = { seq: number; is_tool_result: boolean; last_user_text: string };

const SEND_SEL =
  '[data-composer-root] button[type="submit"], [data-composer-root] button[aria-label*="Send" i], [data-composer-root] button[aria-label*="发送"]';

async function selectPhraseInMessage(page: Page, messageId: string, phrase: string): Promise<boolean> {
  const coords = await page.evaluate(
    ({ mid, text }) => {
      const bubble = document.querySelector(`[data-message-id="${mid}"] [data-message-bubble]`);
      if (!bubble) return null;
      const w = document.createTreeWalker(bubble, NodeFilter.SHOW_TEXT);
      let n: Node | null;
      while ((n = w.nextNode())) {
        const i = (n.textContent ?? '').indexOf(text);
        if (i !== -1) {
          const r = document.createRange();
          r.setStart(n, i);
          r.setEnd(n, i + text.length);
          const rects = Array.from(r.getClientRects()).filter((x) => x.width > 0 && x.height > 0);
          if (!rects.length) return null;
          return {
            x1: rects[0].left + 2,
            y1: rects[0].top + rects[0].height / 2,
            x2: rects[rects.length - 1].right - 2,
            y2: rects[rects.length - 1].top + rects[rects.length - 1].height / 2,
          };
        }
      }
      return null;
    },
    { mid: messageId, text: phrase },
  );
  if (!coords) return false;
  await page.mouse.move(coords.x1, coords.y1);
  await page.mouse.down();
  await page.mouse.move(coords.x2, coords.y2, { steps: 10 });
  await page.mouse.up();
  await page.waitForTimeout(250);
  return true;
}

test('Row 5 Point T (#6847): button & partial-quote todo answers + 收藏 Undo original order', async ({
  browser,
}, testInfo) => {
  test.setTimeout(240_000);
  const expectRc36Red = process.env.RC37_T_EXPECT_RC36_RED === '1';
  const engine = testInfo.project.name;
  const label = expectRc36Red ? 'r5-t-rc36-red-proof' : 'r5-t-todos-6847';
  const outDir = path.resolve(process.cwd(), 'e2e/.artifacts/rc37-row5-reports', engine, label);
  const harness = new Rc36Row9ManagedHarness<TSeed>();
  const info = await harness.start('r5_t_todos');
  const origin = info.instances.a.origin;
  const seed = info.seed_meta;

  const violations: EgressViolation[] = [];
  const issues: PageIssueLog = { consoleErrors: [], proxyDrops: [], pageErrors: [], httpErrors: [], retries: 0 };
  const faults: string[] = [];
  const shots: string[] = [];
  const observations: Record<string, unknown> = { expectRc36Red };
  let egress: unknown = null;

  try {
    const ctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: DESKTOP, colorScheme: 'light' });
    violations.push(...(await installBrowserLoopbackGuard(ctx)));
    const page = await ctx.newPage();
    await page.addInitScript(() => {
      try {
        window.localStorage.setItem('vibe-remote-theme', 'light');
      } catch {
        // ignore
      }
    });
    attachIssueTracker(page, issues);
    await signInPage(page, origin);
    await setUiLanguage(page, 'zh', harness as unknown as Parameters<typeof setUiLanguage>[2]);

    // -------------------------------------------------------------------------
    // T1: Partner asks with buttons + --todo; user adds whole-msg mark & selection mark;
    //     press `[Ship blue]` -> BOTH :0 and :1 answered (你回过了), NEITHER struck; selection (:2) unanswered!
    // -------------------------------------------------------------------------
    await gotoWithRetry(page, `${origin}/chat/ses_main`, 25_000, issues);
    await expect(page.locator('[contenteditable="true"]').first()).toBeVisible({ timeout: 15_000 });
    await harness.controlPost('/__control/standin-script', {
      steps: [
        {
          cmd: `printf 'Should we deploy the blue build today? Pick one option.\\n---\\n[Ship blue] | [Wait tomorrow]' | vibe send main --todo 'T1_BTN_QUESTION'`,
          hold_after: false,
        },
      ],
    });
    await page.locator('[contenteditable="true"]').first().click();
    await page.keyboard.type('Trigger T1 buttons question', { delay: 8 });
    await page.locator(SEND_SEL).last().click();
    const t1Row = page.locator('[data-message-id]').filter({ hasText: 'Should we deploy the blue build today?' }).last();
    await expect(t1Row).toBeVisible({ timeout: 30_000 });
    const t1MsgId = (await t1Row.getAttribute('data-message-id'))!;
    observations['t1-msg-id'] = t1MsgId;

    // Add user's whole-message to-do mark (:1) via bubble click -> [data-bar-todo]
    await t1Row.locator('[data-message-bubble]').first().click();
    const barTodo1 = page.locator('[data-bar-todo]').first();
    await expect(barTodo1).toBeVisible({ timeout: 8_000 });
    await barTodo1.click();
    await page.waitForTimeout(300);

    // Add user's selection to-do mark (:2) on "blue build"
    const selOk1 = await selectPhraseInMessage(page, t1MsgId, 'blue build');
    expect(selOk1).toBe(true);
    await expect(page.locator('[data-selection-todo]').first()).toBeVisible({ timeout: 8_000 });
    await page.locator('[data-selection-todo]').first().click();
    await page.waitForTimeout(300);

    // Press the quick-reply button `[Ship blue]`
    const shipBtn = page.getByRole('button', { name: 'Ship blue' }).last();
    await expect(shipBtn).toBeVisible({ timeout: 10_000 });
    await shipBtn.click();
    await page.waitForTimeout(1_200);

    // Inspect /inbox 待办 for T1 marks (:0, :1, :2)
    await gotoWithRetry(page, `${origin}/inbox`, 25_000, issues);
    await page.locator('[data-inbox-filter="todo"]').first().click();
    await expect(page.locator(`[data-todo="${t1MsgId}:0"]`)).toBeVisible({ timeout: 12_000 });
    const t1States = await page.evaluate((mid) => {
      const read = (n: number) => {
        const el = document.querySelector(`[data-todo="${mid}:${n}"]`);
        return {
          present: Boolean(el),
          answered: el?.hasAttribute('data-todo-answered') ?? false,
          answeredWord: el?.querySelector('[data-todo-answered-word]')?.textContent?.trim() ?? null,
        };
      };
      return { partner0: read(0), whole1: read(1), selection2: read(2), crossedCount: document.querySelectorAll(`[data-crossed^="${mid}:"]`).length };
    }, t1MsgId);
    observations['t1-states'] = t1States;
    await waitAllVisibleImagesLoaded(page);
    shots.push(await saveShot(page, outDir, 'desktop-t1-button-answered.png'));

    const t1Pass =
      t1States.partner0.present && t1States.partner0.answered && t1States.partner0.answeredWord === '你回过了' &&
      t1States.whole1.present && t1States.whole1.answered && t1States.whole1.answeredWord === '你回过了' &&
      t1States.selection2.present && !t1States.selection2.answered &&
      t1States.crossedCount === 0;
    if (!t1Pass) {
      faults.push(`R5 T1 [#6847 button answer]: expected partner0+whole1 answered (你回过了) & selection2 unanswered & 0 struck, got ${JSON.stringify(t1States)}`);
    }

    if (!expectRc36Red) {
      // -------------------------------------------------------------------------
      // T2: Partial quote of question answers partner's :0 (and partner reads it named above input),
      //     while user's whole-message mark (:1) stays UNANSWERED!
      // -------------------------------------------------------------------------
      await gotoWithRetry(page, `${origin}/chat/ses_main`, 25_000, issues);
      await harness.controlPost('/__control/standin-script', {
        steps: [
          {
            cmd: `printf 'Which region should host the canary release? Tell us soon.' | vibe send main --todo 'T2_PARTIAL_QUOTE_Q'`,
            hold_after: false,
          },
        ],
      });
      await page.locator('[contenteditable="true"]').first().click();
      await page.keyboard.type('Trigger T2 partial quote question', { delay: 8 });
      await page.locator(SEND_SEL).last().click();
      const t2Row = page.locator('[data-message-id]').filter({ hasText: 'Which region should host the canary release?' }).last();
      await expect(t2Row).toBeVisible({ timeout: 30_000 });
      const t2MsgId = (await t2Row.getAttribute('data-message-id'))!;
      observations['t2-msg-id'] = t2MsgId;

      // Add user's whole-message mark (:1) on T2
      await t2Row.locator('[data-message-bubble]').first().click();
      await expect(page.locator('[data-bar-todo]').first()).toBeVisible({ timeout: 8_000 });
      await page.locator('[data-bar-todo]').first().click();
      await page.waitForTimeout(300);

      // Select a few words ("canary release") -> click 引用 in selection toolbar -> type answer -> send!
      const reqsBeforeT2 = (await harness.controlGet<{ requests: StandinReq[] }>('/__control/standin-requests')).requests.length;
      const selOk2 = await selectPhraseInMessage(page, t2MsgId, 'canary release');
      expect(selOk2).toBe(true);
      const selQuoteBtn = page.locator('[role="toolbar"]').getByRole('button', { name: /引用|Quote/i }).first();
      await expect(selQuoteBtn).toBeVisible({ timeout: 8_000 });
      await selQuoteBtn.click();
      await page.locator('[contenteditable="true"]').first().click();
      await page.keyboard.type('Let us use Tokyo for canary', { delay: 8 });
      await page.locator(SEND_SEL).last().click();
      await expect.poll(
        async () => (await harness.controlGet<{ requests: StandinReq[] }>('/__control/standin-requests')).requests.length,
        { timeout: 25_000 },
      ).toBeGreaterThan(reqsBeforeT2);
      const reqsT2 = (await harness.controlGet<{ requests: StandinReq[] }>('/__control/standin-requests')).requests
        .slice(reqsBeforeT2)
        .filter((r) => !r.is_tool_result)
        .map((r) => r.last_user_text);
      observations['t2-partner-heard'] = reqsT2;
      const partnerNamedTodo = reqsT2.some((txt) => /T2_PARTIAL_QUOTE_Q|to-do|answers/i.test(txt) && txt.includes('Let us use Tokyo for canary'));
      if (!partnerNamedTodo) {
        faults.push(`R5 T2 [#6847]: partner did not read the answered to-do named above the partial-quote input: ${JSON.stringify(reqsT2)}`);
      }

      // Check /inbox 待办 for T2: partner0 answered (你回过了), whole1 NOT answered!
      await gotoWithRetry(page, `${origin}/inbox`, 25_000, issues);
      await page.locator('[data-inbox-filter="todo"]').first().click();
      await expect(page.locator(`[data-todo="${t2MsgId}:0"]`)).toBeVisible({ timeout: 12_000 });
      const t2States = await page.evaluate((mid) => {
        const read = (n: number) => {
          const el = document.querySelector(`[data-todo="${mid}:${n}"]`);
          return {
            present: Boolean(el),
            answered: el?.hasAttribute('data-todo-answered') ?? false,
            answeredWord: el?.querySelector('[data-todo-answered-word]')?.textContent?.trim() ?? null,
          };
        };
        return { partner0: read(0), whole1: read(1) };
      }, t2MsgId);
      observations['t2-states'] = t2States;
      await waitAllVisibleImagesLoaded(page);
      shots.push(await saveShot(page, outDir, 'desktop-t2-partial-quote-answered.png'));
      if (!(t2States.partner0.answered && t2States.partner0.answeredWord === '你回过了' && t2States.whole1.present && !t2States.whole1.answered)) {
        faults.push(`R5 T2 [#6847 partial quote]: expected partner0 answered & whole1 unanswered, got ${JSON.stringify(t2States)}`);
      }

      // -------------------------------------------------------------------------
      // T3: Plain answer without a quote -> neither partner :0 nor user :1 is marked answered!
      // -------------------------------------------------------------------------
      await gotoWithRetry(page, `${origin}/chat/ses_main`, 25_000, issues);
      await harness.controlPost('/__control/standin-script', {
        steps: [
          {
            cmd: `printf 'Plain question waiting for an unquoted message.' | vibe send main --todo 'T3_UNQUOTED_Q'`,
            hold_after: false,
          },
        ],
      });
      await page.locator('[contenteditable="true"]').first().click();
      await page.keyboard.type('Trigger T3 unquoted question', { delay: 8 });
      await page.locator(SEND_SEL).last().click();
      const t3Row = page.locator('[data-message-id]').filter({ hasText: 'Plain question waiting for an unquoted message.' }).last();
      await expect(t3Row).toBeVisible({ timeout: 30_000 });
      const t3MsgId = (await t3Row.getAttribute('data-message-id'))!;

      // Add user's whole-message mark (:1)
      await t3Row.locator('[data-message-bubble]').first().click();
      await expect(page.locator('[data-bar-todo]').first()).toBeVisible({ timeout: 8_000 });
      await page.locator('[data-bar-todo]').first().click();
      await page.waitForTimeout(300);

      // Send a plain reply without any quote or button
      const reqsBeforeT3 = (await harness.controlGet<{ requests: StandinReq[] }>('/__control/standin-requests')).requests.length;
      await page.locator('[contenteditable="true"]').first().click();
      await page.keyboard.type('Plain unquoted reply here', { delay: 8 });
      await page.locator(SEND_SEL).last().click();
      await expect.poll(
        async () => (await harness.controlGet<{ requests: StandinReq[] }>('/__control/standin-requests')).requests.length,
        { timeout: 25_000 },
      ).toBeGreaterThan(reqsBeforeT3);

      await gotoWithRetry(page, `${origin}/inbox`, 25_000, issues);
      await page.locator('[data-inbox-filter="todo"]').first().click();
      await expect(page.locator(`[data-todo="${t3MsgId}:0"]`)).toBeVisible({ timeout: 12_000 });
      const t3States = await page.evaluate((mid) => ({
        partner0Answered: document.querySelector(`[data-todo="${mid}:0"]`)?.hasAttribute('data-todo-answered') ?? null,
        whole1Answered: document.querySelector(`[data-todo="${mid}:1"]`)?.hasAttribute('data-todo-answered') ?? null,
      }), t3MsgId);
      observations['t3-states'] = t3States;
      if (t3States.partner0Answered !== false || t3States.whole1Answered !== false) {
        faults.push(`R5 T3 [#6847 unquoted reply]: expected neither :0 nor :1 answered, got ${JSON.stringify(t3States)}`);
      }
    }

    // -------------------------------------------------------------------------
    // T4: 收藏: 3 messages saved at different times -> middle one unsaved -> 撤销 restores
    //     it to its OLD middle place AT ONCE and AFTER A RELOAD; saved again by hand -> ON TOP!
    // -------------------------------------------------------------------------
    const [top1, top2, top3] = seed.topics;
    for (const top of [top1, top2, top3]) {
      await gotoWithRetry(page, `${origin}/chat/${top.id}`, 25_000, issues);
      const r = page.locator(`[data-message-id="${top.msg_id}"]`).first();
      await expect(r).toBeVisible({ timeout: 12_000 });
      await r.locator('[data-message-bubble]').first().click();
      await expect(page.locator('[data-bar-keep]').first()).toBeVisible({ timeout: 8_000 });
      await page.locator('[data-bar-keep]').first().click();
      await expect(r.locator('[data-kept-mark]').first()).toBeVisible({ timeout: 8_000 });
      await page.waitForTimeout(1_100);
    }

    const expectedInitial = [top3.msg_id, top2.msg_id, top1.msg_id];
    await gotoWithRetry(page, `${origin}/search`, 25_000, issues);
    await expect(page.locator('[data-kept-list]')).toBeVisible({ timeout: 12_000 });
    const orderInitial = await page.locator('[data-kept]').evaluateAll((els) => els.map((e) => e.getAttribute('data-kept') ?? ''));
    observations['t4-initial-order'] = orderInitial;
    if (JSON.stringify(orderInitial) !== JSON.stringify(expectedInitial)) {
      faults.push(`R5 T4 [initial]: expected ${JSON.stringify(expectedInitial)}, got ${JSON.stringify(orderInitial)}`);
    }

    // Unsave the MIDDLE item (top2.msg_id) and click 撤销
    const midRow = page.locator(`[data-kept="${top2.msg_id}"]`).first();
    await midRow.hover();
    await midRow.locator('[data-kept-unkeep]').first().click();
    await expect(page.locator(`[data-kept="${top2.msg_id}"]`)).toHaveCount(0, { timeout: 8_000 });
    const undoBtn = page.getByRole('button', { name: /撤销|Undo/i }).first();
    await expect(undoBtn).toBeVisible({ timeout: 8_000 });
    await undoBtn.click();
    await expect(page.locator(`[data-kept="${top2.msg_id}"]`)).toBeVisible({ timeout: 8_000 });

    const orderAfterUndoImmediate = await page.locator('[data-kept]').evaluateAll((els) => els.map((e) => e.getAttribute('data-kept') ?? ''));
    observations['t4-after-undo-immediate'] = orderAfterUndoImmediate;
    shots.push(await saveShot(page, outDir, 'desktop-t4-keeps-after-undo.png'));

    await reloadWithRetry(page, 25_000, issues);
    await expect(page.locator('[data-kept-list]')).toBeVisible({ timeout: 12_000 });
    const orderAfterUndoReload = await page.locator('[data-kept]').evaluateAll((els) => els.map((e) => e.getAttribute('data-kept') ?? ''));
    observations['t4-after-undo-reload'] = orderAfterUndoReload;

    if (
      JSON.stringify(orderAfterUndoImmediate) !== JSON.stringify(expectedInitial) ||
      JSON.stringify(orderAfterUndoReload) !== JSON.stringify(expectedInitial)
    ) {
      faults.push(
        `R5 T4 [#6847 Undo keep order]: expected middle restored to ${JSON.stringify(expectedInitial)}, immediate=${JSON.stringify(orderAfterUndoImmediate)}, reload=${JSON.stringify(orderAfterUndoReload)}`,
      );
    }

    if (!expectRc36Red) {
      // Now unsave top2 again (NO undo), save again by hand in its chat -> stands ON TOP [top2, top3, top1]!
      const midRow2 = page.locator(`[data-kept="${top2.msg_id}"]`).first();
      await midRow2.hover();
      await midRow2.locator('[data-kept-unkeep]').first().click();
      await expect(page.locator(`[data-kept="${top2.msg_id}"]`)).toHaveCount(0, { timeout: 8_000 });
      await page.waitForTimeout(1_100);

      await gotoWithRetry(page, `${origin}/chat/${top2.id}`, 25_000, issues);
      const r2 = page.locator(`[data-message-id="${top2.msg_id}"]`).first();
      await r2.locator('[data-message-bubble]').first().click();
      await expect(page.locator('[data-bar-keep]').first()).toBeVisible({ timeout: 8_000 });
      await page.locator('[data-bar-keep]').first().click();
      await expect(r2.locator('[data-kept-mark]').first()).toBeVisible({ timeout: 8_000 });

      await gotoWithRetry(page, `${origin}/search`, 25_000, issues);
      await expect(page.locator('[data-kept-list]')).toBeVisible({ timeout: 12_000 });
      const orderAfterManual = await page.locator('[data-kept]').evaluateAll((els) => els.map((e) => e.getAttribute('data-kept') ?? ''));
      observations['t4-after-manual-resave'] = orderAfterManual;
      const expectedTop = [top2.msg_id, top3.msg_id, top1.msg_id];
      if (JSON.stringify(orderAfterManual) !== JSON.stringify(expectedTop)) {
        faults.push(`R5 T4 [manual re-save]: expected ${JSON.stringify(expectedTop)} (top2 on top), got ${JSON.stringify(orderAfterManual)}`);
      }
      shots.push(await saveShot(page, outDir, 'desktop-t4-keeps-manual-on-top.png'));
    }

    await page.close().catch(() => {});
    await ctx.close().catch(() => {});
    egress = await assertZeroLoopbackViolations(
      harness as unknown as Parameters<typeof assertZeroLoopbackViolations>[0],
      violations,
    );
    observations['draft-conflict-409-count'] = issues.draftConflict409s?.length ?? 0;

    if (expectRc36Red) {
      // Negative proof on rc36: T1 & T4 MUST be red on rc36!
      observations['rc36-expected-red-faults'] = faults;
      expect(faults.length, `Expected T1/T4 to be RED on rc36, but got 0 faults!`).toBeGreaterThanOrEqual(2);
    } else {
      expect(issues.consoleErrors, `R5 T console errors: ${JSON.stringify(issues.consoleErrors)}`).toEqual([]);
      expect(issues.pageErrors, `R5 T page errors: ${JSON.stringify(issues.pageErrors)}`).toEqual([]);
      expect(issues.httpErrors, `R5 T HTTP errors: ${JSON.stringify(issues.httpErrors)}`).toEqual([]);
      expect(faults, `R5 T (#6847) faults:\n${faults.join('\n')}`).toEqual([]);
    }
  } finally {
    if (!expectRc36Red && (faults.length || issues.httpErrors.length || issues.consoleErrors.length || issues.pageErrors.length)) {
      await saveDiagnosticBundle(harness, outDir);
    }
    await writePointReport(outDir, label, engine, { faults, issues, observations, shots, egress });
    await harness.stop();
  }
});
