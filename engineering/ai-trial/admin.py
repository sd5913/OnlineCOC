"""Local-only trial administration. Use the same OS account/database as the service."""
import argparse
import json
import os
from decimal import Decimal
from pathlib import Path

from ledger import Ledger, PROJECT_LIMIT, fingerprint

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",default="/var/lib/onlinecoc-ai-trial/trial.sqlite3")
    sub=p.add_subparsers(dest="op",required=True)
    add=sub.add_parser("issue")
    add.add_argument("--yuan",type=Decimal,required=True)
    add.add_argument("--days",type=int,default=7)
    add.add_argument("--out",type=Path,required=True)
    revoke=sub.add_parser("revoke")
    revoke.add_argument("id",help="code fingerprint from report")
    sub.add_parser("report")
    args=p.parse_args()
    ledger=Ledger(args.db)
    if args.op=="issue":
        with os.fdopen(os.open(args.out,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"w") as f:
            code=ledger.issue(int(args.yuan*1000000),args.days)
            f.write(code+"\n")
        print("Issued",fingerprint(code))
    elif args.op=="revoke":
        with ledger.tx() as db:
            if db.execute("UPDATE codes SET active=0 WHERE id=?",(args.id,)).rowcount!=1:p.error("unknown code")
    else:
        with ledger.tx() as db:
            rows=db.execute("""SELECT codes.id,cap,active,expires,state,count(calls.id) AS requests,
                coalesce(sum(cost),0) AS micro_cny,sum(input) AS input_tokens,sum(output) AS output_tokens,
                sum(hit) AS cached_input_tokens FROM codes LEFT JOIN calls ON calls.code=codes.id GROUP BY codes.id,state""")
            print(json.dumps({"project_cap_micro_cny":PROJECT_LIMIT,"usage":[dict(r) for r in rows]}))
