"""Each piece of the other backends taken back once: a test must go red. Refuses to go on when it is red without any change."""
import subprocess, sys
T=['tests/test_controller_loop_writers_perf.py']
S='storage/turn_speech.py'; R='core/speech_route.py'; D='storage/message_deliveries.py'; N='storage/room_numbers.py'; P='core/speech.py'
M=[
('a joiner ends the pause','core/session_turns.py','        self.awaited.set()\n',''),
('one more and no more','core/session_turns.py','if wait is None or last:','if wait is None:'),
('written again','core/session_turns.py','for wait in (*self.NATIVE_START_RECORD_RETRY_DELAYS, None):','for wait in (None,):'),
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
