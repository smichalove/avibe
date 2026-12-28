"""With the key off an ordinary Session is what it was: one service of either version, the same acts, everything written down.

    python off.py VENV VENV WORKDIR OUT      runs the acts and writes what left for the model, what stands in the tables and what the page reads
    python off.py compare OLD_OUT NEW_OUT    lays the two side by side

Acts, all in an ordinary Vibey Session of a Project: a question; one that joins while it works; a Stop; an answer with a file and a picture;
a run from the command line with --sync; a letter from another Session; a fork; and the first page of a chat with 20,000 messages.
"""
import base64
import json
from pathlib import Path
import re
import sys

if sys.argv[1] == "compare":
    import difflib
    old, new = (json.loads(Path(path).read_text()) for path in sys.argv[2:4])
    same_version = sys.argv[4:] == ["same"]
    bad = 0
    #: What the gate deputy allows to differ between rc32 and rc33, and nothing else.
    ALLOWED = {
        "no callback any more": r"The dispatched Turn ended|read receipt|its last reply is below|Answer to letter|callback of run|Ended without writing back",
        "who is idle is named": r"is idle|has not answered",
        "a topic has a name too (Product 14234)": r"and a topic|, a Session and a topic|<<id\d+>>`, `#",
        "the words in a letter's line": r"message from \S+/\d+|answers your|write back when done|write back if something",
    }

    def must(ok, what):
        global bad
        bad += not ok
        print(("ok  " if ok else "BAD ") + what, flush=True)

    def apart(x, y):
        """Only where two long lines differ, with what stands around it."""
        p, q = re.findall(r"\w+|\W", x), re.findall(r"\w+|\W", y)
        return [("".join(p[max(0, i1 - 12):i1]), "".join(p[i1:i2])[:260], "".join(q[j1:j2])[:260])
                for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, p, q, autojunk=False).get_opcodes() if tag != "equal"][:12]

    def lay(what, a, b, whole=700):
        """Every place where the two lists differ, each called by what allows it."""
        why, none = [], 0
        for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            spots = [apart(x, y) for x, y in zip(a[a1:a2], b[b1:b2])] if a2 - a1 == b2 - b1 else None
            # What differs decides, not what else stands in the same row.
            pieces = "\n".join("".join(spot[1:]) for each in spots for spot in each) if spots and max(map(len, a[a1:a2] + b[b1:b2])) > 900 else "\n".join(a[a1:a2] + b[b1:b2])
            name = None if same_version else next((name for name, pattern in ALLOWED.items() if re.search(pattern, pieces)), None)
            why.append(name)
            none += name is None
            print(f"    {what}, {name or 'NOT ALLOWED'}:")
            if spots and spots[0] and len(a[a1]) > 900:
                for row, each in zip(a[a1:a2], spots):
                    print(f"      in {row[:110]!r} …")
                    for before, was, now in each:
                        print(f"        after {before!r}: old {was!r} new {now!r}")
            else:
                print(f"      old {json.dumps(a[a1:a2], ensure_ascii=False)[:whole]}\n      new {json.dumps(b[b1:b2], ensure_ascii=False)[:whole]}")
        must(not none, f"{what}: {len(a)} and {len(b)} pieces, {len(why)} places differ, {none} without a reason")

    def memory(side):
        """The last request of each chat holds all it remembers."""
        last = {}
        for request in side["requests"]:
            body = json.loads(request)
            last[re.findall(r"session: (<[^>]+>)", request)[-1]] = body  # A fork remembers whose it was first.
        return last

    def flat(messages):
        return [f"{message['role']}: " + (block.get("text") or json.dumps({key: value for key, value in block.items() if key != "cache_control"}, ensure_ascii=False, sort_keys=True))
                for message in messages for block in ([{"type": "text", "text": message["content"]}] if isinstance(message["content"], str) else message["content"])]

    a, b = memory(old), memory(new)
    must(list(a) == list(b) and len(a) == 3, f"the same three chats: {list(a)}")
    must("+every: speaking by vibe send is off." in new["key"], "the key is off")
    systems = [sorted({line for body in side.values() for block in ([body["system"]] if isinstance(body["system"], str) else [each["text"] for each in body["system"]]) for line in block.splitlines()}) for side in (a, b)]
    lay("the lines of the system prompt", *systems)
    lay("the tools", *[[json.dumps(tool, sort_keys=True, ensure_ascii=False) for tool in next(iter(side.values()))["tools"]] for side in (a, b)])
    for chat in a:
        lay(f"what {chat} remembers", flat(a[chat]["messages"]), flat(b[chat]["messages"]))
    for name in old["tables"]:
        lay(f"the table of {name}", old["tables"][name], new["tables"][name])
    for name in old["pages"]:
        lay(f"the page of {name}", *[[json.dumps(row, sort_keys=True, ensure_ascii=False) for row in side["pages"][name]["messages"]] for side in (old, new)])
    must(old["numbers"] == new["numbers"] == 0, f"no message of an ordinary chat has a number: {old['numbers']}, {new['numbers']}")
    must(old["run"] == new["run"], f"the script: {new['run'][:160]!r}" + ("" if old["run"] == new["run"] else f"\n    old {old['run'][:600]!r}"))
    print(f"    requests: {len(old['requests'])}, {len(new['requests'])}; first page of 20,000 messages, ms, median of 60 (fastest): old {old['ms']}, new {new['ms']}")
    must(new["ms"][0] < old["ms"][0] * 1.15 + 1, "and is as fast")
    print("ALL OK" if not bad else f"FAILED: {bad}", flush=True)
    raise SystemExit(1 if bad else 0)

