"""Chat apps with the key off: what a stand-in Telegram, the model and the tables get, one version beside the other.

    OUT=FILE python offchat.py WORKDIR vibey        runs the acts
    python offchat.py compare OLD_OUT NEW_OUT       lays the two side by side
"""
import sys
if sys.argv[1] == "compare":
    import difflib
    import json
    import re
    from pathlib import Path
    old, new = (json.loads(Path(path).read_text()) for path in sys.argv[2:4])
    bad = 0

    def must(ok, what):
        global bad
        bad += not ok
        print(("ok  " if ok else "BAD ") + what, flush=True)

    def apart(x, y):
        p, q = re.findall(r"\w+|\W", x), re.findall(r"\w+|\W", y)
        return [("".join(p[max(0, i1 - 12):i1]), "".join(p[i1:i2])[:300], "".join(q[j1:j2])[:300])
                for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, p, q, autojunk=False).get_opcodes() if tag != "equal"][:12]

    for part in old:
        for name in old[part]:
            x, y = old[part][name], new[part].get(name, [])
            spots = [each for each in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes() if each[0] != "equal"]
            for tag, i1, i2, j1, j2 in spots:
                if i2 - i1 == j2 - j1:
                    for was, now in zip(x[i1:i2], y[j1:j2]):
                        for before, one, two in apart(was, now):
                            print(f"    {part} of {name}, after {before!r}: old {one!r} new {two!r}")
                else:
                    print(f"    {part} of {name}: old {json.dumps(x[i1:i2], ensure_ascii=False)[:900]}\n        new {json.dumps(y[j1:j2], ensure_ascii=False)[:900]}")
            must(not spots, f"{part} of {name}: {len(x)} and {len(y)} pieces, {len(spots)} places differ")
    must(old.keys() == new.keys() and all(old[part].keys() == new[part].keys() for part in old), "the same acts")
    print("ALL OK" if not bad else f"FAILED: {bad}", flush=True)
    raise SystemExit(1 if bad else 0)

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys  # noqa: F811
import threading
import time

BACKEND, _, SCENE = sys.argv[2].partition("-")  # vibey-2: the same once more.
sys.argv = [sys.argv[0], str(Path(sys.executable).parent.parent), str(Path(sys.executable).parent.parent), sys.argv[1]]
sys.path.insert(0, str(Path(__file__).parent))
import talk  # noqa: E402
from talk import HOME, NEW, PORT, WORK, api, must, rows, until, up, vibe  # noqa: E402

_plain = talk.env


def env(venv):
    more = {key: os.environ[key] for key in ("VIBE_MODEL_HUB_ENGINE_MANIFEST_PATH", "NO_PROXY") if key in os.environ}
    return {**_plain(venv), **more, "VIBE_MODEL_HUB_ENABLED": "1", "VIBE_STARTUP_DEPENDENCY_RECONCILE": "0", "VIBE_TMUX_OFFLINE": "1", "VIBE_GIT_OFFLINE": "1",
            "VIBE_RIPGREP_OFFLINE": "1", "VIBE_VOICE_CODEC_OFFLINE": "1", "VIBE_CLOUDFLARED_OFFLINE": "1", "PATH": f"{NEW}/bin:{os.environ['PATH']}"}


talk.env = env
MODEL = talk.MODEL = "claude-sonnet-4-6"
FINAL, GROUP = "The final message. It is long enough to be seen by everybody, if anybody were shown it.", -100123
SHELLS = {"bash": "command", "exec_command": "cmd", "shell_command": "command", "shell": "command"}


