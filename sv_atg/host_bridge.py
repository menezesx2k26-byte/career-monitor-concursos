"""Integrity-protected snapshots for a private shadow host, not a production adapter."""
import argparse, base64, binascii, gzip, hashlib, io, json, os, re
from datetime import datetime
from pathlib import Path
from .ledger import load_ledger, review_progress
MAX_STATE=4*1024*1024
def canonical(d):
    return json.dumps(d,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def validate(d):
    if not isinstance(d,dict) or d.get("schema")!=1 or type(d.get("revision")) is not int or d["revision"]<0 or not isinstance(d.get("documents"),dict) or not isinstance(d.get("outbox"),dict) or set(d.get("checkpoints",{}))!={"publication","extraction","review"}:
        raise ValueError("invalid ledger schema")
    for url, document in d["documents"].items():
        for sha, version in document.get("versions", {}).items():
            if "review_progress" in version:
                review_progress(d, url, sha)
def pack(d):
    validate(d)
    raw=canonical(d)
    if len(raw)>MAX_STATE:raise ValueError("state too large")
    return {"format":"sv-atg-shadow-v1","mode":"shadow","revision":d["revision"],"sha256":hashlib.sha256(raw).hexdigest(),"gzip_b64":base64.b64encode(gzip.compress(raw,mtime=0)).decode("ascii")}
def unpack(e):
    try:
        if e.get("format")!="sv-atg-shadow-v1" or e.get("mode")!="shadow":raise ValueError("invalid envelope")
        b=e["gzip_b64"]
        if len(b)>2*MAX_STATE:raise ValueError("compressed input too large")
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(b,validate=True))) as f:raw=f.read(MAX_STATE+1)
        if len(raw)>MAX_STATE or hashlib.sha256(raw).hexdigest()!=e["sha256"]:raise ValueError("integrity mismatch")
        d=json.loads(raw);validate(d)
        if d["revision"]!=e["revision"] or canonical(d)!=raw:raise ValueError("revision or canonical form mismatch")
        return d
    except (KeyError,TypeError,AttributeError,OSError,EOFError,binascii.Error) as exc:raise ValueError("invalid snapshot") from exc
def restore(e,path):
    d=unpack(e);path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    # O_EXCL protects an existing ledger; partial writes fail closed and must not be used.
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:f.write(canonical(d));f.flush();os.fsync(f.fileno())
    return d
def receipt_sequence(rows,task_id,code_sha):
    """Validate shape only. Host must independently prove scheduler IDs and storage CAS."""
    if len(rows)!=3 or not re.fullmatch(r"[0-9a-f]{40}",code_sha):return False
    times=[];revs=[];ids=set();runs=set()
    try:
        for r in rows:
            if not isinstance(r,dict) or r.get("task_id")!=task_id or r.get("code_sha")!=code_sha or r.get("trigger")!="scheduled" or r.get("dry_run") is not True or r.get("persistence")!="SAVED" or r.get("durable_readback") is not True or r.get("coverage") not in ("PARTIAL","DEGRADED","VERIFIED_RECENT") or r.get("production_sends")!=0 or r.get("cost_additional")!=0 or type(r.get("source_attempts")) is not int or r["source_attempts"]<1 or type(r.get("store_revision")) is not int or r["store_revision"]<1 or not re.fullmatch(r"[0-9a-f]{64}",r.get("state_sha256","")) or not r.get("scheduled_run_id") or not r.get("run_id"):return False
            ids.add(r["scheduled_run_id"]);runs.add(r["run_id"]);times.append(datetime.fromisoformat(r["scheduled_for"]));revs.append(r["store_revision"])
        return len(ids)==len(runs)==3 and all(t.tzinfo is not None for t in times) and all((b-a).total_seconds()==3600 for a,b in zip(times,times[1:])) and all(b==a+1 for a,b in zip(revs,revs[1:]))
    except (KeyError,TypeError,ValueError):return False
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["pack","restore"]);p.add_argument("path",type=Path);p.add_argument("--envelope",type=Path)
    a=p.parse_args()
    if a.action=="pack":
        if not a.path.is_file():raise SystemExit("missing ledger")
        print(json.dumps(pack(load_ledger(a.path)),separators=(",",":")))
    else:
        if not a.envelope:raise SystemExit("--envelope required")
        print(json.dumps({"restored_revision":restore(json.loads(a.envelope.read_text()),a.path)["revision"]}))
if __name__=="__main__":main()
