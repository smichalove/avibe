"""Row 1: the copy of all words (migration 0152), over the update and the way back: rc30, new, rc30, new, one home with a long past.

    python row1.py OLD_VENV NEW_VENV WORKDIR

Every search is asked by the real command and by the page's own search. Wherever it is asked, the rows are those rc30 found.
"""
import json
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import threading
import time
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).parent))
import talk  # noqa: E402
from talk import HOME, MODEL, NEW, OLD, WORK, api, env, heard, must, rows, say, settled, until, up, vibe  # noqa: E402

PAST = 90_000  # Enough that the copy is still being filled when the first searches are asked.
DAY = "2026-12-10T0"
#: Kinds of searches people and Agents really ask: a word, two letters, two Chinese letters, a time alone; in the talk and in the raw table.
ASKED = {
    "a rare word, in the talk": "SELECT session_id, at, topic, role, text FROM transcript WHERE text LIKE '%Zwiebelkuchen%' ORDER BY at DESC, message_id DESC",
    "two Chinese letters, in the talk": "SELECT session_id, at, topic, role, text FROM transcript WHERE text LIKE '%蘑菇%' ORDER BY at DESC, message_id DESC",
    "two rare letters, in the talk": "SELECT session_id, at, topic, role, text FROM transcript WHERE text LIKE '%qz%' ORDER BY at DESC, message_id DESC",
    "a frequent word, the newest": "SELECT session_id, at, topic, role, text FROM transcript WHERE text LIKE '%tomato%' ORDER BY at DESC, message_id DESC",
    "a time alone, in the talk": f"SELECT session_id, at, topic, role, text FROM transcript WHERE at >= '{DAY}8:00:00Z' AND at < '{DAY}8:05:00Z' ORDER BY at DESC, message_id DESC",
    "a time alone, in the messages": f"SELECT id, session_id, created_at, content_text FROM messages WHERE created_at >= '{DAY}8:00:00Z' AND created_at < '{DAY}8:05:00Z' ORDER BY created_at DESC, id DESC",
    "a rare word, in the messages": "SELECT id, session_id, created_at, content_text FROM messages WHERE content_text LIKE '%Zwiebelkuchen%' ORDER BY created_at DESC, id DESC",
}


def ask(venv, statement):
    began = time.monotonic()
    done = subprocess.run([f"{venv}/bin/vibe", "data", "query", "--limit", "100", "--sql", statement], env=env(venv), cwd=WORK, capture_output=True, text=True, timeout=300)
    if done.returncode:
        raise SystemExit(f"{statement}: {done.returncode}\n{done.stdout[-800:]}\n{done.stderr[-800:]}")
    return json.loads(done.stdout)["rows"], time.monotonic() - began


def found(venv, word):
    """How many messages of the talk have it, by the command, and how many the page's search shows."""
    by_command, _ = ask(venv, f"SELECT message_id FROM transcript WHERE text LIKE '%{word}%'")
    shown = api(f"search/messages?limit=50&q={quote(word)}")
    return len(by_command), json.dumps(shown, ensure_ascii=False).count(word) > 0


def everything(venv, label):
    out, took = {}, []
    for name, statement in ASKED.items():
        out[name], seconds = ask(venv, statement)
        took.append(f"{name} {seconds:.1f} s ({len(out[name])})")
    print(f"    {label}: " + "; ".join(took), flush=True)
    return out


def same(before, after, label):
    different = [name for name in ASKED if before[name] != after[name]]
    must(not different, f"{label}: the same rows for all {len(ASKED)} kinds of searches" + (f", but not for {different}" if different else ""))


def state():
    return rows("SELECT ready FROM message_search_words_state") or [(0,)]


def in_step(label):
    (missing,), = rows("SELECT count(*) FROM messages m LEFT JOIN message_search_words w ON w.message_id = m.id WHERE m.content_text != '' AND w.text IS NOT m.content_text")
    (left,), = rows("SELECT count(*) FROM message_search_words w LEFT JOIN messages m ON m.id = w.message_id WHERE m.id IS NULL OR m.content_text = ''")
    must((missing, left) == (0, 0), f"{label}: the copy has every word as it stands now, and none that is gone ({missing}, {left})")


def quiet():
    if MODEL_THERE[0]:
        settled()
    else:
        time.sleep(5)


def past(talk_, chats):
    """A long past, written with the service stopped: what the update has to copy."""
    rng, words = random.Random(7), "tomato basil oven salt bread lemon river train window paper 番茄 面包 火车 今天 明天 可以 不行".split()
    with sqlite3.connect(HOME / "state" / "vibe.sqlite") as conn:
        conn.row_factory = sqlite3.Row
        his = dict(conn.execute("SELECT * FROM messages WHERE session_id = ? AND author = 'user' LIMIT 1", (talk_,)).fetchone())
        templates = [his, {**his, "author": "agent", "type": "result", "source": "agent", "author_id": None, "author_name": None}]
        columns = list(templates[0])
        batch = []
        for n in range(PAST):
            row = dict(templates[n % 2])
            text = " ".join(rng.choices(words, k=rng.randint(6, 60)))
            if n % 30_000 == 11:
                text += " Zwiebelkuchen"
            if n % 30_000 == 12:
                text += " 蘑菇汤"
            if n % 30_000 == 13:
                text += " aqzb"
            at = f"2026-12-{1 + n // 4000:02d}T{(n // 167) % 24:02d}:{(n // 3) % 60:02d}:{n % 60:02d}.{n % 1000:03d}000Z"
            row.update(id=f"past{n:07d}", session_id=chats[n % len(chats)], content_text=text, content_json=json.dumps({"text": text}, ensure_ascii=False),
                       created_at=at, updated_at=at, delivered_at=at, read_at=at)
            for key in ("native_message_id", "context_seq", "parent_native_message_id"):
                if key in row:
                    row[key] = None
            batch.append([row[key] for key in columns])
        conn.executemany(f"INSERT INTO messages ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})", batch)


