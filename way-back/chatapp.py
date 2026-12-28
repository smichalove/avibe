"""An ordinary Session in a chat app speaks by `vibe send`: a real service, a stand-in model and a stand-in Telegram.

    python chatapp.py WORKDIR vibey|codex        (run by the interpreter Avibe is installed for)
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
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
        if command and command.get("final") if isinstance(command, dict) else False:
            command = None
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


def main():
    for folder in (WORK / "home", HOME, WORK / "project"):
        folder.mkdir(parents=True)
    for port, handler in ((PORT, Other), (PORT + 1, Telegram)):
        threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever, daemon=True).start()
    line = "" if BACKEND == "vibey" else f"c.agents.{BACKEND}.enabled = True; c.agents.{BACKEND}.cli_path = {shutil.which(BACKEND)!r}"
    seed(SEED.replace("BACKEND_LINE", line))
    up(NEW, "the service")
    api("models/runtime/install", {})
    until(lambda: api("models/runtime/status")["runtime"]["status"].get("health") == "ok", 90, "the engine is there")
    until(lambda: talk.model_source() or True, 240, "the stand-in is a source")
    if BACKEND != "vibey":
        source = api("models/sources")["sources"][0]
        api(f"models/agents/{BACKEND}/mode", {"mode": "hub"}, "PATCH")
        row = {"id": MODEL, "origin": "manual"}
        if BACKEND == "opencode":
            api("models/agents/opencode/sources", {"order": [source["id"]]}, "PUT")
            row.update(supports_reasoning=True, reasoning_efforts=["high"], native_protocol="anthropic")
        old = api(f"models/agents/{BACKEND}/models")["agent"].get("catalog_models") or []
        if MODEL not in {each.get("id") for each in old}:
            api(f"models/agents/{BACKEND}/models", {"baseline": old, "models": [*old, row]}, "PUT")
        api(f"models/agents/{BACKEND}/chain?model={MODEL}", {"hops": [{"source_id": source["id"], "model_id": MODEL}]}, "PUT")
    api("settings/experimental/topic-list", {"enabled": True}, "PUT")
    api("agents", {"name": "other", "backend": BACKEND, "model": MODEL, "system_prompt": "Short."})
    project = api("projects", {"folder_path": str(WORK / "project")})
    project = project.get("project", project)["id"]
    vibe(NEW, "stop")
    seed(ROOM.replace("GROUP", str(GROUP)).replace("TYPES", ""))
    up(NEW, "the service, with a room in the chat app")

    says("Before the key.")
    until(lambda: there("The final message."), 150, "answered the old way")
    sid = until(lambda: rows("SELECT id FROM agent_sessions WHERE scope_id LIKE 'telegram::%'"), 30, "its Session")[0][0]
    quiet(sid)
    must(len(there("The final message.")) == 1, f"key off: its final message is the answer ({sid})")
    # K2, before the switch: where the final message of a forum topic and of a direct chat stands.
    forum = dict(chat={"id": -100777, "type": "supergroup", "title": "Forum", "is_forum": True}, thread={"message_thread_id": 55, "is_topic_message": True})
    direct = dict(chat={"id": 7, "type": "private", "first_name": "Alex"})

    def where(words):
        return [tuple(json.loads(text).get(key) for key in ("chat_id", "message_thread_id")) for text in there(words) if text.startswith("{")]

    olds = {}
    for name, place in (("forum", forum), ("direct", direct)):
        known = set(Telegram.shown)
        says(f"Old {name}.", **place)
        until(lambda: [text for number, text in Telegram.shown.items() if number not in known and "The final message." in text], 150, f"answered in the {name}")
        olds[name], = {tuple(json.loads(text).get(key) for key in ("chat_id", "message_thread_id")) for number, text in Telegram.shown.items() if number not in known and "The final message." in text}
        time.sleep(4)
    # What the room sees of letters today.
    first = api("sessions", {"project_id": project, "agent_name": "other", "model": MODEL})["id"]
    shown = len(Telegram.shown)
    subprocess.run([f"{NEW}/bin/vibe", "send", sid], input="Before the key, do this. PLEASE", env={**env(NEW), "AVIBE_SESSION_ID": first}, cwd=WORK, capture_output=True, text=True, timeout=60)
    until(lambda: rows("SELECT 1 FROM messages WHERE session_id=? AND content_text LIKE '%It is done.%'", first), 120, "its letter back, the old way")
    quiet(sid)
    time.sleep(5)
    print("    key off, there after a letter:", [text[:200] for text in list(Telegram.shown.values())[shown:]], flush=True)
    letters("key off")
    finals = len(there("The final message."))
    vibe(NEW, "bot", "speaking", "+every", "on")
    vibe(NEW, "bot", "speaking", "+chatapps", "on")
    if BACKEND != "vibey":
        vibe(NEW, "bot", "speaking", f"+{BACKEND}", "on")
    before = set(Telegram.shown)

    says("First tea. PLEASE ANSWER")
    until(lambda: there("Heard: First tea."), 120, "it speaks")
    quiet(sid)
    new = [text for number, text in Telegram.shown.items() if number not in before]
    must(len(new) == 1 and "Heard: First tea. PLEASE ANSWER" in new[0], f"one word there, and no final message: {new}")
    above = lines("First tea.")
    must(above[:1] == ["From now on you speak with `vibe send`. Your earlier final messages were shown."] and above[-1].startswith(f"[Topic {sid}, ") and "IM telegram room=telegram::channel::-100123 channel=\"Tea room\"" in above[-1],
         f"above his words the news, and where to answer: {above}")
    says("Second tea. PLEASE BUTTONS")
    until(lambda: there("Heard: Second tea."), 120, "it speaks with buttons")
    quiet(sid)
    text, = there("Heard: Second tea.")
    must("inline_keyboard" in text and "Go on" in text and "] | [" not in text, f"with buttons: {text[:400]}")
    says("Third tea. PLEASE FILE")
    until(lambda: there("Heard: Third tea.") and there("note.txt\""), 120, "it sends a file")
    quiet(sid)
    must(len(there("Heard: Third tea.")) == 1 and any(method == "sendDocument" for method, _ in Telegram.sent), "a file goes there with its word")
    says("Joining tea. PLEASE WAIT")
    until(lambda: any("Joining tea." in text for text in asked[-1]), 60, "it is at work")
    says("And beside it? PLEASE ANSWER")
    until(lambda: there("Heard: And beside it?"), 120, "it answers what joined its work")
    quiet(sid)

    Telegram.silent = True
    count, seen = len(Telegram.sent), len(results)
    says("Lost tea. PLEASE ANSWER")
    until(lambda: any("Not sent" in each for each in results[seen:]), 120, "it hears that the app refused")
    quiet(sid)
    Telegram.silent = False
    told = next(each for each in results[seen:] if "Not sent" in each)
    must("Not sent: Telegram refused this message (" in told, f"what it hears: {told[-200:]}")
    must(len(Telegram.sent) == count and not there("Lost tea"), "and nothing was sent a second time")

    for name, place in (("forum", forum), ("direct", direct)):
        says(f"New {name}. PLEASE ANSWER", **place)
        until(lambda: there(f"Heard: New {name}."), 120, f"it speaks in the {name}")
        must(where(f"Heard: New {name}.") == [olds[name]], f"K2: in the {name} the word stands where the final message stood: {olds[name]}")
        time.sleep(4)

    if SCENE == "net":
        for name, place, home in (("room", {}, (str(GROUP), None)), ("forum", forum, olds["forum"]), ("direct", direct, olds["direct"])):
            says(f"Written {name}.", **place)
            until(lambda: there(f"What I wrote about {name}."), 120, f"what it only wrote comes back, and stands in the {name}")
            time.sleep(8)
            must(where(f"What I wrote about {name}.") == [home], f"N: in the {name}, once: {where(f'What I wrote about {name}.')} by {nets[-1]}")
        must(not there("Nobody reads"), "N: the line itself stands nowhere")
        api(f"sessions/{sid}/messages", {"text": "Written page.", "metadata": {"client_message_id": "page0"}})
        count = len(Telegram.sent)
        until(lambda: any("What I wrote about page." in (row["text"] or "") for row in talk.page(sid)), 120, "and on the page, where he asked there")
        quiet(sid)
        must(len(Telegram.sent) == count, "N: nothing of that goes to the room")

    count = len(Telegram.sent)
    api(f"sessions/{sid}/messages", {"text": "On the page. PLEASE ANSWER", "metadata": {"client_message_id": "page1"}})
    until(lambda: any("Heard: On the page." in (row["text"] or "") for row in talk.page(sid)), 120, "the answer stands on the page")
    quiet(sid)
    must(len(Telegram.sent) == count, f"K1: he writes on the page and is answered there, and nothing goes to the room: {Telegram.sent[count:]}")

    says("Fourth tea. PLEASE LOST")
    until(lambda: any("gone.txt was not found" in each for each in results), 120, "a file that is not there")
    quiet(sid)
    must(not there("Heard: Fourth tea."), "K4: a file that is not there: the word is refused, and nothing is sent")
    Telegram.no_files = True
    says("Refused file. PLEASE FILE")
    until(lambda: any("did not take note.txt" in each for each in results), 120, "it hears that the file did not get there")
    quiet(sid)
    Telegram.no_files = False
    must(len(there("Heard: Refused file.")) == 1, "K4: a file the app refuses: the word is there once, and the file is named")

    Telegram.mute = True
    seen = len(results)
    says("Mute tea. PLEASE ANSWER")
    until(lambda: any("Not certain" in each for each in results[seen:]), 240, "it hears that the app was silent")
    time.sleep(90)
    must(len(there("Mute tea.")) == 1, f"K3: the app takes it and never answers: one copy in the room, not {len(there('Mute tea.'))}")
    Telegram.mute = False
    quiet(sid)

    giver = api("sessions", {"project_id": project, "agent_name": "other", "model": MODEL})["id"]
    shown = len(Telegram.shown)
    done = subprocess.run([f"{NEW}/bin/vibe", "send", sid], input="Do this. PLEASE", env={**env(NEW), "AVIBE_SESSION_ID": giver}, cwd=WORK, capture_output=True, text=True, timeout=60)
    must(done.returncode == 0, f"a letter to it: {done.stdout.strip()}{done.stderr}")
    until(lambda: rows("SELECT 1 FROM messages WHERE session_id=? AND content_text LIKE '%It is done.%'", giver), 120, "its letter back")
    quiet(sid)
    letters("key on")
    print("    there after a letter:", [text[:200] for text in list(Telegram.shown.values())[shown:]], flush=True)
    # A letter that comes in is shown there as today, with its sign; an answer it writes to a Session is no word to the room.
    must(all("Agent run" in text for text in list(Telegram.shown.values())[shown:]), "its answer to a letter is no word to the room")
    done = subprocess.run([f"{NEW}/bin/vibe", "send", sid], input="Hello. PLEASE TELL THE ROOM", env={**env(NEW), "AVIBE_SESSION_ID": giver}, cwd=WORK, capture_output=True, text=True, timeout=60)
    until(lambda: there("To the room: the letter is here."), 120, "a letter makes it say something to the room")
    must(where("To the room: the letter is here.") == [(str(GROUP), None)], f"K7: a letter wakes it, and what it says stands in its room: {where('To the room: the letter is here.')}")
    quiet(sid)
    Telegram.mute = True
    says("Killed tea. PLEASE ANSWER")
    until(lambda: there("Heard: Killed tea."), 120, "the app holds the request")
    subprocess.run(["pkill", "-KILL", "-f", "/main.py"])
    Telegram.mute = False
    up(NEW, "the service, started again after it died while the app held a word")
    time.sleep(60)
    quiet(sid)
    must(len(there("Heard: Killed tea.")) == 1, f"K5: nothing is sent a second time: {len(there('Heard: Killed tea.'))}")
    vibe(NEW, "stop")
    seed(ROOM.replace("GROUP", str(GROUP)).replace("TYPES", "show_message_types=['system', 'assistant', 'toolcall'],"))
    up(NEW, "the service, started again, and the room shows tool calls")
    says("Fifth tea. PLEASE ANSWER")
    until(lambda: there("Heard: Fifth tea."), 150, "it speaks after a restart")
    quiet(sid)
    lines_ = [text for _, text in Telegram.sent if "Fifth tea." in text]
    must(len(lines_) == 1, f"K6: where tool calls are shown, the line of the command does not say it twice: {[text[:200] for text in lines_]}")
    must(len(there("The final message.")) == finals, "no final message was shown again")
    must(all(len(there(f"Heard: {word}")) == 1 for word in ("First", "Second", "Third", "And beside", "Fifth")), "each word stands there once")
    vibe(NEW, "bot", "speaking", "+chatapps", "off")
    says("Sixth tea. PLEASE ANSWER")
    until(lambda: len(there("The final message.")) == finals + 1, 120, "the old way again")
    quiet(sid)
    for words in ("First tea.", "Joining tea.", "And beside it?", "Do this.", "Sixth tea."):
        print(f"    above {words}", lines(words), flush=True)
    vibe(NEW, "stop")
    print("ALL OK" if not talk.bad else f"FAILED: {len(talk.bad)}", flush=True)
    return 1 if talk.bad else 0


try:
    code = main()
except SystemExit as stop:
    print(f"BAD {stop}", flush=True)
    print("    there:", json.dumps(list(Telegram.shown.values())[-6:], ensure_ascii=False)[:3000], flush=True)
    print("    asked:", json.dumps([each[-1][:300] for each in asked[-4:]], ensure_ascii=False), flush=True)
    print("    results:", [each[-300:] for each in results[-4:]], flush=True)
    for what, sql in {
        "turns": "SELECT id, state, terminal_outcome, settled_by, start_receipt_outcome, substr(terminal_evidence_json,1,200), created_at, started_at, terminal_at FROM session_turns ORDER BY created_at DESC LIMIT 5",
        "deliveries": "SELECT id, session_id, state, priority, turn_id, current_target_turn_id, substr(dispatch_text,1,60), substr(delivery_history_json,1,900), submitted_at FROM message_deliveries ORDER BY submitted_at DESC LIMIT 4",
        "messages": "SELECT id, session_id, type, author, substr(content_text,1,60), created_at FROM messages ORDER BY created_at DESC LIMIT 8",
    }.items():
        for row in rows(sql):
            print(f"    {what}:", row, flush=True)
    code = 1
finally:
    subprocess.run([f"{NEW}/bin/vibe", "stop"], env=env(NEW), capture_output=True, timeout=120)
raise SystemExit(code)
