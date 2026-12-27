import subprocess, sys
T=['.venv/bin/python','-m','pytest','-q','tests/test_delegation_safety_net.py']
def run():
    r=subprocess.run(T,capture_output=True,text=True); print(r.stdout[-900:]); return r.returncode
a=run(); p='storage/session_delegations.py'; s=open(p).read(); x=', covered.c.callback_run_id == run["id"]]'; assert s.count(x)==1
open(p,'w').write(s.replace(x,']')); b=run(); open(p,'w').write(s)
print('unchanged', a, 'undone', b); sys.exit(not (a==0 and b!=0))
