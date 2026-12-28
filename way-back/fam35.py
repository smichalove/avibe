"""What leaves for the models of three families and for the partner, whole: one version, the same acts, every raw request kept.

    python fam35.py VENV VENV WORKDIR OUT          Vibey over Anthropic, Responses and Google, and the partner; the provider is a stand-in
    python fam35.py compare OLD_OUT NEW_OUT        every line of the last request of each, and what was asked in which order
"""
import json
import re
import sys
from pathlib import Path

if sys.argv[1] == "compare":
    import difflib
    old, new = (json.loads(Path(p).read_text()) for p in sys.argv[2:4])
    places = 0

    def lines(value, at=""):
        if isinstance(value, dict):
            return [each for key in sorted(value) for each in lines(value[key], f"{at}/{key}")]
        if isinstance(value, list):
            return [each for item in value for each in lines(item, f"{at}/-")]
        return [f"{at}: {piece}" for piece in value.split("\n")] if isinstance(value, str) else [f"{at}: {json.dumps(value)}"]

    def lay(what, a, b):
        global places
        found = 0
        for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag != "equal":
                found += 1
                print(f"    {what}:\n      old {json.dumps(a[a1:a2], ensure_ascii=False)[:1500]}\n      new {json.dumps(b[b1:b2], ensure_ascii=False)[:1500]}")
        places += found
        print(f"{'ok ' if not found else '-- '} {what}: {len(a)} and {len(b)} lines, {found} places differ", flush=True)

    assert old["order"].keys() == new["order"].keys() and len(old["order"]) == 4, (list(old["order"]), list(new["order"]))
    for who in old["order"]:
        lay(f"{who}: what was asked, and in which order", old["order"][who], new["order"][who])
        lay(f"{who}: the last request, whole", lines(json.loads(old["last"][who])), lines(json.loads(new["last"][who])))
    print(f"PLACES THAT DIFFER: {places}", flush=True)
    raise SystemExit(0)

import secrets  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

OUT = Path(sys.argv[4])
sys.argv = sys.argv[:4]
sys.path.insert(0, str(Path(__file__).parent))
import stand  # noqa: E402
import talk  # noqa: E402
from talk import HOME, NEW, WORK, api, env, until, up  # noqa: E402

WAYS = [("claude", "claude-opus-5-6", "anthropic", ""), ("gpt", "gpt-6.3-astra", "openai_responses", "/openai/v1"), ("gemini", "gemini-4-neon", "google", "/v1beta")]
known = {}


def plain(text):
    """Ids, times and places out; another id in the same place stays a difference."""
    names = dict(known)
    text = text.replace(str(WORK), "WORK").replace(str(NEW), "VENV")
    text = re.sub(r"\b(?:ses|trn_|msg_|toolu_|proj_|agt_|dlv_|top|call_)[a-z0-9_-]{10,}\b|\b[0-9a-f]{12}\b|\b[0-9a-f]{32}\b|\b[0-9a-f]{64}\b|\b[0-9a-f]{8}-[0-9a-f-]{27}\b",
                  lambda found: names.setdefault(found[0], f"<id{len(names)}>"), text)
    text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z| ?UTC[+-]\d\d:\d\d|[+-]\d\d:\d\d)?", "TIME", text)
    text = re.sub(r"\b(msg_|toolu_|fc_|call_x)\d+\b", r"\1N", text)
    return re.sub(r"\b\d\d:\d\d(?::\d\d)?\b", "TIME", text)


def idle(chat, seconds=120):
    def rests():
        state = api(f"sessions/{chat}/turn-state")
        return state["foreground"] == "idle" and not state["in_flight"] and not state["pending_input_count"]
    until(rests, seconds, f"{chat} is idle")
    time.sleep(1.5)
    until(rests, seconds, f"{chat} is idle")


def post(chat, words):
    api(f"sessions/{chat}/messages", {"text": words, "metadata": {"client_message_id": secrets.token_hex(8)}})
    time.sleep(0.5)
    idle(chat)


