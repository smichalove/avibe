"""Take each piece of the callbacks change back once: a test must notice. Hosted, never on the owner's Mac."""
import subprocess,sys
D='storage/session_delegations.py'; C='vibe/cli_agent.py'; A='core/agent_input.py'; N='core/handlers/delegation_safety_net.py'
T=['tests/test_delegation_safety_net.py','tests/test_one_line_header.py','tests/test_cli_agent_run_schema.py','tests/test_scheduled_tasks.py::test_a_run_that_did_not_complete_always_tells_its_sender','tests/test_speaking_texts.py','tests/test_quota_callers.py','tests/test_who.py']
M=[
('an answer opens nothing',D,' or facts.get("answers") is not None',''),
('nor what settles',D,' or answered:\n',':\n'),
('no reply',D,'facts.get("no_reply") is True or ',''),
('both ways',D,'.in_(("open", "notified")),\n        )','.in_(("open", "notified", "answered")),\n        )'),
('idle answers nothing',D,'            continue  # That somebody','            pass  # That somebody'),
('watch',D,'run_definitions.c.definition_type == "watch", ',''),
('one-time',D,', run_definitions.c.schedule_type == "at")',')'),
('daily',D,'run_definitions.c.schedule_type == "at"','run_definitions.c.schedule_type != ""'),
('paused',D,'run_definitions.c.session_id == session_id, run_definitions.c.enabled == 1,','run_definitions.c.session_id == session_id,'),
('gone',D,'            run_definitions.c.deleted_at.is_(None), run_definitions.c.retired_at.is_(None),\n','            run_definitions.c.retired_at.is_(None),\n'),
('letter on its way',D,'agent_runs.c.source_actor == session_id,\n            agent_runs.c.status.in_(_LIVE_RUN_STATUSES), _NOT_ACCEPTED,','agent_runs.c.source_actor == "",\n            agent_runs.c.status.in_(_LIVE_RUN_STATUSES), _NOT_ACCEPTED,'),
('taken in is no way',D,'agent_runs.c.status.in_(_LIVE_RUN_STATUSES), _NOT_ACCEPTED,','agent_runs.c.status.in_(_LIVE_RUN_STATUSES),'),
('approval',D,'("pending", "signing")','("signing",)'),
('approved, not told',D,'vault_requests.c.callback_status == "pending", requester','vault_requests.c.callback_status == "", requester'),
('leaf',D,'        if not others and current != session_id:\n            return True\n',''),
('chain',D,'        todo.extend(','        [].extend('),
('one line',N,'"harness.idleOwesAnswer" if number else','"harness.idleOwesWork" if number else'),
('words',N,'"failed_message_words": first_words_of(conn, number) if number else None,',''),
('nothing below',A,'                if label.endswith(_NO_ANSWER):\n                    body = ""\n',''),
('no result back','core/scheduled_tasks.py','            return None  # A result is a letter','            pass  # A result is a letter'),
('old forms: client',C,'        print(line, file=cli.sys.stderr)\n        return 2\n','        pass\n'),
('old forms: service','core/handlers/cli_requests.py','                elif line := old_form(args, request.caller_env):','                elif line := None:'),
('wait timeout 0',C,'if given(key) is not None and given(key) is not False]','if given(key)]'),
('queue is next',C,'"--when", "next"','"--when", "later"'),
('a partner is told of','storage/message_deliveries.py',"speaks_by_send=True, result_text='')","speaks_by_send=True, result_text='', delegation_receipt_eligible=False)"),
('a failure is of its own letter',D,'select(covered.c.id).where(covered.c.id == session_delegations.c.run_id, or_(*stands_for))','select(covered.c.id).where(or_(*stands_for))'),
('signing',D,'("pending", "signing")','("pending",)'),
('taken over at the update','core/scheduled_tasks.py','            self.request_store.adopt_waited_runs()','            pass'),
('an answer that holds work','storage/quota_callers.py','    if not created_at or latest and','    if True or latest and'),
('a word back since','storage/quota_callers.py','    ).limit(1)) is None','    ).limit(1)) is None or True'),
('the later one for both','storage/quota_callers.py','    if not created_at or latest and latest.created_at > created_at:','    if not created_at:'),
('queue and no-reply',C,',\n         ("queue", "--queue"), ("no_reply", "--no-reply"))',')'),
('who: asked before','core/services/who.py'," AND p.state IN ('open','notified')",''),
('who: an answer','core/services/who.py'," AND json_extract(r.metadata_json,'$.answers') IS NULL",''),
('an older patrol',D,', run_definitions.c.created_at > since',''),
('older than its own letter',D,'todo.extend(tuple(each) for each in others)','todo.extend((each[0], since) for each in others)'),
('each by its own day',D,'        if current in seen and since >= seen[current]:','        if current in seen:'),
('first taken in','storage/quota_callers.py',', "taken_in": _taken_in(conn, rid)})','})'),
('got through','storage/quota_callers.py','        d.state == "accepted", d.materialized_at > taken_in,\n',''),
('to itself',C,'            address = caller.session_id + slash + number','            pass'),
('a report without a number','core/session_turns.py','"settles": author in waited_for','"settles": False'),
('the second opens again','core/session_turns.py','                waited_for.discard(author)','                pass'),
('a batch not linked yet',D,'            if turn := run["callback_terminal_turn_id"]:','            if False:'),
('names topics','core/system_prompt_injection.py','_with_topic_mentions(block) if names_topics else block','_with_topic_mentions(block) if topics else block'),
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
