import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import uuid

import httpx

from ledger import Denied, Ledger, PROJECT_LIMIT, RESERVE, fingerprint
from server import create_app, MODEL
from ledger import PUBLIC_CLIENT, TRIAL_END
from unittest.mock import patch


class TrialTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        clock = patch("ledger.time.time", return_value=TRIAL_END - 86400)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ledger=Ledger(Path(tmp.name)/"usage.db")

    async def test_public_campaign_cutoffs_reject_before_upstream(self):
        def unexpected(request):
            self.fail("Closed campaign contacted upstream")
        app = create_app(self.ledger, "fixture", httpx.MockTransport(unexpected))
        key = fingerprint(PUBLIC_CLIENT)
        headers = {"Authorization": "Bearer " + PUBLIC_CLIENT, "Idempotency-Key": str(uuid.uuid4())}
        body = {"model": MODEL, "messages": [{"role": "user", "content": "test"}], "max_tokens": 32}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://local") as client:
            self.assertTrue((await client.post("/v1/quota", headers=headers)).json()["available"])
            for deadline in [True, False]:
                if deadline:
                    self.clock.return_value = TRIAL_END
                else:
                    self.clock.return_value = TRIAL_END - 1
                    self.ledger.begin(key, "seed", "body")
                    with self.ledger.tx() as db:
                        db.execute("UPDATE calls SET cost=?, state='completed'", (PROJECT_LIMIT,))
                self.assertEqual((await client.get("/v1/status")).json(), {"available": False})
                self.assertEqual((await client.post("/v1/quota", headers=headers)).json(), {"available": False})
                self.assertEqual((await client.post("/v1/chat/completions", headers=headers, json=body)).status_code, 402)
                self.assertFalse(Ledger(self.ledger.path).service_available())

    def test_parallel_last_project_reservation_and_restart(self):
        keys=[fingerprint(self.ledger.issue(PROJECT_LIMIT,7)) for _ in range(8)]
        self.ledger.begin(keys[0],"seed","seed")
        with self.ledger.tx() as db:
            db.execute("UPDATE calls SET cost=?, state='completed'",(PROJECT_LIMIT-RESERVE,))
        def try_call(key):
            try:self.ledger.begin(key,"edge","abc")
            except Denied:return False
            return True
        with ThreadPoolExecutor(8) as pool:self.assertEqual(sum(pool.map(try_call,keys)),1)
        self.ledger.clean(restart=True)
        self.assertFalse(any(self.ledger.available(k) for k in keys))
        with self.ledger.tx() as db:self.assertEqual(db.execute("SELECT sum(cost) FROM calls").fetchone()[0],PROJECT_LIMIT)

    async def test_duplicate_quota_status_and_settlement(self):
        count=0
        async def completion(request):
            nonlocal count
            count+=1
            await asyncio.sleep(.06)
            return httpx.Response(200,json={"choices":[{"message":{"content":"{}"}}],
                "usage":{"prompt_tokens":100,"prompt_cache_hit_tokens":50,"completion_tokens":10}})
        app=create_app(self.ledger,"local-fixture",httpx.MockTransport(completion))
        code=self.ledger.issue(RESERVE,1)
        headers={"Authorization":"Bearer "+code,"Idempotency-Key":str(uuid.uuid4())}
        body={"model":MODEL,"messages":[{"role":"user","content":"hello"}],"max_tokens":64}
        async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://local") as client:
            self.assertEqual((await client.get("/v1/status")).json(),{"available":True})
            self.assertEqual((await client.post("/v1/quota")).json(),{"available":False})
            send=lambda:client.post("/v1/chat/completions",headers=headers,json=body)
            results=await asyncio.gather(send(),send())
            self.assertEqual(sorted(r.status_code for r in results),[200,409])
            self.assertEqual((await send()).status_code,200)
            self.assertEqual((await client.post("/v1/quota",headers=headers)).json(),{"available":False})
            headers["Idempotency-Key"]=str(uuid.uuid4())
            self.assertEqual((await send()).status_code,402)
            self.assertEqual(count,1)
            with self.ledger.tx() as db:self.assertEqual(db.execute("SELECT cost FROM calls").fetchone()[0],182)

    async def test_lost_response_cannot_be_charged_twice(self):
        def lost(request):raise httpx.ReadTimeout("lost")
        app=create_app(self.ledger,"fixture",httpx.MockTransport(lost))
        code=self.ledger.issue(RESERVE,1)
        headers={"Authorization":"Bearer "+code,"Idempotency-Key":str(uuid.uuid4())}
        body={"model":MODEL,"messages":[{"role":"user","content":"hello"}],"max_tokens":8}
        async with app.router.lifespan_context(app),httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://local") as client:
            for expected in [502,409]:
                res=await client.post("/v1/chat/completions",headers=headers,json=body)
                self.assertEqual(res.status_code,expected)
            self.assertFalse(self.ledger.available(fingerprint(code)))
