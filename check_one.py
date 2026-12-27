"""Take each piece of the small PR back once: a test must notice. Hosted, never on the owner's Mac."""
import subprocess,sys
S='vibe/cli_send.py'; T_='storage/turn_speech.py'; A='core/agent_input.py'
T=['tests/test_every_session_speaks.py','tests/test_speech_route.py','tests/test_speaking_a_cli_and_headers.py','tests/test_one_line_header.py']
M=[
('full id: no second try',S,"    return bool(speech_call and target_name and _is_own_room(target_name))","    return bool(speech_call and target_name and not target_name.startswith('ses_') and _is_own_room(target_name))"),
("full id: a partner's letter twice",S,"    return bool(speech_call and target_name and _is_own_room(target_name))","    return bool(speech_call and target_name)"),
('after a script: both sentences',T_,"                return 'asker' if scripts else None","                return 'final' if scripts else None"),
('a script is a change of the way',T_,'            if last is not None and _for_its_asker(conn, last[0]):','            if False:'),
('so many scripts',T_,"            return 'asker' if scripts else None  # Nobody knows","            return 'final'  # Nobody knows"),
('what was shown to a script counts',T_,"        prior = prior.where(m.created_at < before)","        pass"),
("a fork's own answers to scripts",T_,"    return 'final' if scripts else None","    return None"),
('a silent Turn ends the search',T_,"            elif last is None:\n                break","            else:\n                break"),
('an answer asks as a letter',A,'if _ANSWERS.match(label) else ("write back when done"','if False else ("write back when done"'),
]
bad=0
r=subprocess.run(['.venv/bin/python','-m','pytest','-q','-x',*T],capture_output=True,text=True,timeout=900); print('unchanged:',(r.stdout.strip().splitlines() or ['?'])[-1][:110],flush=True)
if r.returncode: sys.exit('red without any change: nothing below would prove anything')
for name,path,a,b in M:
    s=open(path).read()
    if s.count(a)!=1: print('??',name,s.count(a)); bad+=1; continue
    open(path,'w').write(s.replace(a,b))
    try:
        r=subprocess.run(['.venv/bin/python','-m','pytest','-q','-x',*T],capture_output=True,text=True,timeout=400); last=(r.stdout.strip().splitlines() or ['?'])[-1][:110]
    finally: open(path,'w').write(s)
    ok='failed' in last or 'error' in last; bad+=not ok; print('ok ' if ok else 'BAD',name,'|',last,flush=True)
sys.exit(bool(bad))
