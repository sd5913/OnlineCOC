import asyncio
import copy
import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from onlinecoc.server import create_app
from onlinecoc_ai.errors import AiError
from onlinecoc_ai.generation import Generation
from onlinecoc_ai.repository import Repository
from test_coordinator import setup, Fake, completion, wait_task
from test_entrypoints import application, command, committed
from test_access_batches import session, submit, tool_call
from test_known_runtime import install


def prepared(app,owner='player1'):
    s=session(app,owner);r=submit(app,s,who=owner)
    request=app.repository.state()['requests'][r['requestId']]
    return Generation(app.coordinator,'kp',request),request


def test_owner_paging_duplicate_conflict_identity_and_restart(application):
    app=application;install(app)
    gen,request=prepared(app)
    first=app.owner_log.execute(gen,request,'room_append_action_log',{'text':'私人补记 <script>不执行</script>'})
    assert app.owner_log.execute(gen,request,'room_append_action_log',{'text':first['entry']['text']})['deduplicated']
    with pytest.raises(AiError,match='OWNER_LOG_CONFLICT'):
        app.owner_log.execute(gen,request,'room_append_action_log',{'text':'覆写'})
    gen2,request2=prepared(app)
    app.owner_log.execute(gen2,request2,'room_append_action_log',{'text':'第二条'})
    page=app.owner_log.page('player1',{'limit':1})
    assert page['items'][0]['text']=='第二条' and page['nextBefore']
    assert app.owner_log.page('player1',{'before':page['nextBefore']})['items'][0]['id']==first['entry']['entryId']
    assert app.owner_log.page('player2',{})['items']==app.owner_log.page('kp',{})['items']==[]
    saved=copy.deepcopy(app.owner_log.page('player1',{}));directory=app.repository.directory;scope=app.repository.state()['scopeId']
    app.repository.close();reopened=Repository(directory,scope)
    try:
        app.owner_log.repository=reopened
        assert app.owner_log.page('player1',{})==saved
    finally:reopened.close()


@pytest.mark.parametrize('args',[{'owner':'player2'},{'limit':True},{'before':0},{'limit':51}])
def test_read_rejects_owner_override_and_invalid_page(application,args):
    install(application)
    with pytest.raises(AiError,match='INPUT_INVALID'):application.owner_log.page('player1',args)


@pytest.mark.parametrize('change',['egress','deleted','owner','policy','identity','disabled'])
def test_inflight_permission_change_cannot_append(application,change):
    app=application;install(app);gen,request=prepared(app)
    if change in ('deleted','owner'):
        # Controlled invalid-session fixture, not a production persistence bypass.
        app.repository.store.commit(app.repository.store.generation,{**app.repository.state(),'settings':{**app.repository.state()['settings'], 'sessions':{k:{**v,**({'deleted':True} if change=='deleted' else {'owner':'player2'})} for k,v in app.repository.state()['settings']['sessions'].items()}}})
    elif change=='policy':committed(command(app,'ai.access.update',{'revision':app.repository.state()['settings']['accessPolicy']['revision'],'allowPlayerChat':False,'autoApproveBatches':False}))
    else:
        room=app.host.state()
        if change=='egress':room['aiControl']['settings']['externalSources']['private']=False
        elif change=='disabled':room['aiControl']['settings']['enabled']=False
        else:room['members']['player1']['authorizationEpoch']+=1
        app.host.commit(room)
    with pytest.raises(Exception):app.owner_log.execute(gen,request,'room_append_action_log',{'text':'不得写入'})
    assert app.repository.state()['settings'].get('ownerLog',{})=={}


def test_http_owner_read_requires_auth_csrf_and_scopes_to_login(application):
    app=application;install(app);gen,req=prepared(app);app.owner_log.execute(gen,req,'room_append_action_log',{'text':'only player1'})
    async def noop():pass
    runtime=SimpleNamespace(application=app,start=noop,close=noop)
    with TestClient(create_app(app.host,8765,ai_runtime=runtime),base_url='http://127.0.0.1:8765') as client:
        path='/api/v1/ai/data/owner_log';origin={'Origin':'http://127.0.0.1:8765'}
        assert client.post(path,json={}).status_code!=200
        login=client.post('/api/v1/login',json={'loginName':'player1','password':'test-password'},headers=origin)
        headers={**origin,'X-CSRF-Token':login.json()['csrf']}
        assert client.post(path,json={},headers=origin).status_code!=200
        data=client.post(path,json={},headers=headers);assert data.status_code==200,data.text
        assert data.json()['items'][0]['text']=='only player1'
        assert client.post(path,json={'owner':'player2'},headers=headers).status_code!=200


