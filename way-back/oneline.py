"""One line above every input (#6616), on a real service: rc30, new, rc30, new. After each input the script reads what the model really got.

    python oneline.py OLD_VENV NEW_VENV WORKDIR
"""
import base64
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).parent))
import talk  # noqa: E402
from talk import HOME, MODEL, NEW, OLD, WORK, api, must, page, rows, until, up, vibe  # noqa: E402

go, given, ran, receipts, results = threading.Event(), [], set(), [], {}
go.set()
AT = r"20\d\d-\d\d-\d\d \d\d:\d\d UTC[+-]\d\d:\d\d"
VOICE = "[voice: may contain speech-recognition errors]"
BACK = "[write back when done: also when you need a decision or when a problem changes the plan; not for progress. vibe send with the address in its line.]"
QUIET = "[no reply needed: if you do not do it, tell the sender]"
LATE = "[late: check that it still applies before acting]"
UNREAD = "[unread: vibe inbox read prints them]"
ENDED = "[ended without writing back: follow up only if you were waiting on it]"


def answer(messages):
    """Writes down every new text. Runs a command it is told once, answers his PLEASE ANSWER, and a letter that says REPLY."""
    for message in messages:
        for block in message["content"] if isinstance(message["content"], list) else ():
            if block["type"] == "tool_result" and block["tool_use_id"] not in results:
                content = block.get("content")
                results[block["tool_use_id"]] = content if isinstance(content, str) else " ".join(each.get("text", "") for each in content or [])
                print(f"    > {' '.join(results[block['tool_use_id']].split())[:260]}", flush=True)
        if message["role"] == "user":
            for text in talk.texts(message):
                if text not in given:
                    given.append(text)
    said = "\n".join(talk.texts(messages[-1])) if messages[-1]["role"] == "user" else ""
    if "HOLD" in said:
        go.wait(170)
    # One input at a time: each has its own header, and its words belong to that one.
    for text in (text for message in messages if message["role"] == "user" for text in talk.texts(message)):
        for number, command in re.findall(r"RUN:(\d+):([A-Za-z0-9+/=]+)", text):
            if number not in ran:
                ran.add(number)
                return base64.b64decode(command).decode()
        his, letter = re.search(r"\[Topic (\S+?)/(\d+)", text), re.search(r"message from ([^\s/]+)/(\d+)", text)
        if his and "PLEASE ANSWER" in text and his.groups() not in ran:
            ran.add(his.groups())
            return f"vibe send {his[1]}/{his[2]} <<'M'\nHeard {his[2]}.\nM"
        if letter and "REPLY" in text and letter.groups() not in ran:
            ran.add(letter.groups())
            return f"vibe send {letter[1]}/{letter[2]} --no-reply <<'M'\nIt is done, {letter[2]}.\nM"
    return None


def got(words, *, within=90):
    """The header lines that stood above these words when the model was given them."""
    text = until(lambda: next((text for text in given if words in text and text.lstrip().startswith("[")), None), within, f"the model gets {words!r}")
    lines = text.splitlines()
    end = next(n for n, line in enumerate(lines) if words in line)
    print("\n".join(f"    | {line}" for line in lines[:end + 1]), flush=True)
    return lines[:end]


def is_(lines, what, line, *sentences):
    must(len(lines) == 1 + len(sentences) and bool(re.fullmatch(line, lines[0])) and lines[1:] == list(sentences), what)


def write(chat, words, **metadata):
    api(f"sessions/{chat}/messages", {"text": words, "metadata": {"client_message_id": str(time.time_ns()), **metadata}})


def order(chat, command):
    write(chat, f"RUN:{time.time_ns()}:" + base64.b64encode(command.encode()).decode())


def idle(chat, seconds=90):
    def quiet():
        state = api(f"sessions/{chat}/turn-state")
        return state["foreground"] == "idle" and not state["in_flight"] and not state["pending_input_count"]
    until(quiet, seconds, f"{chat} is idle")
    time.sleep(1.5)
    until(quiet, seconds, f"{chat} is idle")


def number_of(words):
    return until(lambda: rows("SELECT m.number FROM agent_messages m JOIN agent_runs r ON r.id = m.run_id WHERE r.prompt LIKE ?", f"%{words}%"), 60, f"a letter {words!r}")[0][0]


