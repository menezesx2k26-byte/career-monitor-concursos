"""Private state. Discovery is not evidence of review."""
import json, os, tempfile, re
from pathlib import Path

def new_ledger():
    return {"schema":1,"revision":0,"documents":{},"checkpoints":dict.fromkeys(("publication","extraction","review")),"outbox":{},"rank":{}}

def load_ledger(path: Path) -> dict:
    path=Path(path)
    if not path.exists():return new_ledger()
    d=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(d,dict) or d.get("schema")!=1 or not isinstance(d.get("documents"),dict) or not isinstance(d.get("revision"),int) or set(d.get("checkpoints",{}))!={"publication","extraction","review"}:
        raise ValueError("invalid ledger")
    return d

def save_ledger(path: Path, ledger: dict) -> None:
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    lock=path.with_name(path.name+".lock")
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as exc:raise RuntimeError("ledger locked") from exc
    tmp=None
    try:
        current=load_ledger(path)
        if current["revision"]!=ledger["revision"]:raise RuntimeError("stale ledger writer")
        updated={**ledger,"revision":ledger["revision"]+1}
        fd2,tmp=tempfile.mkstemp(dir=path.parent,prefix=".sv-")
        with os.fdopen(fd2,"w",encoding="utf-8") as f:
            json.dump(updated,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path);tmp=None
        ledger["revision"]=updated["revision"]
    finally:
        if tmp:os.unlink(tmp)
        os.close(fd);lock.unlink()

def migrate_legacy(old: dict, evidence: list[dict]) -> dict:
    d=new_ledger()
    for url in old.get("document_urls",[]):
        d["documents"][url]={"status":"DISCOVERED","versions":{}}
    # Historical claims are retained separately, not certified automatically.
    d["reported_evidence"]=evidence
    return d

def _number(edition):
    return int(re.match(r"^\d+",str(edition)).group())

def advance_checkpoint(ledger: dict, kind: str, edition: str) -> bool:
    previous=ledger["checkpoints"][kind];target=_number(edition)
    if previous and target<_number(previous):return False
    docs=ledger["documents"].values()
    eligible={"publication":{"DISCOVERED","FETCH_FAILED","EXTRACTED","REVIEW_PENDING","REVIEWED"},"extraction":{"EXTRACTED","REVIEW_PENDING","REVIEWED"},"review":{"REVIEWED"}}[kind]
    if kind=="review":
        start=_number(previous)+1 if previous else target
    else:start=target
    for n in range(start,target+1):
        batch=[d for d in docs if d.get("edition")==n]
        if not batch or any(d.get("status") not in eligible for d in batch):return False
    ledger["checkpoints"][kind]=edition;return True
