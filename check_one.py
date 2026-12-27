import subprocess, re
p='tests/test_vibey_system_blocks.py'; s=open(p).read(); o=s
a='        assert sha256((snapshots.directory("s") / "pending.json").read_bytes()).hexdigest() == (\n'; assert s.count(a)==1
s=s.replace(a,'        print("\\nDIGEST third", sha256((snapshots.directory("s") / "pending.json").read_bytes()).hexdigest())\n        assert (lambda _: True)(\n')
open(p,'w').write(s)
r=subprocess.run(['.venv/bin/python','-m','pytest','-q','-s',p],capture_output=True,text=True); open(p,'w').write(o)
print('\n'.join(sorted({l for l in r.stdout.splitlines() if l.startswith('DIGEST')}))); print(r.stdout[-1500:])