def on_new(topic, other, turn):
    """Every kind of input; ``turn``: which visit to the new version this is. What was said on an earlier one is still seen."""
    first = turn == 1
    left = "" if first else ", 1 unread"  # Kept on the first visit, and nobody has read it since.
    write(topic, f"Spoken {turn}a. PLEASE ANSWER", input="voice")
    lines = got(f"Spoken {turn}a.")
    hint = [f"[No title yet. Once the subject is clear: vibe topic title {topic} 'short title']"]
    # On the second visit rc30 has said the older words for it meanwhile; its own of the first visit still count.
    is_(lines, "a spoken message: its line, and what explains it" + ("" if first else " not again"), rf"\[Topic {topic}/\d+, {AT}, voice{left}\]", *([*hint, VOICE] if first else []))
    idle("ses_main")
    write(topic, f"Spoken {turn}b. PLEASE ANSWER", input="voice")
    is_(got(f"Spoken {turn}b."), "the next spoken message: its line alone", rf"\[Topic {topic}/\d+, {AT}, voice{left}\]")
    idle("ses_main")

    order(other, f"vibe send main <<'M'\nLetter {turn}a. REPLY\nM")
    is_(got(f"Letter {turn}a."), "a letter says that somebody waits", rf"\[Harness: message from {other}/\d+, {AT}, write back when done{left}\]", *([BACK] if first else []))
    a = number_of(f"Letter {turn}a.")
    is_(got(f"It is done, {a}."), "its answer names the letter by its number and first words",
        rf'\[Harness: message from main/\d+, answers your {a} "Letter {turn}a\. REPLY", {AT}, no reply needed\]', QUIET)
    idle("ses_main")
    idle(other)

    go.clear()
    write("ses_main", f"HOLD {turn}")
    until(lambda: any(f"HOLD {turn}" in text for text in given), 60, "the partner is busy")
    order(other, f"vibe send main --when next <<'M'\nLetter {turn}b.\nM\nvibe send main --when next <<'M'\nLetter {turn}c.\nM")
    b, c = number_of(f"Letter {turn}b."), number_of(f"Letter {turn}c.")
    until(lambda: rows("SELECT count(*) FROM message_deliveries d JOIN agent_runs r ON r.delivery_id = d.id JOIN agent_messages m ON m.run_id = r.id "
                       "WHERE d.state = 'queued' AND m.number IN (?, ?)", b, c)[0][0] == 2, 30, "both letters wait")
    with sqlite3.connect(HOME / "state" / "vibe.sqlite", timeout=30) as conn:  # The first of them has waited for 24 minutes.
        assert conn.execute("UPDATE agent_runs SET created_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-24 minutes') WHERE id = (SELECT run_id FROM agent_messages WHERE number = ?)", (b,)).rowcount == 1
    go.set()
    lines = got(f"Letter {turn}b.")
    is_(lines, "two letters that waited together: each says what is so for it",
        rf"\[Harness: message from {other}/{b}, written (\d\d-\d\d )?\d\d:\d\d, 24 minutes late, write back when done; message from {other}/{c}, write back when done, {AT}{left}\]", *([LATE] if first else []))
    must(sum(f"Letter {turn}c." in text for text in given) >= 1, "both of them are there")
    idle("ses_main")
    order("ses_main", f"vibe send {other} <<'M'\nLetter {turn}d that nobody answers.\nM")
    idle(other)
    text = until(lambda: next((text for text in reversed(given) if text.lstrip().startswith(f"[Harness: read receipt from #<{other}>") and text not in receipts), None), 150, "the receipt")
    receipts.append(text)
    print("\n".join(f"    | {line}" for line in text.splitlines()), flush=True)
    is_([line for line in text.splitlines() if line.startswith("[")], "a letter that was never answered: the receipt says so in its line",
        rf'\[Harness: read receipt from #<{other}>( "[^"]*")?, {AT}, ended without writing back(, its last reply is below)?{left}\]', *([ENDED] if first else []))
    idle("ses_main")

    order(other, f"vibe send main --when later <<'M'\nKept {turn}.\nM")
    idle(other)
    write(topic, f"After the kept one {turn}. PLEASE ANSWER")
    is_(got(f"After the kept one {turn}."), "what waits is a number in the line", rf"\[Topic {topic}/\d+, {AT}, {1 if first else 2} unread\]", *([UNREAD] if first else []))
    idle("ses_main")

    when = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() + 8))
    done = subprocess.run([f"{NEW}/bin/vibe", "task", "add", "--name", f"oven {turn}, voice, 3 unread", "--session-id", "ses_main", "--at", when, "--message", f"Look at the oven {turn}"],
                          env=talk.env(NEW), cwd=WORK, capture_output=True, text=True, timeout=60)
    must(done.returncode == 0, f"a Task is set {done.stderr[-200:]}")
    is_(got(f"Look at the oven {turn}"), "a Task: its name stands in quotes and says no fact", rf'\[Harness: Task \w+ "oven {turn}, voice, 3 unread", {AT}(, {1 if first else 2} unread)?\]')
    idle("ses_main")