class Telegram(BaseHTTPRequestHandler):
    """What the app was asked to show, as it stands there: sent, changed, taken away."""
    shown, sent, updates, silent, said = {}, [], [], False, 0
    mute, no_files = False, False  # It takes a message and never answers; it refuses files.
    new = threading.Condition()

    def log_message(self, *args):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        method = self.path.rsplit("/", 1)[1]
        body = json.loads(raw) if raw[:1] == b"{" else {}
        result = True
        if method == "getMe":
            result = {"id": 1, "is_bot": True, "first_name": "Avibe", "username": "avibe_bot"}
        elif method == "getChat":
            result = {"id": GROUP, "type": "supergroup", "title": "Tea room"}
        elif method == "getUpdates":
            with self.new:
                # What a caller has gone past is confirmed, and never comes again.
                Telegram.updates[:] = [each for each in self.updates if each["update_id"] >= (body.get("offset") or 0)]
                self.new.wait_for(lambda: any(each["update_id"] >= (body.get("offset") or 0) for each in self.updates), 3)
                result = [each for each in self.updates if each["update_id"] >= (body.get("offset") or 0)]
        elif method in ("sendMessage", "sendRichMessage", "sendDocument", "sendPhoto"):
            if Telegram.silent:
                return self.answer(400, {"ok": False, "error_code": 400, "description": "Bad Request: chat is closed"})
            if Telegram.no_files and method in ("sendDocument", "sendPhoto"):
                return self.answer(400, {"ok": False, "error_code": 400, "description": "Bad Request: no files here"})
            number = 1000 + len(self.sent)
            text = json.dumps(body, ensure_ascii=False) if body else f"<{method}> {raw[:4000].decode(errors='replace')}"
            self.sent.append((method, text))
            self.shown[number] = text
            if Telegram.mute:
                time.sleep(75)
                return None
            result = {"message_id": number, "date": int(time.time()), "chat": {"id": GROUP, "type": "supergroup"}}
        elif method == "deleteMessage":
            self.shown.pop(int(body.get("message_id") or 0), None)
        elif method == "editMessageText":
            self.shown[int(body["message_id"])] = json.dumps(body, ensure_ascii=False)
            result = {"message_id": body["message_id"], "date": int(time.time()), "chat": {"id": GROUP, "type": "supergroup"}}
        return self.answer(200, {"ok": True, "result": result})

    def answer(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def says(words, chat=None, thread=None):
    with Telegram.new:
        Telegram.said += 1
        n = Telegram.said
        Telegram.updates.append({"update_id": n, "message": {
            "message_id": n, "date": int(time.time()), "chat": chat or {"id": GROUP, "type": "supergroup", "title": "Tea room"}, **(thread or {}),
            "from": {"id": 7, "is_bot": False, "first_name": "Alex"}, "text": words}})
        Telegram.new.notify_all()


def there(words):
    return [text for text in Telegram.shown.values() if words in text]


asked, results, nets = [], [], []


def answer(messages):
    # Everything that has come in since it last said something: two inputs can come into one request.
    last, said = messages[-1], ""
    for message in reversed(messages):
        if message["role"] != "user":
            break
        said = "\n".join([*talk.texts(message), said])
    # Claude Code gives what joins its Turn inside the result of its command.
    for block in last["content"] if isinstance(last["content"], list) else []:
        given = block.get("content") if isinstance(block, dict) and block.get("type") == "tool_result" else None
        given = given if isinstance(given, str) else "\n".join(each.get("text", "") for each in given or [] if isinstance(each, dict))
        if "[Topic ses" in given and "mid-turn" in given:
            said += "\n" + given.partition("<system-reminder>")[2] if "[Topic ses" in given.partition("<system-reminder>")[2] else "\n" + given
    results.extend(str(block.get("content")) for block in last["content"] if isinstance(block, dict) and block.get("type") == "tool_result") if isinstance(last["content"], list) else None
    asked.append([text for message in messages if message["role"] == "user" for text in talk.texts(message)])
    topic, letter = re.findall(r"\[Topic (ses\w+)", said), re.findall(r"\[Harness: message from (ses\w+/\d+)", said)
    words = next((line for line in reversed(said.strip().splitlines()) if "PLEASE" in line), "")[:60]
    if net := re.findall(r"Nobody reads the final message\. To say this to the user: vibe send ([^\]]+)\]", said):
        nets.append(net[-1])
        wrote = re.findall(r"Written (\w+)\.", next((text for text in reversed(asked[-1]) if "[Topic ses" in text), ""))
        return f"vibe send {net[-1]} <<'M'\nWhat I wrote about {wrote[-1]}.\nM" if wrote else None
    if topic and "PLEASE WAIT" in said:
        return "sleep 20"
    if topic and "PLEASE BUTTONS" in said:
        return f"vibe send {topic[-1]} <<'M'\nHeard: {words}\n\n---\n[Go on] | [Stop here]\nM"
    if topic and "PLEASE FILE" in said:
        return f"echo hello > {WORK}/note.txt; vibe send {topic[-1]} <<'M'\nHeard: {words} [note.txt](file://{WORK}/note.txt)\nM"
    if topic and "PLEASE LOST" in said:
        return f"vibe send {topic[-1]} <<'M'\nHeard: {words} [gone.txt](file://{WORK}/gone.txt)\nM"
    if topic and "PLEASE" in said:
        return f"vibe send {topic[-1]} <<'M'\nHeard: {words}\nM"
    if letter and "PLEASE TELL THE ROOM" in said:
        home = next(found[-1] for text in asked[-1] if (found := re.findall(r"\[Topic (ses\w+)", text)))
        return f"vibe send {home} <<'M'\nTo the room: the letter is here.\nM"
    if letter and "PLEASE" in said.partition("\n")[2]:  # Its line quotes the words it answers.
        return f"vibe send {letter[-1]} <<'M'\nIt is done.\nM"
    return {"final": FINAL}


talk.answer = answer


BESIDE = 'First I look around.'


class Other(talk.Handler):
    """The same stand-in, for a program with a shell of its own name."""

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.rfile = __import__("io").BytesIO(raw)
        body = json.loads(raw)
        if not self.path.split("?")[0].endswith("/messages") or not body.get("messages"):
            self.path = self.path.split("?")[0]
            return super().do_POST()
        if not self.allowed():
            return None
        shell = next((tool for tool in body.get("tools") or () if tool.get("name", "").lower() in SHELLS), None)
        if body.get("tools") and not shell:
            print("    no shell among:", [tool.get("name") for tool in body["tools"]], flush=True)
        command = answer(body["messages"]) if shell else None
        final = FINAL if shell else "A title"
        # Codex' shell gives a long command back after a while, and the model asks for the rest of it.
        rest = re.findall(r"Process running with session ID (\d+)", json.dumps(body["messages"][-1].get("content")))
        asks_again = next((tool for tool in body.get("tools") or () if tool.get("name") == "write_stdin"), None) if rest else None
        if isinstance(command, dict) and command.get("final"):
            final, command = command["final"], None
        if command:
            has = (shell.get("input_schema") or {}).get("properties") or {}
            key = SHELLS[shell["name"].lower()]
            given = command if isinstance(command, dict) else {key: ["bash", "-lc", command] if (has.get(key) or {}).get("type") == "array" else command, **({"description": "speak"} if "description" in has else {}),
                     **({"yield_time_ms": 30000} if "yield_time_ms" in has else {})}
        if asks_again:
            command, shell, given = "the rest", asks_again, {"session_id": int(rest[-1]), "chars": "", "yield_time_ms": 30000}
        parts = [{"type": "text", "text": BESIDE}, {"type": "tool_use", "id": "toolu_" + secrets.token_hex(8), "name": shell["name"], "input": given}] if command else [
            {"type": "text", "text": final}]
        stop = "tool_use" if command else "end_turn"
        head = {"id": "msg_" + secrets.token_hex(8), "type": "message", "role": "assistant", "model": body["model"], "content": [],
                "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 9, "output_tokens": 1}}
        if not body.get("stream"):
            return self.send(200, json.dumps({**head, "content": parts, "stop_reason": stop}).encode(), "application/json")
        events = [{"type": "message_start", "message": head}]
        for at, part in enumerate(parts):
            empty = {**part, "input": {}} if part["type"] == "tool_use" else {**part, "text": ""}
            delta = ({"type": "input_json_delta", "partial_json": json.dumps(part["input"])} if part["type"] == "tool_use"
                     else {"type": "text_delta", "text": part["text"]})
            events += [{"type": "content_block_start", "index": at, "content_block": empty}, {"type": "content_block_delta", "index": at, "delta": delta},
                       {"type": "content_block_stop", "index": at}]
        events += [{"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 8}}, {"type": "message_stop"}]
        if not command and any("PLEASE SLOW" in text for text in (asked[-1] if asked else [])[-2:]):
            # It writes its last answer slowly, so that his next words come while it writes.
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            words = parts[0]["text"].split(" ")
            slow = [*events[:2], *({"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": word + " "}} for word in words), *events[-3:]]
            for each in slow:
                self.wfile.write(f"event: {each['type']}\ndata: {json.dumps(each)}\n\n".encode())
                self.wfile.flush()
                time.sleep(8 / len(slow))
            return None
        try:
            self.send(200, "".join(f"event: {each['type']}\ndata: {json.dumps(each)}\n\n" for each in events).encode(), "text/event-stream")
        except OSError:
            pass


def lines(words):
    for texts in reversed(asked):
        for text in reversed(texts):
            if words in text:
                return text.split(words)[0].strip().splitlines()
    return []


def letters(when):
    for row in rows("SELECT id, session_id, source_kind, source_actor, legacy_session_key, post_to, deliver_key, substr(prompt,1,40), substr(metadata_json,1,700) FROM agent_runs WHERE prompt LIKE '%It is done.%' OR prompt LIKE '%do this.%' ORDER BY created_at DESC LIMIT 4"):
        print(f"    {when}, a letter:", tuple(row), flush=True)


def quiet(sid):
    def at_rest():
        state = api(f"sessions/{sid}/turn-state")
        return state["foreground"] == "idle" and not state["in_flight"] and not state["pending_input_count"]
    until(at_rest, 120, "the Turn has ended")
    time.sleep(2)
    until(at_rest, 120, "the Turn has ended")


SEED = """
from config import paths; from core.services import settings; from config.v2_config import TelegramConfig
paths.ensure_data_dirs(); c = settings.default_config()
c.ui.setup_host = '127.0.0.1'; c.ui.setup_port = 5123; c.ui.open_browser = False; c.setup_completed = True; c.language = 'en'
c.update.check_interval_minutes = 0; c.update.auto_update = False; c.platforms.enabled = ['telegram']; c.platforms.primary = 'telegram'
c.telegram = TelegramConfig(bot_token='1:made-up', require_mention=False); BACKEND_LINE
c.save(paths.get_config_path())
"""
ROOM = """
from config.v2_settings import ChannelSettings, RoutingSettings, SettingsStore
from config.v2_settings import UserSettings
s = SettingsStore()
for room in ('GROUP', '-100777'):
    s.update_channel(room, ChannelSettings(enabled=True, TYPES routing=RoutingSettings(agent_name='other')), platform='telegram')
if not s.is_bound_user('7', platform='telegram'):
    s.bind_user_with_code('7', 'Alex', s.create_bind_code().code, platform='telegram')
from vibe.authorization import instance_owner_context
def direct(state):
    user = state.users[s._user_key('7', 'telegram')]
    user.routing, user.dm_chat_id = RoutingSettings(agent_name='other'), '7'
s.apply(direct, user_context=instance_owner_context())
"""


def seed(code):
    done = subprocess.run([f"{NEW}/bin/python", "-c", code], env=env(NEW), cwd=WORK, timeout=120, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"seed: {done.stderr[-2500:]}")



import sqlite3  # noqa: E402,F401

env = talk.env = _plain  # As it is installed: the engine comes by itself.
FILES = WORK / "made"
LONG = "\n\n".join(f"Paragraph {n}. " + "It goes on and on. " * 22 for n in range(1, 25))
SAYS = {
    "plain": "A short answer.",
    "long": LONG,
    "shapes": "**Bold**, `code` and a [link](https://example.com/a_b).\n\n```python\nprint('x_y')\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |",
    "buttons": "Which one?\n\n---\n[Go on] | [Stop here]",
    "file": f"Here it is: [note.txt](file://{FILES}/note.txt)",
    "lost": f"Here it is: [gone.txt](file://{FILES}/gone.txt)",
    "picture": f"![the hall](file://{FILES}/hall.png)",
    "silent": "<silent>nothing to say</silent>",
    "work": "I have looked: all is well.",
}
calls, done, requests = [], set(), {}


def answer(messages):  # noqa: F811
    said = "\n".join(text for message in messages if message["role"] == "user" for text in talk.texts(message))
    names = [name for name in re.findall(r"ACT-(\w+)", said) if name not in done]
    if not names:
        return {"final": "Done."}
    name = names[-1]
    done.add(name)
    if name in ("work", "stopped"):
        done.discard("work") if name == "work" and "looked" not in done else None
        if name == "work" and "looked" in done:
            return {"final": SAYS["work"]}
        done.add("looked") if name == "work" else None
        return "sleep 4" if name == "work" else "sleep 40"
    if name == "letter":
        return f"vibe send {other['id']} <<'M'\nPlease look. ACT-asked\nM"
    if name == "asked":
        letter = re.findall(r"message from (ses\w+/\d+)", said)[-1]
        return f"vibe send {letter} <<'M'\nI have looked.\nM"
    return {"final": SAYS.get(re.sub(r"\d+$", "", name), "A short answer.")}


other = {}


class Records(Telegram):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.rfile = __import__("io").BytesIO(raw)
        method = self.path.rsplit("/", 1)[1]
        if method not in ("getUpdates", "getMe", "getChat", "sendChatAction"):
            text = raw.decode(errors="replace")
            if raw[:1] == b"{":
                text = json.dumps(json.loads(raw), sort_keys=True, ensure_ascii=False)
            else:  # A form with a file: without its boundary.
                text = re.sub(r"-{2,}[\w'()+,./:=?-]+", "--", re.sub(r"boundary=\S+", "", text))
            calls.append(f"{method} {text}")
        super().do_POST()


class Listens(Other):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.rfile = __import__("io").BytesIO(raw)
        if self.path.split("?")[0].endswith("/messages") and b'"bash"' in raw:
            requests.setdefault(re.findall(r"session: (ses\w+)", raw.decode())[-1], []).append(raw.decode())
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
    text = re.sub(r"\bses_main\b", "<the partner>", text.replace(str(WORK), "WORK").replace(str(NEW), "VENV"))
    text = re.sub(r"\b(?:ses|trn_|msg_|toolu_|proj_|agt_|dlv_|med_|top)[a-z0-9_-]{10,}\b|\b[a-z]{2,8}_[0-9a-f]{10,40}\b|\bsha256:[0-9a-f]{64}\b|\b[0-9a-f]{12}\b|\b[0-9a-f]{32}\b|\b[0-9a-f]{8}-[0-9a-f-]{27}\b", named, text)
    text = re.sub(r"\brmsg_\d{16,}_(\d+)_[0-9a-f]{32}\b", r"rmsg_\1", text)
    text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z| ?UTC[+-]\d\d:\d\d|[+-]\d\d:\d\d)?", "TIME", text)
    return re.sub(r"\b\d\d:\d\d(?::\d\d)?\b", "TIME", re.sub(r"(/api/media/)[\w-]+", r"\1M", text))



def main():
    for folder in (WORK / "home", HOME, WORK / "project", FILES):
        folder.mkdir(parents=True)
    (FILES / "note.txt").write_text("the note")
    (FILES / "hall.png").write_bytes(__import__("base64").b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="))
    for port, handler in ((PORT, Listens), (PORT + 1, Records)):
        threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever, daemon=True).start()
    seed(SEED.replace("BACKEND_LINE", ""))
    up(NEW, "the service")
    until(lambda: talk.model_source() or True, 240, "the stand-in is a source")
    api("settings/experimental/topic-list", {"enabled": True}, "PUT")
    api("agents", {"name": "other", "backend": "vibey", "model": MODEL, "system_prompt": "Short."})
    project = api("projects", {"folder_path": str(WORK / "project")})
    project = project.get("project", project)["id"]
    vibe(NEW, "stop")
    seed(ROOM.replace("GROUP", str(GROUP)).replace("TYPES", ""))
    up(NEW, "the service, with a room in the chat app")
    other["id"] = api("sessions", {"project_id": project, "agent_name": "other", "model": MODEL})["id"]
    forum = dict(chat={"id": -100777, "type": "supergroup", "title": "Forum", "is_forum": True}, thread={"message_thread_id": 55, "is_topic_message": True})
    direct_ = dict(chat={"id": 7, "type": "private", "first_name": "Alex"})
    acts, known_rooms = {}, {}

    def last_turn():
        return rows("SELECT count(*) FROM session_turns WHERE state='terminal'")[0][0]

    def act(name, words=None, place=None, how=None, turns=1):
        calls.clear()
        before = last_turn()
        how() if how else says(words or f"Please. ACT-{name}", **(place or {}))
        until(lambda: last_turn() >= before + turns, 150, f"{name}: the Turn has ended")
        for each in {row[0] for row in rows("SELECT id FROM agent_sessions WHERE scope_id LIKE 'telegram::%'")}:
            quiet(each)
        time.sleep(4)
        acts[name] = list(calls)
        print(f"    {name}: {len(calls)} calls: {[each[:90] for each in calls][:6]}", flush=True)

    for name in ("plain", "long", "shapes", "buttons", "file", "lost", "picture", "silent", "work"):
        act(name)
    room = rows("SELECT id FROM agent_sessions WHERE scope_id LIKE 'telegram::%'")[0][0]
    known_rooms["the room"] = room
    act("plain2", place=forum)
    act("long2", place=forum)
    act("plain3", place=direct_)
    act("file3", place=direct_)
    Telegram.silent = True
    act("plain4")
    act("long4")
    Telegram.silent = False
    Telegram.no_files = True
    act("file5")
    act("picture5")
    Telegram.no_files = False
    act("page", how=lambda: api(f"sessions/{room}/messages", {"text": "From the page. ACT-plain6", "metadata": {"client_message_id": "page"}}))
    act("letter", turns=3)

    def stopped():
        says("Take long. ACT-stopped")
        until(lambda: "stopped" in done, 60, "it is at work")
        time.sleep(3)
        says("/stop")
    act("stopped", how=stopped)
    act("plain7", "After the stop. ACT-plain7")
    act("script", how=lambda: subprocess.run([f"{NEW}/bin/vibe", "send", room, "--when", "next"], input="From a script. ACT-plain8", env=env(NEW), cwd=WORK, check=True, capture_output=True, text=True, timeout=60))
    for n, (one, scope) in enumerate(rows("SELECT id, scope_id FROM agent_sessions WHERE scope_id LIKE 'telegram::%' AND id<>? ORDER BY created_at", room)):
        known_rooms[f"room {n + 2}"] = one
    known_rooms["the other one"] = other["id"]
    known.update({one: f"<{name}>" for name, one in known_rooms.items()})
    flat = lambda text: re.sub(r'filename="tmp[a-z0-9_]{8}', 'filename="TMP', re.sub(r'"(update_id|date|message_id|reply_to_message_id)": \d+', r'"\1": N', plain(text)))  # noqa: E731
    out = {
        "what the app got": {name: [flat(each) for each in made] for name, made in acts.items()},
        "what the model got last": {name: [flat(json.dumps(each, sort_keys=True, ensure_ascii=False)) for body in [json.loads(requests[one][-1])] for each in [*([body["system"]] if isinstance(body["system"], str) else body["system"]), *body["messages"]]]
                                    for name, one in known_rooms.items() if one in requests},
        "the messages": {name: [flat(json.dumps(row, ensure_ascii=False)) for row in rows(
            "SELECT author, type, source, content_text, content_json, metadata_json, native_message_id IS NOT NULL FROM messages WHERE session_id=? ORDER BY context_seq IS NULL, context_seq, created_at, rowid", one)] for name, one in known_rooms.items()},
        "the turns and runs": {name: [flat(json.dumps(row)) for row in [*rows("SELECT state, terminal_outcome, settled_by FROM session_turns WHERE session_id=? ORDER BY created_at", one),
                                                                          *rows("SELECT run_type, status, source_kind, result_text FROM agent_runs WHERE session_id=? ORDER BY created_at", one)]] for name, one in known_rooms.items()},
    }
    Path(os.environ["OUT"]).write_text(json.dumps(out, ensure_ascii=False))
    print("    written:", {part: sum(map(len, each.values())) for part, each in out.items()}, flush=True)
    vibe(NEW, "stop")


talk.answer = answer
try:
    main()
finally:
    subprocess.run([f"{NEW}/bin/vibe", "stop"], env=env(NEW), capture_output=True, timeout=120)
