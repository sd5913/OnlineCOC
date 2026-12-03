"""Host-side trial connection. Only the host's trial code crosses this boundary."""
import ipaddress
import json
import os
import ssl
import uuid
from urllib.parse import urlsplit

import httpx

from .contracts import digest
from .errors import require
from .profiles import AI_ROOT, credential
from .providers.compatible import CompatibleProvider
from .providers.transport import VerifiedTransport
from .vault import default_path

ID = "onlinecoc-trial"
REFERENCE = "env:ONLINECOC_TRIAL_CODE"
PROFILE_URL = "https://trial.onlinecoc.invalid/v1"  # Resolved locally from the host connection settings.


def connection():
    # Reuse the documented public network endpoint/CA, never its publishing token.
    url=os.getenv("ONLINECOC_TRIAL_URL")
    ca=os.getenv("ONLINECOC_TRIAL_CA")
    if not url:
        source=default_path().parent/"trial"/"connection.json"
        if not source.is_file():
            source=AI_ROOT.parent/"network-p2p/local/client-config.json"
        require(source.exists(),"TRIAL_ENDPOINT_MISSING")
        cfg=json.loads(source.read_text(encoding="utf-8-sig"))
        url=cfg["directory"].rstrip("/")+"/ai-trial/v1"
        if not ca and cfg.get("caFile"):
            ca=str(source.parent/cfg["caFile"])
    parts=urlsplit(url)
    require(parts.scheme=="https" and parts.hostname and not parts.username and
            not parts.password and not parts.query and not parts.fragment,"ENDPOINT_INVALID")
    return url.rstrip("/"),ssl.create_default_context(cafile=ca)


def transport(url,ctx):
    # Only a literal loopback address explicitly selected by the host can use the local test relay.
    try:
        loopback=ipaddress.ip_address(urlsplit(url).hostname).is_loopback
    except ValueError:
        loopback=False
    return VerifiedTransport(loopback,verify=ctx)


def profile():
    value=json.loads((AI_ROOT/"examples/ai-providers.json").read_text())["profiles"][0]
    value.update(profileId=ID,credentialRef=REFERENCE,model="deepseek-flash",adapter="compatible-chat",
                 baseUrl=PROFILE_URL,enabled=True,allowPrivateEndpoint=False)
    value.pop("versionInfo",None)
    value["request"]["maxOutputTokens"]=8192
    return value


class TrialProvider(CompatibleProvider):
    def __init__(self,value,**kwargs):
        url,ctx=connection()
        require(value["baseUrl"] in (PROFILE_URL,url) and value["credentialRef"]==REFERENCE and not value["allowPrivateEndpoint"],"TRIAL_PROFILE_INVALID")
        if "transport" not in kwargs:kwargs["transport"]=transport(url,ctx)
        super().__init__({**value,"baseUrl":url},**kwargs)
        self.operation_id=str(uuid.uuid4())

    def headers(self,key,raw):
        identifier=uuid.uuid5(uuid.NAMESPACE_URL,self.operation_id+":"+digest(raw.decode()))
        return {**super().headers(key,raw),"Idempotency-Key":str(identifier)}


async def availability(vault):
    flags={"serverAvailable":False,"quotaAvailable":False}
    try:
        url,ctx=connection()
        async with httpx.AsyncClient(transport=transport(url,ctx),trust_env=False,timeout=5) as client:
            res=await client.get(url+"/status")
            flags["serverAvailable"]=res.is_success and res.json().get("available") is True
            if flags["serverAvailable"]:
                code=credential({"credentialRef":REFERENCE},vault=vault)
                res=await client.post(url+"/quota",headers={"Authorization":"Bearer "+code})
                flags["quotaAvailable"]=res.is_success and res.json().get("available") is True
    except (ValueError,KeyError,OSError,httpx.HTTPError,RuntimeError):
        pass
    return flags
