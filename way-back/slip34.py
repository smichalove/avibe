"""The plans of a partner and the net under its words, over an update, the way back and up again (row 7 of #6595).

    python slip34.py OLD_VENV NEW_VENV WORKDIR COMMIT

The real service, engine, Turn, Tasks and command line, with the key of the closing slip on; only the model is a stand-in.
"""
import json
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone

import talk
from talk import HOME, MODEL, NEW, OLD, WORK, api, env, must, rows, until, up, vibe

chats, seen, lock = {}, [], threading.Lock()  # seen: every request: who, what its last input says, what it did


def slip(**facts):
    return {"final": json.dumps(facts)}


def answer(who, messages):
    """One step of the model. Words of the partner go to its user by ``vibe send``, and its final message is its slip."""
    last = next(i for i in range(len(messages) - 1, -1, -1) if messages[i]["role"] == "user" and talk.texts(messages[i]))
    said = "\n".join(talk.texts(messages[last]))
    ran = json.dumps(messages[last + 1:])  # What its commands of this input have printed.
    seen.append((who, said, ran))
    if who != "ses_main":
        letter = re.search(r"message from (main/\d+)", said)
        name = re.search(r"JOB-(\w+)", said)
        if letter and name and "Sent as" not in ran:
            return f"until [ -e {WORK}/go-{name[1]} ]; do sleep 1; done; vibe send {letter[1]} <<'M'\nThe answer to {name[1]}.\nM"
        return {"final": "Done."}
    where = re.search(r"\[Topic (main/\d+)", said)
    if found := re.search(r"To say this to the user: vibe send (\S+)\]", said):
        return slip(did="said it") if "Sent as" in ran else f"vibe send {found[1]} <<'M'\nIt is 42 after all.\nM"
    if found := re.search(r"PLANNED-(\w+)", said):
        return slip(did=f"looked at {found[1]}") if "Sent as" in ran else f"vibe send main <<'M'\nCame back: {found[1]}.\nM"
    if not where:
        return slip()
    if "LOSE" in said:
        return {"final": "It is 42, and I tell it to nobody."}
    if found := re.search(r"PLAN-(\w+) AT (\S+)", said):
        if "Sent as" not in ran:
            return f"vibe send {where[1]} <<'M'\nI will look at {found[1]}.\nM"
        return slip(doing=f"waiting for {found[1]}", next={found[1]: {"at": found[2], "message": f"PLANNED-{found[1]}"}})
    if found := re.search(r"PLAN-(\w+) AFTER (\S+)", said):
        if not (sent := re.search(rf"Sent as ({found[2]}/\d+)", ran)):
            return f"vibe send {found[2]} <<'M'\nJOB-{found[1]}\nM\nvibe send {where[1]} <<'M'\nI have asked for {found[1]}.\nM"
        return slip(next={found[1]: {"after": sent[1], "message": f"PLANNED-{found[1]}"}})
    return slip() if "Sent as" in ran else f"vibe send {where[1]} <<'M'\nYes.\nM"


class Listens(talk.Handler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.rfile = __import__("io").BytesIO(raw)
        body, plan = json.loads(raw), None
        if self.path.startswith("/v1/messages") and "count_tokens" not in self.path and body.get("messages") and b'"bash"' in raw:
            who = re.search(r"[Ss]ession(?: id)?: `?(ses_?\w+)", raw.decode())[1]
            try:
                plan = answer(who, body["messages"])
            except Exception as error:
                print(f"BAD the stand-in itself: {error!r}", flush=True)
                talk.bad.append("the stand-in")
                plan = {"final": "{}"}
            print(f"      {time.strftime('%H:%M:%S')} {who[:12]}: {str(plan)[:110]!r}", flush=True)
        with lock:
            talk.answer = lambda messages: plan
            super().do_POST()


def quiet(who="ses_main"):
    state = api(f"sessions/{who}/turn-state")
    return state["foreground"] == "idle" and not state["in_flight"] and not state["pending_input_count"]


def tell(words):
    """Write to the partner, and wait until it is done with it."""
    before = len(seen)
    api("sessions/ses_main/messages", {"text": words, "metadata": {"client_message_id": words[:40] + str(time.time())}})
    until(lambda: any(who == "ses_main" and words in said for who, said, _ in seen[before:]) and quiet(), 90, f"{words!r} is done")


def shown():
    return [row["text"] for row in api("sessions/ses_main/messages?limit=200")["messages"] if row["author"] == "agent" and row["type"] == "result"]


def standing():
    return {json.loads(meta)["plan"]["name"]: (at, enabled) for at, enabled, meta in rows(
        "SELECT run_at, enabled, metadata_json FROM run_definitions WHERE session_id='ses_main' AND deleted_at IS NULL AND retired_at IS NULL AND json_type(metadata_json,'$.plan')='object'")}


def comes(name, when, seconds=120):
    try:
        until(lambda: f"Came back: {name}." in shown() and quiet(), seconds, f"{name} comes")
    except SystemExit:
        pass
    time.sleep(20)
    inputs = {said for who, said, _ in seen if who == "ses_main" and f"PLANNED-{name}" in said}
    lines = [line for said in inputs for line in said.splitlines() if line.startswith("[Next, ")]
    must(shown().count(f"Came back: {name}.") == 1 and len(inputs) == 1 and len(lines) == 1, f"{when}: the plan {name} came once: {lines}")
    must(name not in standing(), f"{when}: and stands no longer")


def net(when):
    count = shown().count("It is 42 after all.")
    tell(f"LOSE {when}")
    must(shown().count("It is 42 after all.") == count + 1 and not any("tell it to nobody" in text for text in shown()),
         f"{when}: words that reached nobody came back once, and he has them")


def at(seconds):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="seconds")


