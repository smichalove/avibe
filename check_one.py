"""Take each piece back once: a test must notice. Hosted, never on the owner's Mac."""
import subprocess,sys
T=['tests/test_speech_route.py','tests/test_closing_slip.py','tests/test_every_session_ends.py','tests/test_room_cards.py']
M=[
('a script is refused','core/speech_route.py','    if not token and caller.is_a_definitions_command and name == handle:','    if False:'),
('a topic too','core/speech_route.py',' and name == handle:\n        return None  # A script',':\n        return None  # A script'),
('a call of a Turn','core/speech_route.py','    if not token and caller','    if caller'),
('the shell of a Turn: backend','core/caller_context.py',' and not self.backend',''),
('the shell of a Turn: platform','core/caller_context.py',' and not self.platform',''),
('a note is an answer','core/closing_slip.py'," AND json_extract(e.payload_json, '$.replyTo') IS NOT NULL",''),
('the page of a topic','core/closing_slip.py','*rooms.topic_pages(conn, session_id)',''),
('a page is nobody','core/closing_slip.py','    return conn.execute(sql(PAGE_ANSWER), {"pages": pages, "begun": begun}).first() is None','    return True'),
('an older one','core/closing_slip.py'," AND e.created_at >= :begun",' AND :begun = :begun'),
('by the kind, over all pages','core/closing_slip.py','WHERE +e.event_type','WHERE e.event_type'),
]
bad=0
r=subprocess.run(['.venv/bin/python','-m','pytest','-q','-x',*T],capture_output=True,text=True,timeout=900); print('unchanged:',(r.stdout.strip().splitlines() or ['?'])[-1][:110],flush=True)
if r.returncode: sys.exit(r.stdout[-6000:]+'\nred without any change: nothing below would prove anything')
for name,path,a,b in M:
    s=open(path).read()
    if s.count(a)!=1: print('??',name,s.count(a)); bad+=1; continue
    open(path,'w').write(s.replace(a,b))
    try:
        r=subprocess.run(['.venv/bin/python','-m','pytest','-q','-x',*T],capture_output=True,text=True,timeout=400); last=(r.stdout.strip().splitlines() or ['?'])[-1][:110]
    finally: open(path,'w').write(s)
    ok='failed' in last or 'error' in last; bad+=not ok; print('ok ' if ok else 'BAD',name,'|',last,flush=True)
sys.exit(bool(bad))
