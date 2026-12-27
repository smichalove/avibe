"""Each piece of the chat apps taken back once: a test must go red. Refuses to go on when it is red without any change."""
import subprocess, sys
T=['tests/test_chat_apps_speak.py']
S='storage/turn_speech.py'; R='core/speech_route.py'; P='core/speech.py'; N='storage/room_numbers.py'; A='core/agent_input.py'; O='modules/im/one_try.py'
M=[
('its own key',S,'(chat_apps(conn) and chat_app(conn, session_id) is not None)','(chat_app(conn, session_id) is not None)'),
('it is asked at all',S,'    return in_web_chat(conn, session_id) or (chat_apps','    return in_web_chat(conn, session_id) or (False and chat_apps'),
('numbered',N,'    return turn_speech.in_web_chat(conn, sid) or turn_speech.chat_app(conn, sid) is not None','    return turn_speech.in_web_chat(conn, sid)'),
('kept as a step first',P,"message_type='assistant', source='agent', text=text,\n        metadata","message_type='result', source='agent', text=text,\n        metadata"),
('sent',P,"        await controller.emit_agent_message(context, 'result', row['text'], output=MessageOutput(","        await controller.emit_agent_message(context, 'nothing', '', output=MessageOutput("),
('carried',"core/handlers/cli_requests.py",'    return result(await carry(controller, answer)) if OUTWARD in answer else answer',"    answer.pop(OUTWARD, None)\n    return result(answer) if 'payload' not in answer else answer"),
('the line above',A,'        return RoomInputEntry(rooms.address_of(session_id))','        return None'),
('who and where in the line',A,'                facts.insert(0, _im_label(self.im_origin, show_sender=show_sender))','                pass'),
('its own road',P,'    row = (_keep(conn, sid, agent, text, turn, name, there[1]) if app else','    row = (_keep(conn, sid, agent, text, turn, name, there[1]) if False else'),
('without the mark',P,"for key, value in context.platform_specific.items() if key != 'speaks_by_send'}","for key, value in context.platform_specific.items()}"),
('not published in the page',P,"    if row.get(TO_CARRY):\n        return","    if False:\n        return"),
('in its own turn',P,"    if app and (not there or there[0] != turn):","    if app and not there:"),
('where its turn came from',P,"_keep(conn, sid, agent, text, turn, name, there[1]) if app","_keep(conn, sid, agent, text, turn, name, 'telegram') if app"),
('silence ends it',O,"            if self._word.silent:","            if False:"),
('a refusal goes on',O,"self._word.silent, self._word.refused = reason is None, reason","self._word.silent, self._word.refused = True, reason"),
('for this word alone','core/message_dispatcher.py',"            im_client = Once(im_client, one_try)","            pass"),
('a file that is there','core/message_dispatcher.py',"                if upload_result and name in lost:","                if False:"),
('nobody in the background',S,"if row and row.visibility == 'foreground' else ''","if row else ''"),
('text beside its work','core/message_dispatcher.py',"(canonical_type == 'assistant' or canonical_type == 'toolcall' and 'vibe send' in text)","(canonical_type == 'toolcall' and 'vibe send' in text)"),
('the line of the command','core/message_dispatcher.py'," or canonical_type == 'toolcall' and 'vibe send' in text)",")"),
('a repeat hears the same','core/speech_route.py',"            if not new and (became := speech.became_of(conn, word.message_id)):","            if False:"),
('only the display says so',P,"    if out:\n        answer","    if True:\n        answer"),
('not one kept here alone',P," AND json_extract(metadata_json,'$.delivery_suppressed') IS NOT 1 ",""),
('its files are named',P,"'silent': word.silent} if word.lost_files else {})","'silent': word.silent} if False else {})"),
('a refusal is told',P,"    elif word.refused and not word.silent and not word.taken:","    elif False:"),
('nobody knows while it goes',P,"                  'carried': {'ok': False, 'code': 'room_not_confirmed', 'app': platform}})","                  })"),
('it stands with it',P,"    conn.exec_driver_sql(\"UPDATE messages SET metadata_json=json_set(metadata_json,'$.carried'","    None and conn.exec_driver_sql(\"UPDATE messages SET metadata_json=json_set(metadata_json,'$.carried'"),
('no id is silence',O,"            if not sent:  #","            if False:  #"),
('its beginning once','core/message_dispatcher.py',"                if index and (one_try := ONE_TRY.get()):","                if False:"),
('what lark refuses','modules/im/feishu.py','raise SendRejected(f"Feishu reply card failed','raise RuntimeError(f"Feishu reply card failed'),
('a true reason','core/handlers/room_revisions.py',"'in_chat_app' if turn_speech.chat_app(conn, bot_sid) else 'not_partner'","'not_partner'"),
('what the command says','vibe/cli_send.py','        if code == "room_not_confirmed":','        if False:'),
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
