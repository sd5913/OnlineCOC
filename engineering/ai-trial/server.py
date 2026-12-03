"""ASGI entry point for the dedicated trial relay. No room or game authority."""
import asyncio
from contextlib import asynccontextmanager
import hashlib
import json
import os
from pathlib import Path
import uuid

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ledger import Denied, Ledger, OUTPUT_LIMIT, RESERVE, fingerprint

MODEL = "deepseek-flash"
MAX_BODY = 512 * 1024


def create_app(ledger, secret, transport=None):
    @asynccontextmanager
    async def lifespan(app):
        ledger.clean(restart=True)
        async def tidy():
            while True:
                await asyncio.sleep(60)
                ledger.clean()
        job = asyncio.create_task(tidy())
        try:
            yield
        finally:
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)
            await upstream.aclose()

    upstream = httpx.AsyncClient(transport=transport, timeout=80, trust_env=False, follow_redirects=False)
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def key(request):
        auth=request.headers.get("Authorization","")
        if not auth.startswith("Bearer ") or not 20 < len(auth) < 160:
            raise Denied(403)
        return fingerprint(auth[7:])

    @app.exception_handler(Denied)
    async def denied(request, exc):
        return JSONResponse({"available":False},status_code=exc.status,headers={"Cache-Control":"no-store"})

    @app.get("/v1/status")
    def status():
        with ledger.tx() as db:
            db.execute("SELECT 1 FROM codes LIMIT 1").fetchone()
        return {"available":bool(secret)}

    @app.post("/v1/quota")
    def quota(request:Request):
        try:
            available=ledger.available(key(request))
        except Denied:
            available=False
        return {"available":available}

    @app.post("/v1/chat/completions")
    async def chat(request:Request):
        code=key(request)
        chunks=bytearray()
        async for chunk in request.stream():
            if len(chunks)+len(chunk)>MAX_BODY:raise Denied(413)
            chunks.extend(chunk)
        try:
            identifier=str(uuid.UUID(request.headers.get("Idempotency-Key","")))
            body=json.loads(chunks)
            valid=(isinstance(body,dict) and body.get("model")==MODEL and
                   set(body)<= {"model","messages","tools","thinking","max_tokens","response_format","stream"} and
                   body.get("stream",False) is False and type(body.get("max_tokens")) is int and
                   1<=body["max_tokens"]<=OUTPUT_LIMIT and isinstance(body.get("messages"),list) and
                   0<len(body["messages"])<=2048 and
                   all(isinstance(m,dict) and m.get("role") in ("system","user","assistant","tool") and
                       isinstance(m.get("content",""),(str,type(None))) and
                       set(m)<= {"role","content","tool_calls","tool_call_id","name"} for m in body["messages"]) and
                   isinstance(body.get("tools",[]),list) and all(isinstance(t,dict) and t.get("type")=="function" for t in body.get("tools",[])))
            if not valid:raise Denied(400)
            body["thinking"]={"type":"disabled"}
            digest=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        except (ValueError,UnicodeError,RecursionError,TypeError):
            raise Denied(400) from None
        cached=ledger.begin(code,identifier,digest)
        if cached is not None:return cached
        # Once dispatched, uncertainty is charged at the reserved ceiling. No automatic upstream retries.
        try:
            async with asyncio.timeout(90):
                response=await upstream.post("https://api.deepseek.com/chat/completions",
                    headers={"Authorization":"Bearer "+secret},json=body)
            if response.status_code in (400,401,402,403,422,429):
                ledger.finish(code,identifier,"rejected",0)
                raise Denied(502 if response.status_code in (401,403) else response.status_code)
            response.raise_for_status()
            result=response.json()
            usage=result["usage"]
            inp,out,hit=usage["prompt_tokens"],usage["completion_tokens"],usage.get("prompt_cache_hit_tokens",0)
            if not all(type(x) is int and x>=0 for x in (inp,out,hit)) or hit>inp or inp>1048576 or out>body["max_tokens"]:
                raise ValueError("invalid usage")
            cost=(200*(inp-hit)+4*hit+800*out+99)//100
            if not isinstance(result.get("choices"),list) or not result["choices"]:
                raise ValueError("missing choices")
        except Denied:
            raise
        except (httpx.HTTPError,TimeoutError,KeyError,ValueError,TypeError):
            ledger.finish(code,identifier,"uncertain",RESERVE)
            raise Denied(502) from None
        ledger.finish(code,identifier,"completed",cost,(inp,out,hit),result)
        return result

    return app


def production():
    credentials=Path(os.environ["CREDENTIALS_DIRECTORY"])
    secret=(credentials/"deepseek").read_text().strip()
    if not secret:raise RuntimeError("missing server credential")
    return create_app(Ledger(os.path.join(os.environ["STATE_DIRECTORY"],"trial.sqlite3")),secret)
