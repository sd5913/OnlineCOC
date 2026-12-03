"""Run explicitly with the development runtime to verify playing after trial quota exhaustion."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import httpx
import uvicorn

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'rulepacks/stumpsville/tests'),str(ROOT/'engineering/ai/src'),str(ROOT/'engineering/backend/src')]
from harness import running,provision
from verify_integrations import ai,result
from launch import free_port
from onlinecoc_ai import trial
from ledger import Ledger,RESERVE,fingerprint
from server import create_app


def main():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        openssl=shutil.which("openssl") or str(Path(os.environ.get("ProgramFiles",""))/"Git/usr/bin/openssl.exe")
        subprocess.run([openssl,'req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(d/'key'),
            '-out',str(d/'cert'),'-days','1','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1'],
            check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        ledger=Ledger(d/'ledger.db')
        code=ledger.issue(RESERVE,1)
        port=free_port()
        os.environ.update(ONLINECOC_TRIAL_URL=f'https://127.0.0.1:{port}/v1',ONLINECOC_TRIAL_CA=str(d/'cert'),ONLINECOC_TRIAL_CODE=code)
        profile=trial.profile()
        path=d/'profiles.json'
        path.write_text(json.dumps({'schemaVersion':1,'profiles':[profile]}))
        calls=[]
        def upstream(req):
            calls.append(1)
            return httpx.Response(200,json={'model':'deepseek-flash','choices':[{'finish_reason':'stop','message':{
                'role':'assistant','content':json.dumps({'kind':'plan','text':'The trail leads to the courtyard.'})}}],
                'usage':{'prompt_tokens':80,'completion_tokens':16,'total_tokens':96}})
        server=uvicorn.Server(uvicorn.Config(create_app(ledger,'dummy',httpx.MockTransport(upstream)),host='127.0.0.1',
            port=port,ssl_keyfile=str(d/'key'),ssl_certfile=str(d/'cert'),log_level='error'))
        thread=threading.Thread(target=server.run,daemon=True);thread.start()
        try:
            with running('trial-play',data=d/'game',ai_config=path,no_browser=True) as (runtime,password):
                kp,pl,_=provision(runtime,password)
                result(ai(kp,'ai.settings.update',{'enabled':True,'profileId':trial.ID,
                    'externalSources':{'public':True,'kp':True,'private':True},'auto':{'enabled':False,'channelIds':[],'prefix':'!ai '}}))
                session=result(ai(kp,'ai.session.create',{'title':'test'}))
                for text in ('Where is the trail?','What next?'):
                    result(ai(kp,'ai.session.submit',{'sessionId':session['sessionId'],'text':text}))
                    task=next(x for x in kp.request('/api/v1/ai/tasks')['items'] if x['text']==text)
                    if task['status']=='received':result(ai(kp,'ai.request.dispatch',{'requestId':task['requestId']}))
                    for _ in range(150):
                        task=next(x for x in kp.request('/api/v1/ai/tasks')['items'] if x['requestId']==task['requestId'])
                        if task['status'] not in ('received','queued','generating','validating'):break
                        time.sleep(.2)
                    print('room AI:',task['status'],task.get('error'),len(calls),flush=True)
                    assert task['status']==('review_ready' if text.startswith('Where') else 'failed'),task.get('errorCode')
                assert task.get('error')=='PROVIDER_BALANCE_INSUFFICIENT' and calls==[1] and not ledger.available(fingerprint(code))
                check=pl.action('check',{'attribute':'dex','mode':'normal'})
                pl.action('note',{'text':'The game continues.'})
                assert isinstance(check['rolled'],int) and pl.state()['note']=='The game continues.'
                print('PASS trial quota exhausted; room check and saved note confirmed')
        finally:
            server.should_exit=True;thread.join(10)


if __name__=='__main__':main()
