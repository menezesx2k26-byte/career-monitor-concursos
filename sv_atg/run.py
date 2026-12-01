"""Evidence-producing shadow runner; no delivery and no scheduler mutation."""
import argparse, json, uuid
from datetime import datetime, timezone
from pathlib import Path
import requests
from .discovery import *
from .ledger import *
from .pdf import extract_pdf
from .review import review_document
DEFAULT_SOURCES=[BOM_INDEX,CONTEST,CONTEST+"?b_start:int=20",CALLS,BASE+"/institucional/concursos",IBAM]
def _iso():
    return datetime.now(timezone.utc).isoformat()
def run_once(config:dict,ledger_path:Path,transports:dict,now:str,dry_run:bool=True)->dict:
    receipt={"run_id":uuid.uuid4().hex,"started_at":now,"coverage":"DEGRADED","recent_coverage_verified":False,"attempts":[],"pdfs":[],"persistence":"PENDING","dry_run":dry_run,"errors":[]}
    try:ledger=load_ledger(ledger_path)
    except Exception as e:
        receipt.update(persistence="FAILED",finished_at=_iso());receipt["errors"].append("load: "+type(e).__name__);return receipt
    def capture(url,allow_404=False):
        if not allowed(url):return None
        routes=[("primary",transports.get("fetch"))]+[(f"fallback-{i+1}",fn) for i,fn in enumerate(transports.get("fallbacks",[]))]
        for route,fn in routes:
            if not callable(fn):continue
            attempt={"url":url,"route":route,"at":_iso(),"ok":False}
            try:
                res=fn(url);attempt["http"]=res.status_code
                effective=getattr(res,"url",url)
                if not allowed(effective):raise ValueError("nonofficial redirect")
                if int(res.headers.get("age","0") or 0)>300:raise ValueError("stale cache")
                if res.status_code==404 and allow_404:
                    attempt["observed_404"]=True;receipt["attempts"].append(attempt);return res
                if res.status_code!=200:raise ValueError("HTTP failure")
                attempt["ok"]=True;receipt["attempts"].append(attempt);return res
            except Exception as e:
                attempt["error"]=type(e).__name__;receipt["attempts"].append(attempt)
        return None
    # Bounded actual index traversal. Unknown pages remain explicit gaps.
    sources=list(dict.fromkeys(config.get("sources",DEFAULT_SOURCES)))
    seen=set();discovered={};failed=[];cap=config.get("index_budget",12)
    while sources and len(seen)<cap:
        url=sources.pop(0)
        if url in seen:continue
        seen.add(url);r=capture(url)
        if r is None:failed.append(url);continue
        if "html" not in r.headers.get("content-type","").lower():
            failed.append(url);continue
        for d in discover_links(r.text,r.url):discovered[d["url"]]=d
        for u in discover_pagination(r.text,r.url):
            if u not in seen and u not in sources:sources.append(u)
    if sources:receipt["errors"].append("index budget exhausted")
    for d in discovered.values():register_document(ledger,d,now)
    # Probe selected variants; a 404 is only an observation.
    for n in config.get("variant_editions",[]):
        for u in variant_candidates(BOM_INDEX,n):
            if u in discovered:continue
            r=capture(u,allow_404=True)
            if r is None:receipt["errors"].append("variant probe failed");continue
            if r.status_code==404:continue
            d=discover_links(f'<a href="{u}">BOM</a>',BOM_INDEX)
            if d:register_document(ledger,d[0],now)
    try:
        rec=transports["reconcile"]()
        if not isinstance(rec,dict) or rec.get("ok") is not True:raise ValueError("unverified reconciliation")
        receipt["reconciliation"]="VERIFIED";ledger["reported_evidence"]=rec.get("evidence",[])
    except Exception as e:
        receipt["reconciliation"]="UNVERIFIED";receipt["errors"].append("reconcile: "+type(e).__name__)
    for u in select_pending(ledger,now,config.get("budget",12)):
        r=capture(u)
        if r is None:record_attempt(ledger,u,{"errors":["capture failed"]});continue
        ext=extract_pdf(r.content,r.headers.get("content-type",""),u)
        rev=review_document(ext,{})
        summary={**ext,**rev};record_attempt(ledger,u,summary)
        receipt["pdfs"].append({k:summary[k] for k in ("url","sha256","size","pages_total","pages_extracted","extraction_complete","status","review_complete")})
    receipt["pending"]=sum(d["status"]!="REVIEWED" for d in ledger["documents"].values())
    receipt["checkpoints"]=dict(ledger["checkpoints"]);receipt["failed_sources"]=failed
    try:
        if "save" in transports:
            ack=transports["save"](ledger)
            if not isinstance(ack,dict) or ack.get("ok") is not True:raise RuntimeError("missing save receipt")
        else:save_ledger(ledger_path,ledger)
        receipt["persistence"]="SAVED"
    except Exception as e:receipt["persistence"]="FAILED";receipt["errors"].append("save: "+type(e).__name__)
    healthy=bool(seen) and not failed and not sources and not receipt["errors"] and not receipt["pending"] and receipt["persistence"]=="SAVED"
    receipt["recent_coverage_verified"]=healthy
    receipt["coverage"]="VERIFIED_RECENT" if healthy else ("PARTIAL" if any(a["ok"] for a in receipt["attempts"]) else "DEGRADED")
    receipt["finished_at"]=_iso()
    return receipt

def main():
    p=argparse.ArgumentParser();p.add_argument("--dry-run",action="store_true",required=True);p.add_argument("--ledger",type=Path,required=True);p.add_argument("--budget",type=int,default=2)
    a=p.parse_args()
    # Native host cannot impersonate a connector or claim external reconciliation.
    def fetch(url):
        return requests.get(url,timeout=12,headers={"Cache-Control":"no-cache"},allow_redirects=False)
    r=run_once({"budget":a.budget,"variant_editions":[]},a.ledger,{"fetch":fetch},_iso())
    print(json.dumps(r,ensure_ascii=False))
    return 0 if r["coverage"]=="VERIFIED_RECENT" else 2
if __name__=="__main__":raise SystemExit(main())