import secrets  # noqa: E402
import shutil  # noqa: E402,F401
import sqlite3  # noqa: E402
import statistics  # noqa: E402
import subprocess  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import talk  # noqa: E402
from talk import HOME, MODEL, NEW, WORK, api, env, page, rows, until, up, vibe  # noqa: E402

OUT, FILES = Path(sys.argv[4]), WORK / "made"
PICTURE = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
bodies, done, other = [], set(), {}


def answer(messages):
    said = "\n".join(text for message in messages if message["role"] == "user" for text in talk.texts(message))
    asked = [name for name in re.findall(r"ACT-(\w+)", said) if name not in done]
    if not asked:
        return {"final": "Done."}
    name = asked[-1]
    done.add(name)
    if name == "work":
        return "sleep 7"
    if name == "stop":
        return "sleep 45"
    if name == "write":
        return f"vibe send {other['id']} <<'M'\nPlease look. ACT-letter\nM"
    if name == "file":
        return {"final": f"The [report](file://{FILES}/report.txt):\n\n![the hall](file://{FILES}/hall.png)\n\n---\n[Go on] | [Stop here]"}
    return {"final": f"Answer to {name}."}


class Listens(talk.Handler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.startswith("/v1/messages") and "count_tokens" not in self.path and b'"bash"' in body:
            bodies.append(body.decode())
        self.rfile = __import__("io").BytesIO(body)
        super().do_POST()


known = {}  # The three chats by name, wherever they stand.


def plain(text):
    """Ids and times out. The chats keep their names, any other id is called by the order it comes in within this one text:
    another id in the same place is a difference. Two chats work side by side, so nothing is ordered across them."""
    names = dict(known)

    def named(found):
        return names.setdefault(found[0], f"<id{len(names)}>")
    text = re.sub(r'("client_message_id\\?": ?\\?")[0-9a-f]{16}', r"\1RANDOM", text)
    # What was measured by a clock, by the names of these fields: nothing else is taken out.
    text = re.sub(r'(_(?:at|ms|us|s)\\?": ?)-?\d+(?:\.\d+)?(?:e-?\d+)?', r"\1CLOCK", text)
    text = text.replace(str(WORK), "WORK").replace(str(NEW), "VENV")
    text = re.sub(r"\b(?:ses|trn_|msg_|toolu_|proj_|agt_|dlv_|med_|top)[a-z0-9_-]{10,}\b|\b[a-z]{2,8}_[0-9a-f]{10,40}\b|\bsha256:[0-9a-f]{64}\b|\b[0-9a-f]{12}\b|\b[0-9a-f]{32}\b|\b[0-9a-f]{8}-[0-9a-f-]{27}\b", named, text)
    text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z| ?UTC[+-]\d\d:\d\d|[+-]\d\d:\d\d)?", "TIME", text)
    return re.sub(r"\b\d\d:\d\d(?::\d\d)?\b", "TIME", re.sub(r"(/api/media/)[\w-]+", r"\1M", text))


