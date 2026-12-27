import subprocess
p='tests/test_chat_apps_speak.py'; s=open(p).read()
a="    assert await ask(there, request) == unsure\n    tried"; assert s.count(a)==1
s=s.replace(a,"""    got = await ask(there, request)
    with there.engine.connect() as conn:
        print('\\nROWS', got, [dict(r._mapping) for r in conn.exec_driver_sql("SELECT id, type, platform, content_text, content_json, metadata_json, native_message_id FROM messages WHERE session_id=? AND author='agent'", (SID,))])
    tried""")
open(p,'w').write(s)
r=subprocess.run(['.venv/bin/python','-m','pytest','-q','-s','--tb=short',p],capture_output=True,text=True)
print(r.stdout[-9000:])