def test_model_reads_and_appends_once_without_touching_host(application):
    app=application;install(app);captured=[]
    async def callback(count,messages,tools):
        captured.append(copy.deepcopy(messages))
        assert {'room_read_action_log','room_append_action_log'} <= {t['function']['name'] for t in tools}
        if count==1:return tool_call('room_read_action_log',{'kind':'notes'})
        if count in (2,3):return tool_call('room_append_action_log',{'text':'AI 提醒：下次先核对自己的行动记录。'})
        return completion({'kind':'known','evidence':[],'next':'none'})
    async def run():
        app.coordinator.provider_factory=lambda _:Fake(callback);await app.coordinator.start()
        try:
            s=session(app,'player1');before=copy.deepcopy(app.host.state()['entities'])
            r=submit(app,s,who='player1');task=await wait_task(app.coordinator,r['taskId'])
            assert task['status']=='review_ready',task
            rows=app.owner_log.page('player1',{})['items'];assert len(rows)==1
            assert app.host.state()['entities']==before
            assert any('"deduplicated":true' in m['content'] for group in captured for m in group if m['role']=='tool')
        finally:await app.coordinator.close()
    asyncio.run(run())


def test_store_failure_retry_concurrent_duplicate_and_history_immutable(application,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    app=application;install(app);gen,request=prepared(app)
    original=app.repository.store.commit
    def fail(*a,**kw):raise OSError('synthetic failure')
    monkeypatch.setattr(app.repository.store,'commit',fail)
    with pytest.raises(OSError):app.owner_log.execute(gen,request,'room_append_action_log',{'text':'一次'})
    assert not app.owner_log.page('player1',{})['items']
    monkeypatch.setattr(app.repository.store,'commit',original)
    with ThreadPoolExecutor(max_workers=4) as pool:
        values=list(pool.map(lambda _:app.owner_log.execute(gen,request,'room_append_action_log',{'text':'一次'}),range(4)))
    assert sum(not v['deduplicated'] for v in values)==1
    with pytest.raises(AiError,match='OWNER_LOG_APPEND_ONLY'):
        app.repository.update(lambda s:s['settings'].pop('ownerLog'))
    with pytest.raises(AiError,match='OWNER_LOG_APPEND_ONLY'):
        with app.repository.transaction():app.repository.update(lambda s:s['settings'].pop('ownerLog'))
    assert len(app.owner_log.page('player1',{})['items'])==1


def adapter_rows():
    def row(key,owner):return {'sourceId':'fixture','kind':'event','id':key,'revision':'1','label':'实际检定',
        'data':{'ownerAccountId':owner,'event':{'time':10,'title':'实际检定','result':{'target':12,'rolled':8}}},'visibility':'private'}
    return [row('own','player1'),row('foreign','player2'),row('legacy',None)]


def test_exact_owner_events_render_and_revoke_without_knowledge_import(application):
    app=application;install(app);rows=adapter_rows()
    app.host.ai_data_adapter=SimpleNamespace(kinds=['event'],read=lambda *_:copy.deepcopy(rows))
    gen,req=prepared(app);pool={}
    page=app.owner_log.execute(gen,req,'room_read_action_log',{},pool)
    assert len(page['items'])==1 and page['items'][0]['data']['ownerAccountId']=='player1'
    from onlinecoc_ai.known_answers import render
    output=render({'evidence':[page['items'][0]['evidenceId']],'next':'none'},pool)
    assert '本人行动日志' in output['text'] and '12' in output['text']
    assert '[[knowledge:' not in output['text']
    rows[0]['data']['ownerAccountId']='player2'
    with pytest.raises(AiError,match='SOURCE_STALE'):gen.guard()


def test_strict_model_event_evidence_and_note_receipt_are_displayed(application):
    app=application;install(app);rows=adapter_rows()
    app.host.ai_data_adapter=SimpleNamespace(kinds=['event'],read=lambda *_:copy.deepcopy(rows))
    async def callback(count,messages,tools):
        assert 'player2' not in str(messages) and 'legacy' not in str(messages)
        if count==1:return tool_call('room_read_action_log',{})
        if count==2:return tool_call('room_append_action_log',{'text':'AI 提醒：检定已记录，阈值为 12。'})
        evidence=[]
        for m in messages:
            if m['role']=='tool':
                value=json.loads(m['content']);evidence += [x['evidenceId'] for x in value.get('items',[])+value.get('evidence',[]) if 'evidenceId' in x]
        return completion({'kind':'known','evidence':evidence,'next':'none'})
    async def run():
        app.coordinator.provider_factory=lambda _:Fake(callback);await app.coordinator.start()
        try:
            s=session(app,'player1');r=submit(app,s,who='player1');task=await wait_task(app.coordinator,r['taskId'])
            assert task['status']=='review_ready',task
            response=app.sessions.get('player1',s['sessionId'])['items'][0]['response']
            assert '本人行动日志' in response and 'AI 补记（不是执行回执）' in response
        finally:await app.coordinator.close()
    asyncio.run(run())


def test_client_uuid_without_random_uuid_in_actual_edge():
    from pathlib import Path
    from playwright.sync_api import sync_playwright
    script=(Path(__file__).parents[1]/'web/components/client.js').read_text(encoding='utf-8')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        try:
            page=browser.new_page()
            result=page.evaluate('''async source=>{
                Object.defineProperty(crypto,'randomUUID',{value:undefined,configurable:true});
                const module=await import(URL.createObjectURL(new Blob([source],{type:'text/javascript'})));
                const calls=[];const client=new module.AiClient({request:async(path,options)=>{calls.push({path,options});return {status:'committed'};}});
                client.connected=true;client.view={authorityEpoch:'test'};
                await client.aiCommand('ai.session.create',{title:'HTTP LAN'});
                const ids=Array.from({length:1000},()=>module.requestId());
                return {unique:new Set(ids).size,valid:ids.every(x=>/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(x)),sent:!!calls[0].options.body.requestId,missing:crypto.randomUUID===undefined};
            }''',script)
            assert result=={'unique':1000,'valid':True,'sent':True,'missing':True}
        finally:browser.close()


def test_event_pages_are_frozen_and_legacy_or_foreign_rows_never_leak(application):
    app=application;install(app);rows=adapter_rows()
    for i in range(3):rows.append({**copy.deepcopy(rows[0]),'id':'extra-'+str(i),'data':{'ownerAccountId':'player1','recordedAt':20+i,'text':'本人'+str(i)}})
    app.host.ai_data_adapter=SimpleNamespace(kinds=['event'],read=lambda *_:copy.deepcopy(rows))
    gen,req=prepared(app)
    page=app.owner_log.execute(gen,req,'room_read_action_log',{'limit':2})
    assert [i['data'].get('text') for i in page['items']]==['本人2','本人1']
    rows.append({**copy.deepcopy(rows[-1]),'id':'later','data':{'ownerAccountId':'player1','recordedAt':100,'text':'发送后新增'}})
    next_page=app.owner_log.execute(gen,req,'room_read_action_log',{'limit':2,'before':page['nextBefore']})
    assert len(next_page['items'])==2 and next_page['nextBefore'] is None
    assert '发送后新增' not in str(next_page)


def test_committed_but_lost_receipt_retry_and_cancel_before_write(application,monkeypatch):
    app=application;install(app);gen,req=prepared(app)
    original=app.repository.store.commit
    def fail_after(*a,**kw):original(*a,**kw);raise OSError('receipt lost after durable commit')
    monkeypatch.setattr(app.repository.store,'commit',fail_after)
    with pytest.raises(OSError):app.owner_log.execute(gen,req,'room_append_action_log',{'text':'已持久化'})
    monkeypatch.setattr(app.repository.store,'commit',original)
    retry=app.owner_log.execute(gen,req,'room_append_action_log',{'text':'已持久化'})
    assert retry['deduplicated'] and len(app.owner_log.page('player1',{})['items'])==1
    gen2,req2=prepared(app)
    app.repository.update(lambda s:s['requests'][req2['requestId']].update(status='cancelled'))
    with pytest.raises(AiError,match='REQUEST_CANCELLED'):app.owner_log.execute(gen2,req2,'room_append_action_log',{'text':'取消后不写'})
    assert len(app.owner_log.page('player1',{})['items'])==1
