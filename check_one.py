"""Each piece of the other backends taken back once: a test must go red. Refuses to go on when it is red without any change."""
import subprocess, sys
T=['tests/test_other_backends_speak.py','tests/test_opencode_restore_polls.py']
S='storage/turn_speech.py'; R='core/speech_route.py'; D='storage/message_deliveries.py'; N='storage/room_numbers.py'; P='core/speech.py'
M=[
('its own key',S,'(not backend_speaks(conn, backend) or','(not (backend in OTHER_BACKENDS or backend == "vibey") or'),
('only these',S,"backend == 'vibey' or backend in OTHER_BACKENDS and bool(","backend == 'vibey' or bool(True or "),
('no slip there',S,"if backend == 'vibey' and slip_enabled(conn)","if slip_enabled(conn)"),
('the backend is asked',S,"snapshot(conn, session_id, backend or 'vibey') != '{}'","snapshot(conn, session_id, 'vibey') != '{}'"),
('the news',S,"    return SPEAKING_TRANSITION_LINE if pending == 'final' else SPEAKING_AGAIN_LINE","    return None"),
('the news is placed','core/session_turns.py','                    plan_lines = (news, *plan_lines)','                    pass'),
('the shell',  'core/caller_context.py','        env[AVIBE_SPEECH_CALL_ENV] = TURN','        pass'),
('not for vibey','core/caller_context.py',' and context.backend != "vibey":',':'),
('the prompt','core/system_prompt_injection.py','        speaks_by_send, topics = True, names_topics','        pass'),
('text beside its work','core/message_dispatcher.py',"            level = 'process'  # Beside",'            pass  # Beside'),
('a step','core/message_dispatcher.py',"kept = await self.emit_agent_message(unseen, 'assistant', text, parse_mode, citations=citations, output=","kept = await self.emit_agent_message(unseen, 'nothing', '', parse_mode, citations=citations, output="),
('an earlier answer','core/message_dispatcher.py',"        unheard = speech_end or (marked and","        unheard = speech_end or (False and"),
('as good as delivered','core/message_dispatcher.py',"                return kept  # As good","                return None  # As good"),
('once after a restart','core/message_dispatcher.py',"idempotency_key=key) if key else None) or key or 'kept'","idempotency_key=None)) or key or 'kept'"),
('goes on as before',"core/session_turns.py",'payload.get("speaks_by_send") is True)','True)'),
('the running turn',S,"    return turn['id'], turn['state'] == 'active'","    return None, False"),
('a confirmed start',S,"    return turn['id'], turn['state'] == 'active'","    return turn['id'], True"),
('only a marked one',S,"turn['backend'] == 'vibey' or not marked(conn, turn['id'])","turn['backend'] == 'vibey'"),
('asked again',R,"(key, sid)).scalar()\n            turn, confirmed","(key, 'x')).scalar()\n            turn, confirmed"),
('no response of its own',P,"        if call.response_seq is None or turn_speech.live_call(turn_id, call):","        if turn_speech.live_call(turn_id, call):"),
('letters are stamped','storage/agent_messages.py',"        if confirmed:","        if False:"),
('letters of a confirmed start','storage/agent_messages.py',"        if confirmed:","        if turn:"),
('watched again','modules/agents/opencode/poll_loop.py','            platform_specific["speaks_by_send"] = True','            pass'),
('its backend after that','modules/agents/opencode/poll_loop.py','            platform_specific.setdefault("vibe_agent_backend", "opencode")','            pass'),
('its shell after that','modules/agents/opencode/agent.py','                    restored_caller_env[AVIBE_SPEECH_CALL_ENV] = SPEAKS_IN_ITS_TURN','                    pass'),
('for no other turn',R,"        if turn != (waits_for or turn) and waits_for != ALONE:","        if False:"),
('waits for the record',R,"        if time.monotonic() > until:\n            return TURN, None\n        waits_for","        if True:\n            return TURN, None\n        waits_for"),
('nor for his next words',R,"            if turn and waits_for == ALONE and not turn_speech.begun_by_its_program(conn, turn):","            if False:"),
('a lost wait is no letter',R,"        if turn != (waits_for or turn) and waits_for != ALONE:\n            return TURN, None","        if turn != (waits_for or turn) and waits_for != ALONE:\n            return None, None"),
('something in the background','core/message_dispatcher.py',"and (current_runtime_turn or output_semantics.detached))","and current_runtime_turn and not output_semantics.detached)"),
('the way stays',S,"    if backend != 'vibey' and _runs_on(conn, session_id):","    if False and _runs_on(conn, session_id):"),
('only while it runs',S,"get('phase') == 'active' for row in rows)","get('phase') for row in rows) or True"),
('claude goes on by itself','modules/agents/claude_agent.py',"            (context.platform_specific or {}).get(\"speaks_by_send\") is True\n            and not self._buffered","            False\n            and not self._buffered"),
('not while his words wait','modules/agents/claude_agent.py',"            and all(getattr(request, \"_claude_synthetic_owner\", False)","            and all(True or getattr(request, \"_claude_synthetic_owner\", False)"),
('a script reads it','core/message_dispatcher.py',"                    for_a_script = text","                    pass"),
('and is shown it','core/scheduled_tasks_models.py',"                and not turn_speech.reads_the_final_message(conn, [str(run.get('id') or '')])):","                ):"),
('a task posts it','core/message_dispatcher.py',"        if posted:  #","        if False:  #"),
('no shell is asked for',R,"if token == TURN or ((binding","if ((binding"),
('of its turn',P,"(caller.response_id, None) if caller.response_seq is None else conn","(None, None) if caller.response_seq is None else conn"),
('number at the start',D,'    _number_ahead(conn, values, initial_delivery_id)\n',''),
('number of a joining word',D,'    if opened and leads:  # The first of a batch becomes the Message.','    if False:'),
('number after a wait',D,'    _number_ahead(conn, started, str(delivery["id"]))\n',''),
('taken over',N,"if result.rowcount else number_for(conn, sid, row['id'])",'if result.rowcount else None'),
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