def waits_over(old, new, tag, when):
    """Plans that wait while one version stops and the other one comes: due in between, far away, and for an answer."""
    tell(f"PLAN-due{tag} AT {at(45)}")
    tell(f"PLAN-far{tag} AT 2027-06-01T09:00:00+00:00")
    tell(f"PLAN-asked{tag} AFTER {chats['other']}")
    print("    stand before the stop:", standing(), flush=True)
    must({f"far{tag}", f"asked{tag}"} <= standing().keys(), f"{when}: they stand before the stop")
    vibe(old, "stop")
    time.sleep(40)
    up(new, when)
    comes(f"due{tag}", when)
    must({f"far{tag}", f"asked{tag}"} <= standing().keys(), f"{when}: the others still stand: {standing()}")
    (WORK / f"go-asked{tag}").touch()
    comes(f"asked{tag}", when)
    net(when)
    tell(f"Anything else {when}?")
    said = next(said for who, said, _ in reversed(seen) if who == "ses_main" and f"Anything else {when}?" in said)
    print("    what it is told of its plans:", [line for line in said.splitlines() if line.startswith("plans:")], flush=True)


def main():
    for folder in (WORK / "home", HOME, WORK / "project"):
        folder.mkdir(parents=True)
    threading.Thread(target=talk.ThreadingHTTPServer(("127.0.0.1", talk.PORT), Listens).serve_forever, daemon=True).start()
    subprocess.run([f"{OLD}/bin/python", "-c", talk.SEED], env=env(OLD), cwd=WORK, check=True, timeout=60)
    up(OLD, "old")
    until(lambda: talk.model_source() or True, 240, "the stand-in is a source")
    api("sessions/main")
    api("sessions/ses_main", {"model": MODEL}, "PATCH")
    api("settings/experimental/topic-list", {"enabled": True}, "PUT")
    vibe(OLD, "bot", "speaking", "+slip", "on")
    project = api("projects", {"folder_path": str(WORK / "project")})
    project = project.get("project", project)["id"]
    chats["other"] = api("sessions", {"agent_backend": "vibey", "agent_name": "vibey", "project_id": project, "model": MODEL})["id"]
    api(f"sessions/{chats['other']}", {"model": MODEL}, "PATCH")
    tell("Are you there?")
    must(shown() == ["Yes."], f"it speaks by send, and its slip is shown to nobody: {shown()}")
    tell(f"PLAN-soon AT {at(30)}")
    comes("soon", "old")
    net("old")
    waits_over(OLD, NEW, "1", "new")
    waits_over(NEW, OLD, "2", "way back")
    waits_over(OLD, NEW, "3", "up again")
    must({"far1", "far2", "far3"} == standing().keys(), f"only the far ones stand: {standing()}")
    must(not any("{" in text for text in shown()), "no slip was ever shown")
    notices = rows("SELECT created_at, substr(content_text,1,200) FROM messages WHERE session_id='ses_main' AND type='notify'")
    print("    lines on the page beside the words:", notices, flush=True)
    print("ALL OK" if not talk.bad else f"FAILED: {len(talk.bad)}", flush=True)
    return 1 if talk.bad else 0


try:
    code = main()
except SystemExit as stop:
    print(f"BAD {stop}", flush=True)
    code = 1
finally:
    if talk.bad or code:
        for line in rows("SELECT context_seq, created_at, author, type, substr(coalesce(content_text, content_json), 1, 200) FROM messages WHERE session_id='ses_main' ORDER BY created_at, rowid"):
            print("   ", *line, flush=True)
    for venv in (NEW, OLD):
        subprocess.run([f"{venv}/bin/vibe", "stop"], env=env(venv), capture_output=True, timeout=120)
raise SystemExit(code)