def turn_over(chat):
    until(lambda: (state := api(f"sessions/{chat}/turn-state"))["foreground"] == "idle" and not state["in_flight"] and not state["pending_input_count"], 90, "the Turn has ended")
    time.sleep(2)


def new_chat(project):
    chat = api("sessions", {"agent_backend": "vibey", "agent_name": "vibey", "project_id": project, "model": MODEL})["id"]
    api(f"sessions/{chat}", {"model": MODEL}, "PATCH")
    return chat


def send(chat, words):
    api(f"sessions/{chat}/messages", {"text": words, "metadata": {"client_message_id": secrets.token_hex(8)}})


def main():
    for folder in (WORK / "home", HOME, FILES, WORK / "project"):
        folder.mkdir(parents=True)
    (FILES / "report.txt").write_text("the report")
    (FILES / "hall.png").write_bytes(PICTURE)
    talk.answer = answer
    threading.Thread(target=talk.ThreadingHTTPServer(("127.0.0.1", talk.PORT), Listens).serve_forever, daemon=True).start()
    subprocess.run([f"{NEW}/bin/python", "-c", talk.SEED], env=env(NEW), cwd=WORK, check=True, timeout=60)
    up(NEW, "the service")
    until(lambda: talk.model_source() or True, 240, "the stand-in is a source")
    api("settings/experimental/topic-list", {"enabled": True}, "PUT")  # As on his Mac: topics on, the key off.
    project = api("projects", {"folder_path": str(WORK / "project")})
    project = project.get("project", project)["id"]
    chat, other["id"] = new_chat(project), new_chat(project)
    bodies.clear()
    send(chat, "What is left? ACT-one")
    turn_over(chat)
    send(chat, "Work on it. ACT-work")
    time.sleep(3)
    send(chat, "And beside it? ACT-joins")
    turn_over(chat)
    send(chat, "Take long. ACT-stop")
    time.sleep(5)
    api(f"sessions/{chat}/cancel", {})
    turn_over(chat)
    send(chat, "The file, please. ACT-file")
    turn_over(chat)
    run = subprocess.run([f"{NEW}/bin/vibe", "send", chat, "--when", "next"], input="From a script. ACT-script",
                         env=env(NEW), cwd=WORK, capture_output=True, text=True, timeout=120)
    turn_over(chat)
    send(chat, "Write to the other one. ACT-write")
    turn_over(chat)
    turn_over(other["id"])
    # The other one did not write back: its receipt comes to this chat by itself, and the fork is to take it along each time.
    until(lambda: rows("SELECT 1 FROM messages WHERE session_id=? AND author='harness' AND (content_text LIKE '%Answer to letter%' OR content_text LIKE '%idle%')", chat), 120, "the receipt is there, or that it is idle")
    turn_over(chat)
    fork = api(f"sessions/{chat}/fork", {})
    fork = fork.get("session", fork)["id"]
    send(fork, "In the fork. ACT-fork")
    turn_over(fork)
    time.sleep(4)
    chats = {"the chat": chat, "the other one": other["id"], "the fork": fork}
    ids = json.dumps(list(chats.values()))
    known.update({one: f"<{name}>" for name, one in chats.items()})
    asked = [json.dumps(json.loads(body), sort_keys=True, ensure_ascii=False) for body in bodies]
    asked.sort(key=lambda body: list(chats.values()).index(re.findall(r"session: (ses\w+)", body)[-1]))  # Stable: each chat in its own order.
    out = {
        "requests": [plain(body) for body in asked],
        "pages": {name: json.loads(plain(json.dumps({"messages": page(one), "unread": api(f"sessions/{one}/bootstrap")["unread_count"]}, sort_keys=True, ensure_ascii=False)))
                  for name, one in chats.items()},
        "tables": {name: [plain(json.dumps(row, ensure_ascii=False)) for row in rows(sql, *[ids] * sql.count("?"))] for name, sql in {
            "messages": "SELECT session_id, author, type, source, content_text, content_json, metadata_json, context_seq FROM messages WHERE session_id IN (SELECT value FROM json_each(?)) ORDER BY (SELECT key FROM json_each(?) WHERE value=session_id), context_seq IS NULL, context_seq, created_at, rowid",
            "letters": "SELECT sender_session_id, receiver_session_id, wished, held_state, reply_wanted, answers FROM agent_messages WHERE receiver_session_id IN (SELECT value FROM json_each(?)) ORDER BY number",
            "turns": "SELECT session_id, state, terminal_outcome, start_receipt_outcome, settled_by FROM session_turns WHERE session_id IN (SELECT value FROM json_each(?)) ORDER BY (SELECT key FROM json_each(?) WHERE value=session_id), created_at",
            "runs": "SELECT session_id, run_type, status, source_kind, result_text FROM agent_runs WHERE session_id IN (SELECT value FROM json_each(?)) ORDER BY (SELECT key FROM json_each(?) WHERE value=session_id), created_at",
        }.items()},
        "clock": [list(row) for row in rows("SELECT created_at, context_seq, author, type, substr(coalesce(content_text, ''), 1, 40) FROM messages WHERE session_id=? ORDER BY created_at, rowid", chat)],
        "numbers": rows("SELECT count(*) FROM agent_messages WHERE room_message_id IS NOT NULL AND receiver_session_id IN (SELECT value FROM json_each(?))", ids)[0][0],
        "run": plain(run.stdout + run.stderr),
        "key": subprocess.run([f"{NEW}/bin/vibe", "bot", "speaking", "+every"], env=env(NEW), cwd=WORK, capture_output=True, text=True, timeout=60).stdout,
    }
    # A long chat, and its first page.
    long = new_chat(project)
    with sqlite3.connect(HOME / "state" / "vibe.sqlite", timeout=60) as conn:
        scope = conn.execute("SELECT scope_id FROM agent_sessions WHERE id=?", (long,)).fetchone()[0]
        conn.executemany("INSERT INTO messages (id, scope_id, session_id, platform, author, type, source, content_text, content_json, metadata_json, created_at, updated_at) VALUES (?,?,?,'avibe',?,?,?,?,?,'{}',?,?)", [
            (f"long{n:06}", scope, long, "user" if n % 2 else "agent", "user" if n % 2 else "result", "user" if n % 2 else "agent", f"word {n}", json.dumps({"text": f"word {n}"}),
             f"2026-12-{1 + n // 1000:02}T{n % 1000 // 60:02}:{n % 60:02}:00.000000Z", f"2026-12-{1 + n // 1000:02}T{n % 1000 // 60:02}:{n % 60:02}:00.000000Z") for n in range(20_000)])
    took = []
    for _ in range(70):
        begun = time.perf_counter()
        page(long)
        took.append((time.perf_counter() - begun) * 1000)
    out["ms"] = [round(statistics.median(took[10:]), 1), round(min(took[10:]), 1)]
    OUT.write_text(json.dumps(out, ensure_ascii=False))
    print(f"    {len(out['requests'])} requests, {sum(len(rows_) for rows_ in out['tables'].values())} rows, first page {out['ms']} ms", flush=True)
    vibe(NEW, "stop")


try:
    main()
finally:
    subprocess.run([f"{NEW}/bin/vibe", "stop"], env=env(NEW), capture_output=True, timeout=120)