def main():
    project = WORK / "shop"
    for folder in (WORK / "home", HOME, project):
        folder.mkdir(parents=True)
    (project / "AGENTS.md").write_text("# The shop\nBe brief.\n")
    _, url = stand.serve()
    subprocess.run([f"{NEW}/bin/python", "-c", talk.SEED], env=env(NEW), cwd=WORK, check=True, timeout=60)
    up(NEW, "the service")

    def engine():
        try:
            api("models/runtime/install", {})
        except RuntimeError:
            pass
        return api("models/runtime/status")["runtime"]["status"].get("health") == "ok"
    until(engine, 240, "the engine is there")
    for lane, model, protocol, base in WAYS:
        source = api("models/sources", dict(kind="api_key", vendor="custom", protocol=protocol, display_name="Stand-in " + lane, base_url=url + base, key="stand-in-" + "x" * 24))["source"]
        have = api("models/agents/vibey/models")["agent"].get("catalog_models") or []
        if model not in {each.get("id") for each in have}:
            api("models/agents/vibey/models", {"baseline": have, "models": [*have, {"id": model, "origin": "manual"}]}, "PUT")
        api(f"models/agents/vibey/chain?model={model}", {"hops": [{"source_id": source["id"], "model_id": model}]}, "PUT")
    api("sessions/main")
    api("sessions/ses_main", {"model": WAYS[0][1]}, "PATCH")
    api("settings/experimental/topic-list", {"enabled": True}, "PUT")  # As on his Mac.
    pid = api("projects", {"folder_path": str(project)})
    pid = pid.get("project", pid)["id"]
    chats = {lane: api("sessions", {"project_id": pid, "agent_name": "vibey", "model": model})["id"] for lane, model, *_ in WAYS}
    chats["partner"] = "ses_main"
    writer = api("sessions", {"project_id": pid, "agent_name": "vibey", "model": WAYS[0][1]})["id"]
    known.update({chat: f"<{lane}>" for lane, chat in chats.items()} | {writer: "<writer>"})
    for lane, chat in chats.items():
        post(chat, f"Hello from {lane}. Say ok.")
        post(chat, "Please run this for me.\nRUN: echo one; ls")
        to = "main" if lane == "partner" else chat
        post(writer, f"Please run this for me.\nRUN: vibe send {to} <<'MSG_END'\nThe flour for {lane} is here.\nMSG_END")
        until(lambda: any(f"The flour for {lane} is here." in stand.last(x["body"])[0] and "RUN: " not in stand.last(x["body"])[0] for x in list(stand.SEEN)), 90, f"{lane}: the letter is read")
        idle(chat)
        post(chat, f"And what is left, {lane}?")
    time.sleep(3)
    order, last = {}, {}
    for lane, chat in chats.items():
        mine = [x for x in stand.SEEN if stand.tools_of(x["body"]) and re.search(rf"session: {re.escape(chat)}\b", json.dumps(x["body"]))
                and re.findall(r"session: (ses_?\w+)", json.dumps(x["body"]))[0] == chat]
        order[lane] = [plain(f"{x['path']} {sorted(x['headers'].items())} {plain(stand.last(x['body'])[0])[-300:]!r} -> {str(x['answer'])[:200]}") for x in mine]
        last[lane] = plain(json.dumps(mine[-1]["body"], ensure_ascii=False))
        print(f"{lane}: {len(mine)} requests, the last one of {len(last[lane])} characters", flush=True)
    OUT.write_text(json.dumps({"order": order, "last": last}, ensure_ascii=False))
    return 0


try:
    code = main()
except SystemExit as stop:
    print(f"BAD {str(stop)[:5000]}", flush=True)
    code = 1
finally:
    stand.GO.set()
    subprocess.run([f"{NEW}/bin/vibe", "stop"], env=env(NEW), capture_output=True, timeout=120)
raise SystemExit(code)
