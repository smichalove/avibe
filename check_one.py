"""Each piece of the other backends taken back once: a test must go red. Refuses to go on when it is red without any change."""
import subprocess, sys
T=['tests/test_other_backends_speak.py','tests/test_claude_agent_initiated_turn.py','tests/test_every_session_speaks.py']
S='storage/turn_speech.py'; R='core/speech_route.py'; D='storage/message_deliveries.py'; N='storage/room_numbers.py'; P='core/speech.py'
M=[
('claude is told','core/speaking_texts.py','    if backend == "claude":','    if False:'),
('claude alone','core/speaking_texts.py','    if backend == "claude":','    if backend:'),
('its last words','core/message_dispatcher.py','of_its_own is not None or bool(text and text.strip()))','of_its_own is not None or False)'),
('words before an empty end','core/message_dispatcher.py','(of_its_own is not None or bool(','(False or bool('),
('not what a script reads','core/message_dispatcher.py','last_words = not a_script_reads_it and (','last_words = True and ('),
('whose runs they were about','core/message_dispatcher.py','self._who_waits_for_the_end, context, of_its_own)','self._who_waits_for_the_end, context)'),
('claude says so','modules/agents/claude_agent.py','                last_words=said_at_last(record.text, record.activities),\n',''),
('nothing where it wrote nothing','core/closing_slip.py','if strip_silent_blocks(text or "").strip() else {})','if True else {})'),
('where it had started','core/closing_slip.py','**({"origin_turn": began} if began else {}), ',''),
('from nobody','core/handlers/message_handler.py',' if spec.get("author_name") != NET else None,',','),
('a comment names its kind','core/handlers/message_handler.py','if spec.get("author_name") != NET else None,','if spec.get("delivery_source") != "harness" else None,'),
('once','core/closing_slip.py','            if turn["id"] == ending:  #','            if False:  #'),
('only where he asked','core/closing_slip.py','    if asked is None or not reached_nobody','    asked = asked or turn\n    if not reached_nobody'),
('back to where he asked','core/closing_slip.py','            origin = facts.get("origin_turn") or facts.get("turn_id")','            origin = None'),
('not when it was said','core/closing_slip.py','    if asked is None or not reached_nobody(conn, turn["id"], person=True):','    if asked is None:'),
('before what waits','core/closing_slip.py','priority="p1", state="queued"','priority="p3", state="queued"'),
('and before what waited longer','core/closing_slip.py','    first = min(filter(None, (turn["started_at"], ','    first = max(filter(None, (turn["started_at"], '),
('no row in the queue','storage/message_deliveries.py','is_quota_row(row) or include_steering and for_the_agent_alone(row)','is_quota_row(row)'),
('not in the count','storage/message_deliveries.py','if not is_quota_row(row) and not for_the_agent_alone(row))','if not is_quota_row(row))'),
('nor on the page of the command line','storage/message_deliveries.py','.not_like("closing_net:%"))','.not_like("another:%"))'),
('whose place','core/closing_slip.py','platform=his["platform"], author="harness"','platform="avibe", author="harness"'),
('they come back','storage/message_deliveries.py','evidence.get(closing_slip.LAST_WORDS):','False:'),
('only of a turn that ended well','storage/message_deliveries.py','if outcome == "completed" and evidence.get(closing_slip','if evidence.get(closing_slip'),
('read, not shown','core/closing_slip.py','message_type="agent_initiated", metadata={key','message_type="harness", metadata={key'),
("nobody's in an archived one",'core/closing_slip.py'," AND s.status = 'active' WHERE d.id"," WHERE d.id"),
('whose authority','core/closing_slip.py','for key in ("resource_user_context", "delegated_memory_owner") if key in known}','for key in ()}'),
]

def run(limit):
    r=subprocess.run(['.venv/bin/python','-m','pytest','-q','-x',*T],capture_output=True,text=True,timeout=limit)
    return r,(r.stdout.strip().splitlines() or ['?'])[-1][:110]
bad=0; r,last=run(900); print('unchanged:',last,flush=True)
if r.returncode: sys.exit(r.stdout[-6000:]+'\nred without any change: nothing below would prove anything')
for name,path,a,b in M:
    s=open(path).read()
    if s.count(a)!=1: print('??',name,s.count(a)); bad+=1; continue
    open(path,'w').write(s.replace(a,b))
    try: _,last=run(400)
    finally: open(path,'w').write(s)
    ok='failed' in last or 'error' in last; bad+=not ok; print('ok ' if ok else 'BAD',name,'|',last,flush=True)
sys.exit(bool(bad))
