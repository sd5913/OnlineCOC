"""SQLite ledger for the single-worker OnlineCOC trial service. Amounts are micro-CNY."""
import hashlib
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime

PROJECT_LIMIT = 30_000_000
# Fixed campaign deadline. Service restarts and client installs never extend it.
TRIAL_END = int(datetime.fromisoformat("2027-02-03T00:00:00+08:00").timestamp())
PUBLIC_CLIENT = "onlinecoc-public-win64-preview"  # Public identifier, not a secret.
OUTPUT_LIMIT = 8192
# Full documented model context at peak cache-miss price plus maximum completion.
# This conservative bound also covers server-side tool serialization overhead.
RESERVE = 1_048_576 * 2 + OUTPUT_LIMIT * 8
REPLAY_SECONDS = 600


class Denied(Exception):
    def __init__(self, status):
        self.status = status


def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Ledger:
    def __init__(self, path):
        self.path = path
        with self.tx() as db:
            db.execute("CREATE TABLE IF NOT EXISTS codes (id TEXT PRIMARY KEY, cap INTEGER NOT NULL, expires INTEGER NOT NULL, active INTEGER NOT NULL)")
            db.execute("""CREATE TABLE IF NOT EXISTS calls (
                code TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL,
                cost INTEGER NOT NULL, input INTEGER, output INTEGER, hit INTEGER, updated INTEGER NOT NULL,
                reply TEXT, PRIMARY KEY(code,id))""")

            db.execute("INSERT OR IGNORE INTO codes VALUES (?,?,?,1)",
                       (fingerprint(PUBLIC_CLIENT), PROJECT_LIMIT, TRIAL_END))

    def service_available(self):
        with self.tx() as db:
            used = db.execute("SELECT coalesce(sum(cost),0) FROM calls").fetchone()[0]
            return time.time() < TRIAL_END and used + RESERVE <= PROJECT_LIMIT

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def issue(self, cap, days):
        if not RESERVE <= cap <= PROJECT_LIMIT or not 1 <= days <= 365:
            raise ValueError("cap or duration outside supported range")
        code = secrets.token_urlsafe(32)
        with self.tx() as db:
            db.execute("INSERT INTO codes VALUES (?,?,?,1)", (fingerprint(code),cap,int(time.time())+86400*days))
        return code

    def eligible(self, db, key):
        if time.time() >= TRIAL_END:
            return None
        return db.execute("SELECT cap FROM codes WHERE id=? AND active=1 AND expires>?",(key,int(time.time()))).fetchone()

    def room(self, db, key, cap):
        row=db.execute("""SELECT coalesce(sum(cost),0),coalesce(sum(CASE WHEN code=? THEN cost ELSE 0 END),0),
            count(CASE WHEN code=? AND state='pending' THEN 1 END) FROM calls""",(key,key)).fetchone()
        return row[0]+RESERVE <= PROJECT_LIMIT and row[1]+RESERVE <= cap and row[2] < (4 if key == fingerprint(PUBLIC_CLIENT) else 1)

    def available(self, key):
        with self.tx() as db:
            row=self.eligible(db,key)
            return bool(row and self.room(db,key,row['cap']))

    def begin(self,key,identifier,digest):
        with self.tx() as db:
            row=self.eligible(db,key)
            if time.time() >= TRIAL_END: raise Denied(402)
            if not row: raise Denied(403)
            old=db.execute("SELECT * FROM calls WHERE code=? AND id=?",(key,identifier)).fetchone()
            if old:
                if old['body']!=digest or not old['reply'] or old['updated']+REPLAY_SECONDS<int(time.time()):
                    raise Denied(409)
                return json.loads(old['reply'])
            if not self.room(db,key,row['cap']):raise Denied(402)
            db.execute("INSERT INTO calls(code,id,body,state,cost,updated) VALUES (?,?,?,'pending',?,?)",
                       (key,identifier,digest,RESERVE,int(time.time())))
            return None

    def finish(self,key,identifier,state,cost,usage=(None,None,None),reply=None):
        with self.tx() as db:
            cur=db.execute("""UPDATE calls SET state=?,cost=?,input=?,output=?,hit=?,updated=?,reply=?
                WHERE code=? AND id=? AND state='pending'""",
                (state,cost,*usage,int(time.time()),json.dumps(reply,ensure_ascii=False) if reply else None,key,identifier))
            if cur.rowcount!=1:raise RuntimeError("invalid ledger transition")

    def clean(self,restart=False):
        with self.tx() as db:
            db.execute("UPDATE calls SET reply=NULL WHERE reply IS NOT NULL AND updated<?",(int(time.time())-REPLAY_SECONDS,))
            if restart:db.execute("UPDATE calls SET state='uncertain' WHERE state='pending'")
