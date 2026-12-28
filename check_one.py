"""Each piece undone once: the tests must notice. First unchanged and green."""
import subprocess, sys
from pathlib import Path
T = ["tests/test_speech_route.py", "tests/test_bot_harness_delivery.py", "tests/test_every_session_speaks.py", "tests/test_topic_commands.py", "tests/test_other_backends_speak.py"]
def run():
    r = subprocess.run([".venv/bin/python", "-m", "pytest", "-q", "--tb=line", "-x", *T], capture_output=True, text=True); return r.returncode, r.stdout.strip().splitlines()[-3:]
code, tail = run(); print("unchanged", code, tail[-1])
if code: print("\n".join(tail)); sys.exit(1)
U = [("the refusal", "core/speech_route.py", "    if own and turn and turn_speech.shows_its_final_message(conn, sid, turn['id']):", "    if False:"),
     ("only where it is read", "core/speech_route.py", "    if own and turn and turn_speech.shows_its_final_message(conn, sid, turn['id']):", "    if own and turn:"),
     ("a letter it plainly means", "core/speech_route.py", "own=name != handle or not (args.get('queue') or args.get('later')))", "own=True)"),
     ("a further topic", "core/speech_route.py", "own=name != handle or not (args.get('queue') or args.get('later')))", "own=name == handle and not (args.get('queue') or args.get('later')))"),
     ("a new topic", "core/speech_route.py", "return _denial(conn, sid, handle, own=True) or {'ok'", "return _denial(conn, sid, handle) or {'ok'"),
     ("a shell of another program", "core/speech_route.py", "return read if read.get('code') == 'room_final_is_read' else {", "return {"),
     ("its words", "vibe/cli_send.py", '    if code == "room_final_is_read":\n', '    if code == "never":\n'),
     ("the words that were not sent", "vibe/cli_send.py", '"room_no_live_turn_generic", "room_final_is_read"})', '"room_no_live_turn_generic"})'),
     ("the fact in the line", "core/session_turns.py", "for facts in (old, whose, late, read)", "for facts in (old, whose, late)"),
     ("not in a Turn that speaks", "core/session_turns.py", "if leader_turn_id and not speaks_by_send else {}", "if leader_turn_id else {}"),
     ("posted elsewhere, line", "storage/turn_speech.py", "if not without or posted(conn, without) or not", "if not without or not"),
     ("posted elsewhere, command", "storage/turn_speech.py", "return speaks_otherwise(conn, session_id) and not (without and posted(conn, without))", "return speaks_otherwise(conn, session_id)"),
     ("only where it speaks, line", "storage/turn_speech.py", "or not speaks_otherwise(conn, session_id):\n        return {}", "or False:\n        return {}"),
     ("work in the background", "storage/turn_speech.py", "    return _speaks(conn, session_id, _backend(conn, session_id))", "    return speaks(conn, session_id)"),
     ("who asked nothing", "storage/turn_speech.py", "spec.get('source_kind') == 'cli' and spec.get('no_reply') is not True", "spec.get('no_reply') is not True"),
     ("no answer wanted", "storage/turn_speech.py", "spec.get('source_kind') == 'cli' and spec.get('no_reply') is not True", "spec.get('source_kind') == 'cli'")]
bad = 0
for name, path, a, b in U:
    p = Path(path); s = p.read_text(); assert s.count(a) == 1, (name, s.count(a)); p.write_text(s.replace(a, b))
    code, tail = run(); p.write_text(s); print("RED  " if code else "GREEN", name, "|", tail[-1]); bad += not code
print("UNNOTICED:", bad)
