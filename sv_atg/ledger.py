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
    fd=os.open(lock,os.O_CREAT|os.O_RDWR,0o600)
    try:
        if os.name=="nt":
            import msvcrt
            if os.fstat(fd).st_size==0:os.write(fd,b"0")
            os.lseek(fd,0,os.SEEK_SET);msvcrt.locking(fd,msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError as exc:
        os.close(fd);raise RuntimeError("ledger locked") from exc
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
        os.close(fd)  # OS releases the lock on exit/crash; retain inode to prevent lock races.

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
    if kind=="review" and not previous and ledger.get("review_anchor") is None:return False
    docs=ledger["documents"].values()
    eligible={"publication":{"DISCOVERED","FETCH_FAILED","EXTRACTED","REVIEW_PENDING","REVIEWED"},"extraction":{"EXTRACTED","REVIEW_PENDING","REVIEWED"},"review":{"REVIEWED"}}[kind]
    if kind=="review":
        start=min(_number(previous)+1,ledger.get("review_reopened_from",_number(previous)+1)) if previous else int(ledger["review_anchor"])
    else:start=target
    for n in range(start,target+1):
        batch=[d for d in docs if d.get("edition")==n]
        if not batch or any(d.get("status") not in eligible for d in batch):return False
        if kind == "extraction" and any(
            d.get("versions", {}).get(d.get("sha256"), {}).get("extraction_complete") is not True
            for d in batch
        ):
            return False
    ledger["checkpoints"][kind]=edition
    if kind=="review" and ledger.get("review_reopened_from",target+1)<=target:ledger.pop("review_reopened_from",None)
    return True

def register_document(ledger:dict,document:dict,now:str)->None:
    u=document["url"]
    if u in ledger["documents"]:
        ledger["documents"][u]["last_seen"]=now
        if document.get("discovery_fresh") is True:ledger["documents"][u]["discovery_fresh"]=True
        return
    ledger["documents"][u]={**document,"status":"DISCOVERED","first_seen":now,"last_seen":now,"versions":{},"attempts":0}
    checkpoint=ledger["checkpoints"].get("review")
    if checkpoint and document.get("edition") is not None and document["edition"]<=_number(checkpoint):
        ledger["review_reopened_from"]=min(ledger.get("review_reopened_from",document["edition"]),document["edition"])

def select_pending(ledger:dict,now:str,budget:int=12)->list[str]:
    if budget<1:return []
    pending=[(u,d) for u,d in ledger["documents"].items() if d.get("status")!="REVIEWED"]
    historical=[(u,d) for u,d in pending if isinstance(d.get("edition"),int)]
    selected=[]
    if historical:
        reserve=budget>1 or ledger.get("queue_turn","history")=="history"
        if budget==1:ledger["queue_turn"]="recent" if reserve else "history"
        if reserve:selected.append(min(historical,key=lambda x:(x[1]["edition"],x[1].get("attempts",0),x[0]))[0])
    rest=sorted(pending,key=lambda x:(-x[1].get("attempts",0),x[1].get("edition") is None,x[1].get("edition") or 0,x[1].get("first_seen","")),reverse=True)
    # Reserve a rotating recent lane even when old legal review is blocked.
    # The third turn preserves fairness for the rest of the queue.
    if len(selected)<budget and pending:
        turn=ledger.get("recent_lane",0)%3
        ledger["recent_lane"]=(turn+1)%3
        remaining=[(u,d) for u,d in pending if u not in selected]
        months={name:i+1 for i,name in enumerate(("janeiro","fevereiro","marco","abril","maio","junho","julho","agosto","setembro","outubro","novembro","dezembro"))}
        def call_date(u):
            m=re.search(r"-de-([a-z]+)-de-(\d{4})\.pdf$",u)
            if "/convocacoes/" not in u or not m or m[1] not in months:return (0,0)
            return (int(m[2]),months[m[1]])
        if turn==0:
            candidates=[(u,d) for u,d in remaining if isinstance(d.get("edition"),int)]
            if candidates:selected.append(max(candidates,key=lambda x:(x[1]["edition"],-x[1].get("attempts",0),x[0]))[0])
        elif turn==1:
            candidates=[(u,d) for u,d in remaining if call_date(u)!=(0,0)]
            if candidates:selected.append(max(candidates,key=lambda x:(call_date(x[0]),-x[1].get("attempts",0),x[0]))[0])
    if len(selected)>=budget:return selected[:budget]
    for u,_ in rest:
        if u not in selected:selected.append(u)
        if len(selected)>=budget:break
    return selected[:budget]

def record_attempt(ledger:dict,url:str,result:dict,now:str|None=None)->None:
    d=ledger["documents"][url]
    d["attempts"]=d.get("attempts",0)+1
    if now:d["last_attempt"]=now
    d["last_errors"]=list(result.get("errors",[]))
    sha=result.get("sha256")
    if not sha:
        if d.get("status")=="REVIEWED" and isinstance(d.get("edition"),int):
            checkpoint=ledger["checkpoints"].get("review")
            if checkpoint and d["edition"]<=_number(checkpoint):
                ledger["review_reopened_from"]=min(ledger.get("review_reopened_from",d["edition"]),d["edition"])
        d["status"]="FETCH_FAILED";return
    prior=d.get("sha256")
    d["sha256"]=sha
    # Store evidence metadata, never raw PDF text in the ledger.
    previous_version=d.setdefault("versions",{}).get(sha,{})
    was_reviewed = d.get("status") == "REVIEWED"
    required = set(result.get("visual_review_required", []))
    required.update(obs["page"] for obs in result.get("page_visual_observations", [])
                    if obs.get("image_error") or obs.get("image_digests"))
    if required:
        result = dict(result, visual_review_required=sorted(required))
    # A repeated identical page failure cannot invalidate a completed manual recovery.
    if (prior == sha and previous_version.get("review_complete") is True and previous_version.get("recovery")
            and result.get("review_complete") is not True and result.get("extraction_complete") is False
            and all(previous_version.get(k) == result.get(k) for k in
                    ("pages_total", "pages_extracted", "errors", "page_visual_observations"))
            and set(result.get("visual_review_required", [])).issubset(
                previous_version["recovery_attestation"]["visual_pages_reviewed"])
            and {p["page"] for p in result.get("pages", []) if p.get("status") != "TEXT"}
                == {row["page"] for row in previous_version["recovery"]}):
        d["status"] = "REVIEWED"
        return
    # A matching digest alone does not establish coverage of newly detected images.
    covered = previous_version.get("visual_pages_reviewed",
                                   previous_version.get("recovery_attestation", {}).get("visual_pages_reviewed", []))
    if (previous_version.get("review_complete") is True and result.get("extraction_complete") is True
            and result.get("review_complete") is not True and required.issubset(covered)
            and previous_version.get("pages_total") == result.get("pages_total")):
        keys = ("review_complete", "status", "acts", "review_evidence_ref", "visual_pages_reviewed")
        result = {**result, **{k: previous_version[k] for k in keys if k in previous_version}}
    recovered = False
    if result.get("extraction_complete") is False and result.get("review_complete") is True:
        from .review import attest_review
        receipt = result.get("recovery_attestation")
        if isinstance(receipt, dict) and receipt.get("status") == result.get("status"):
            recovered = attest_review(result, dict(receipt, acts=result.get("acts", [])))["review_complete"]
        if not recovered:
            result = dict(result, review_complete=False)
    version = d["versions"][sha] = {k:v for k,v in result.items() if k not in ("pages","text","review_progress","recovery")}
    if recovered:
        version["recovery_errors"] = list(result.get("errors", []))
        version["visual_review_required"] = sorted(set(result.get("visual_review_required", []))
                                                   | {row["page"] for row in result["recovery"]})
        version["recovery"] = [{k: row[k] for k in ("page","sha256","kind","reviewer","evidence_ref")}
                               for row in result["recovery"]]
    elif previous_version.get("recovery"):
        for key in ("recovery", "recovery_attestation"):
            version[key] = previous_version[key]
        version["recovery_errors"] = previous_version.get("recovery_errors", previous_version.get("errors", []))
    if "review_progress" in previous_version:
        d["versions"][sha]["review_progress"]=previous_version["review_progress"]
    complete=(result.get("extraction_complete") is True and result.get("pages_total",0)>0 and result.get("pages_extracted")==result.get("pages_total"))
    reviewed=(complete or recovered) and result.get("review_complete") is True and result.get("status") in ("IRRELEVANT","PERTINENT")
    d["status"]="REVIEWED" if reviewed else ("REVIEW_PENDING" if complete else "FETCH_FAILED")
    if prior and (prior != sha or (was_reviewed and not reviewed)) and d.get("edition") is not None:
        checkpoint=ledger["checkpoints"].get("review")
        if checkpoint and d["edition"]<=_number(checkpoint):
            ledger["review_reopened_from"]=min(ledger.get("review_reopened_from",d["edition"]),d["edition"])


def select_rechecks(ledger:dict,now:str,budget:int=1)->list[str]:
    from datetime import datetime
    def due(d):
        last=d.get("last_attempt")
        return not last or (datetime.fromisoformat(now)-datetime.fromisoformat(last)).total_seconds()>=86400
    candidates=[(u,d) for u,d in ledger["documents"].items() if d.get("status")=="REVIEWED" and due(d)]
    return [u for u,d in sorted(candidates,key=lambda x:(x[1].get("last_attempt",""),x[0]))[:max(0,budget)]]


def _progress(sha, total, rows):
    if type(total) is not int or total < 1 or not isinstance(rows, list) or not rows:
        raise ValueError("invalid review batch")
    evidence = {}
    for row in rows:
        page = row.get("page") if isinstance(row, dict) else None
        if type(page) is not int or not 1 <= page <= total:
            raise ValueError("invalid page")
        entry = evidence.setdefault(str(page), dict(page=page, text_review_ref=None, visual_review_ref=None))
        if not (row.get("text_review_ref") or row.get("visual_review_ref")):
            raise ValueError("missing review reference")
        for key in ("text_review_ref", "visual_review_ref"):
            ref = row.get(key)
            if ref is not None:
                if not isinstance(ref, str) or not ref.strip() or entry[key] not in (None, ref):
                    raise ValueError("invalid or conflicting review reference")
                entry[key] = ref
    ordered = sorted(evidence.values(), key=lambda item: item["page"])
    return dict(sha256=sha, pages_total=total,
                text_pages=[r["page"] for r in ordered if r["text_review_ref"]],
                visual_pages=[r["page"] for r in ordered if r["visual_review_ref"]],
                evidence={str(r["page"]): r for r in ordered})


def review_progress(ledger: dict, url: str, sha256: str) -> dict:
    version = ledger["documents"][url]["versions"].get(sha256, {})
    total = version.get("pages_total", 0)
    if "review_progress" not in version:
        return dict(sha256=sha256, pages_total=total, text_pages=[], visual_pages=[], evidence={})
    saved = version["review_progress"]
    if not isinstance(saved, dict) or not isinstance(saved.get("evidence"), dict):
        raise ValueError("invalid progress")
    canonical = _progress(sha256, total or saved.get("pages_total"), list(saved["evidence"].values()))
    if json.dumps(saved, sort_keys=True) != json.dumps(canonical, sort_keys=True):
        raise ValueError("inconsistent review progress")
    return canonical


def record_review_batch(ledger: dict, url: str, sha256: str, pages_total: int, evidence: list[dict]) -> dict:
    current = review_progress(ledger, url, sha256)
    if current["pages_total"] != pages_total or not isinstance(evidence, list) or not 1 <= len(evidence) <= 5:
        raise ValueError("invalid batch size or page count")
    merged = _progress(sha256, pages_total, list(current["evidence"].values()) + evidence)
    ledger["documents"][url]["versions"][sha256]["review_progress"] = merged
    return review_progress(ledger, url, sha256)