def everyone_answered(topic, label):
    asked = [row["number"] for row in page(topic) if row["author"] == "user"]
    heard = [int(row["text"].split()[1].rstrip(".")) for row in page(topic) if row["author"] == "agent" and (row["text"] or "").startswith("Heard ")]
    must(asked == heard, f"{label}: every question in the topic has its answer {asked} {heard}")


def main():
    for folder in (WORK / "home", HOME, WORK / "project"):
        folder.mkdir(parents=True)
    talk.answer = answer
    threading.Thread(target=talk.ThreadingHTTPServer(("127.0.0.1", talk.PORT), talk.Handler).serve_forever, daemon=True).start()
    subprocess.run([f"{OLD}/bin/python", "-c", talk.SEED], env=talk.env(OLD), cwd=WORK, check=True, timeout=60)
    up(OLD, "rc30, first")
    until(lambda: talk.model_source() or True, 240, "the stand-in is a source")
    api("sessions/main")
    api("sessions/ses_main", {"model": MODEL}, "PATCH")
    api("settings/experimental/topic-list", {"enabled": True}, "PUT")
    topic = api("sessions", {"partner": "main", "project_id": None})["id"]
    project = api("projects", {"folder_path": str(WORK / "project")})

    def another():
        """An ordinary Session. A fresh one for each visit: who was once asked by the partner reports to it, and is owed nothing."""
        made = api("sessions", {"agent_backend": "vibey", "project_id": project.get("project", project)["id"], "model": MODEL})["id"]
        api(f"sessions/{made}", {"model": MODEL}, "PATCH")
        return made

    other = another()
    write(topic, "Tea on rc30. PLEASE ANSWER", input="voice")
    old = got("Tea on rc30.")
    must(old[0].startswith(f"[Topic {topic}/") and len(old) >= 4, "rc30: the lines of today")
    order(other, "vibe send main <<'M'\nLetter on rc30. REPLY\nM")
    got("Letter on rc30.")
    idle("ses_main")
    idle(other)
    vibe(OLD, "stop")

    up(NEW, "new, first")
    on_new(topic, other, 1)
    everyone_answered(topic, "new")
    said = [(row["author"], row["text"]) for row in page(topic)]
    must(not any("[Topic" in (text or "") or "[Harness" in (text or "") for _, text in said), "nothing of it stands in the chat")
    vibe(NEW, "stop")

    up(OLD, "rc30, way back")
    write(topic, "Coffee on rc30. PLEASE ANSWER", input="voice")
    must(got("Coffee on rc30.")[0].startswith(f"[Topic {topic}/"), "rc30: goes on in the same chat with its own lines")
    order(other, "vibe send main <<'M'\nAnother letter on rc30. REPLY\nM")
    got("Another letter on rc30.")
    idle("ses_main")
    idle(other)
    everyone_answered(topic, "rc30")
    vibe(OLD, "stop")

    up(NEW, "new, again")
    on_new(topic, another(), 2)
    everyone_answered(topic, "new, again")
    vibe(NEW, "stop")
    broken = [line for path in (HOME / "logs").glob("vibe_*.log") for line in path.read_text(errors="replace").splitlines()
              if any(sign in line for sign in ("Could not read what Session", "TranscriptError", "different rendering facts", "KeyError", "Late timing lookup failed"))]
    must(not broken, f"nothing of it in the logs {broken[:3]}")
    print("ALL OK" if not talk.bad else f"FAILED: {len(talk.bad)}", flush=True)
    return 1 if talk.bad else 0


try:
    code = main()
except SystemExit as stop:
    print(f"BAD {stop}", flush=True)
    code = 1
finally:
    for venv in (NEW, OLD):
        subprocess.run([f"{venv}/bin/vibe", "stop"], env=talk.env(venv), capture_output=True, timeout=120)
raise SystemExit(code)