#: Whether the partner has a model on this machine. A hosted Mac does not take the stand-in; then only he says something.
MODEL_THERE = [True]


def answered(chat, words):
    mine = say(chat, words + " PLEASE ANSWER")
    return mine, heard(chat, mine) if MODEL_THERE[0] else mine


def main():
    for folder in (WORK / "home", HOME):
        folder.mkdir(parents=True)
    threading.Thread(target=talk.ThreadingHTTPServer(("127.0.0.1", talk.PORT), talk.Handler).serve_forever, daemon=True).start()
    subprocess.run([f"{OLD}/bin/python", "-c", talk.SEED], env=env(OLD), cwd=WORK, check=True, timeout=60)

    up(OLD, "rc30, first")
    try:
        until(lambda: talk.model_source() or True, 90, "the stand-in is a source")
    except SystemExit as why:
        if sys.platform != "darwin":
            raise
        MODEL_THERE[0] = False
        print(f"    NO MODEL ON THIS MACHINE, so only he says something: {str(why).splitlines()[0]}", flush=True)
    api("sessions/main")
    if MODEL_THERE[0]:
        api("sessions/ses_main", {"model": MODEL}, "PATCH")
    api("settings/experimental/topic-list", {"enabled": True}, "PUT")
    chats = [api("sessions", {"partner": "main", "project_id": None})["id"] for _ in range(3)]  # He talks in these.
    long = [api("sessions", {"partner": "main", "project_id": None})["id"] for _ in range(3)]  # The long past stands in those.
    answered(chats[0], "Apfelmus on rc30.")
    quiet()
    vibe(OLD, "stop")
    past(chats[0], long)
    up(OLD, "rc30, with a long past")
    before = everything(OLD, "rc30")
    must([len(before[name]) for name in ASKED][:4] == [3, 3, 3, 100] and all(before.values()), "rc30 finds what was planted: three of each rare one")
    must(found(OLD, "Apfelmus") == (1, True), "rc30: what he said is found")
    vibe(OLD, "stop")

    up(NEW, "new, first")
    must(state()[0][0] == 0, "new: the copy is still being filled")
    first, seconds = ask(NEW, ASKED["a rare word, in the talk"])
    must(first == before["a rare word, in the talk"] and state()[0][0] == 0, f"new, before the filling is through: a search finds the same ({seconds:.1f} s)")
    answered(chats[0], "Quittengelee while it fills.")
    must(found(NEW, "Quittengelee")[0] == 1, "new, before the filling is through: what he says now is found at once")
    print(f"    the copy is {'still being filled' if state()[0][0] == 0 else 'full by now'}", flush=True)
    began = time.monotonic()
    until(lambda: state()[0][0] == 1, 900, "the copy is full")
    print(f"    full after another {time.monotonic() - began:.0f} s", flush=True)
    in_step("new, full")
    same(before, everything(NEW, "new, full"), "new, full")
    must(found(NEW, "Quittengelee") == found(NEW, "Apfelmus") == (1, True), "new, full: what he said on either version is found, by the command and by the page")
    quiet()
    vibe(NEW, "stop")

    up(OLD, "rc30, way back")
    same(before, everything(OLD, "rc30, way back"), "rc30 on the newer database")
    _, reply = answered(chats[1], "Rhabarber on the way back.")
    quiet()
    done = subprocess.run([f"{OLD}/bin/vibe", "data", "query", "--sql", "SELECT 1 AS one"], env=env(OLD), cwd=WORK, capture_output=True, text=True, timeout=60)
    must(done.returncode == 0 and found(OLD, "Rhabarber") == (1, True) and found(OLD, "Quittengelee") == (1, True), "rc30: what was said on either version is found")
    # An older version changes a word of a message and takes one away; it knows nothing of the copy.
    with sqlite3.connect(HOME / "state" / "vibe.sqlite", timeout=30) as conn:
        conn.execute("UPDATE messages SET content_text = replace(content_text, 'Zwiebelkuchen', 'Flammkuchen') WHERE id = 'past0000011'")
        conn.execute("DELETE FROM messages WHERE id = 'past0030011'")
    in_step("rc30, after it wrote, changed and removed messages")
    before = everything(OLD, "rc30, after its changes")
    must(len(before["a rare word, in the talk"]) == 1 and bool(reply), "rc30: the changed and the removed one are not found any more")
    vibe(OLD, "stop")

    up(NEW, "new, again")
    must(state()[0][0] == 1, "new: the copy counts as full at once, nothing is filled again")
    in_step("new, again")
    same(before, everything(NEW, "new, again"), "new, again")
    must(found(NEW, "Rhabarber") == found(NEW, "Quittengelee") == found(NEW, "Apfelmus") == (1, True) and found(NEW, "Flammkuchen")[0] == 1,
         "new: what rc30 wrote and changed meanwhile is found")
    answered(chats[2], "Mirabellen at the end.")
    must(found(NEW, "Mirabellen") == (1, True), "new: and what is said now")
    quiet()
    vibe(NEW, "stop")
    broken = [line for path in (HOME / "logs").glob("vibe_*.log") for line in path.read_text(errors="replace").splitlines()
              if any(sign in line for sign in ("copy of the words failed", "index maintenance failed", "IntegrityError", "no such column", "no such table", "malformed"))]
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
        subprocess.run([f"{venv}/bin/vibe", "stop"], env=env(venv), capture_output=True, timeout=120)
raise SystemExit(code)
