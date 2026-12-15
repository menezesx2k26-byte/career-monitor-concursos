"""Evidence-producing shadow runner; no delivery and no scheduler mutation."""
import argparse, json, uuid
from datetime import datetime, timezone
from pathlib import Path
import requests
from .discovery import *
from .ledger import *
from .pdf import extract_pdf
from .review import review_document, attest_review
from .delivery import decide_actions
from .reconcile import verify_general_call,reconcile_rank
DEFAULT_SOURCES=[BOM_INDEX,CONTEST,CONTEST+"?b_start:int=20",CALLS,BASE+"/institucional/concursos",IBAM]
def _iso():
    return datetime.now(timezone.utc).isoformat()
def run_once(config:dict,ledger_path:Path,transports:dict,now:str,dry_run:bool=True)->dict:
    receipt={"run_id":uuid.uuid4().hex,"started_at":now,"coverage":"DEGRADED","recent_coverage_verified":False,"attempts":[],"pdfs":[],"persistence":"PENDING","dry_run":dry_run,"errors":[]}
    if not dry_run:
        receipt.update(persistence="NOT_ATTEMPTED",finished_at=_iso(),errors=["production provider not bound"])
        return receipt
    try:ledger=load_ledger(ledger_path)
    except Exception as e:
        receipt.update(persistence="FAILED",finished_at=_iso());receipt["errors"].append("load: "+type(e).__name__);return receipt
    capture_meta={}
    def capture(url,allow_404=False,allow_hint=False):
        if not allowed(url):return None
        routes=[("primary",transports.get("fetch"))]+[(f"fallback-{i+1}",fn) for i,fn in enumerate(transports.get("fallbacks",[]))]
        hint=None
        for route,fn in routes:
            if not callable(fn):continue
            attempt={"url":url,"route":route,"at":_iso(),"ok":False}
            try:
                res=fn(url);attempt["http"]=res.status_code
                effective=getattr(res,"url",url)
                if not allowed(effective):raise ValueError("nonofficial redirect")
                age=int(res.headers.get("age","0") or 0);attempt["cache_age_seconds"]=age
                if age>300:
                    attempt["error"]="stale cache"
                    if res.status_code==200 and allow_hint:
                        attempt["cached_hint"]=True;hint=res
                    receipt["attempts"].append(attempt)
                    continue
                if res.status_code==404 and allow_404:
                    attempt["observed_404"]=True;receipt["attempts"].append(attempt);capture_meta[url]={"fresh":True};return res
                if res.status_code!=200:raise ValueError("HTTP "+str(res.status_code))
                attempt["ok"]=True;receipt["attempts"].append(attempt);capture_meta[url]={"fresh":True};return res
            except Exception as e:
                attempt["error"]=str(e)[:120] or type(e).__name__;receipt["attempts"].append(attempt)
        if hint is not None:
            capture_meta[url]={"fresh":False}
            return hint
        return None
    # Bounded actual index traversal. Unknown pages remain explicit gaps.
    sources=list(dict.fromkeys(config.get("sources",DEFAULT_SOURCES)))
    seen=set();discovered={};failed=[];cap=config.get("index_budget",12)
    while sources and len(seen)<cap:
        url=sources.pop(0)
        if url in seen:continue
        seen.add(url);r=capture(url,allow_hint=True)
        if r is None:failed.append(url);continue
        if "html" not in r.headers.get("content-type","").lower() or any(marker in r.text.lower() for marker in ("access denied","verify you are human","just a moment...","captcha challenge")):
            failed.append(url);continue
        fresh=capture_meta.get(url,{}).get("fresh",False)
        if not fresh:failed.append(url)
        for d in discover_links(r.text,r.url):
            if d["url"] not in discovered or fresh:
                discovered[d["url"]]={**d,"discovery_fresh":fresh}
        editions=[d["edition"] for d in discover_links(r.text,r.url) if d.get("edition") is not None]
        if not editions or min(editions)>config.get("min_edition",689):
            for u in discover_pagination(r.text,r.url):
                if u not in seen and u not in sources:sources.append(u)
    if sources:receipt["errors"].append("index budget exhausted")
    for d in discovered.values():
        if d.get("edition") is None or d["edition"]>=config.get("min_edition",689):register_document(ledger,d,now)
    # Probe selected variants; a 404 is only an observation.
    for n in config.get("variant_editions",[]):
        for u in variant_candidates(BOM_INDEX,n):
            if u in discovered:continue
            r=capture(u,allow_404=True,allow_hint=True)
            if r is None:receipt["errors"].append("variant probe failed");continue
            if r.status_code==404:continue
            d=discover_links(f'<a href="{u}">BOM</a>',BOM_INDEX)
            if d:register_document(ledger,{**d[0],"discovery_fresh":capture_meta.get(u,{}).get("fresh",False)},now)
    try:
        rec=transports["reconcile"]()
        if not isinstance(rec,dict) or rec.get("ok") is not True:raise ValueError("unverified reconciliation")
        receipt["reconciliation"]="VERIFIED";ledger["reported_evidence"]=rec.get("evidence",[])
    except Exception as e:
        receipt["reconciliation"]="UNVERIFIED";receipt["errors"].append("reconcile: "+type(e).__name__)
    if receipt.get("reconciliation")!="VERIFIED":rec={}
    attestations=rec.get("attestations",{})
    budget=config.get("budget",12)
    rechecks=select_rechecks(ledger,now,1) if budget>1 else []
    selected=select_pending(ledger,now,budget-len(rechecks))+rechecks
    receipt["acts"]=[]
    classification=None
    for u in selected:
        r=capture(u,allow_hint=True)
        if r is None:record_attempt(ledger,u,{"errors":["capture failed"]},now);continue
        resolved=u
        if ledger["documents"][u].get("document_kind")=="landing":
            candidates=[d for d in discover_links(r.text,r.url) if d.get("document_kind")=="pdf" and d.get("edition")==ledger["documents"][u].get("edition")]
            if len(candidates)!=1:
                record_attempt(ledger,u,{"errors":["landing unresolved: authorized browser/unique official PDF required"]},now)
                receipt["errors"].append("published landing requires resolution");continue
            resolved=candidates[0]["url"];r=capture(resolved,allow_hint=True)
            if r is None:
                record_attempt(ledger,u,{"errors":["landing PDF fetch failed"]},now);continue
        ext=extract_pdf(r.content,r.headers.get("content-type",""),resolved)
        rev=review_document(ext,{})
        general_pages=rec.get("general_classification_pages",[])
        general_calls=[a for a in rev["acts"] if a.get("type")=="CONVOCACAO" and a.get("modality")=="GERAL"]
        if general_pages and general_calls:
            if classification is None:
                c=capture(CLASSIFICATION,allow_hint=True)
                if c is not None:classification=extract_pdf(c.content,c.headers.get("content-type",""),CLASSIFICATION)
            if classification:
                for act in general_calls:
                    joined=verify_general_call(act,classification,general_pages)
                    if joined.get("verified"):
                        ledger["rank"]=reconcile_rank(ledger.get("rank",{}),{**joined,"evidence_kind":"nominal_join_not_legal_review"})
        if u in attestations:
            attested=attest_review(ext,attestations[u])
            if attested["review_complete"]:rev=attested
        fresh=capture_meta.get(resolved,{}).get("fresh",False)
        if not fresh:receipt["errors"].append("PDF bytes cached; not a fresh recheck")
        summary={**ext,**rev,"fresh_capture":fresh};record_attempt(ledger,u,summary,now)
        if fresh:ledger["documents"][u]["discovery_fresh"]=True
        if rev.get("review_complete"):receipt["acts"].extend(rev["acts"])
        receipt["pdfs"].append({**{k:summary[k] for k in ("url","sha256","size","pages_total","pages_extracted","extraction_complete","status","review_complete")},"resolved_url":resolved,"visual_review_required":ext.get("visual_review_required",[])})
    receipt["rank"]=ledger.get("rank",{})
    receipt["pending"]=sum(d["status"]!="REVIEWED" for d in ledger["documents"].values())
    receipt["checkpoints"]=dict(ledger["checkpoints"])
    # Advancing extraction/publication does not imply sequential legal certification.
    editions=sorted({d["edition"] for d in ledger["documents"].values() if isinstance(d.get("edition"),int)})
    for n in editions:
        for kind in ("publication","extraction","review"):
            docs=[d for d in ledger["documents"].values() if d.get("edition")==n]
            label=str(n)+(("-"+docs[0]["variant"]) if len(docs)==1 and docs[0].get("variant") else "")
            if kind=="publication" and not all(d.get("discovery_fresh") is True for d in docs):continue
            advance_checkpoint(ledger,kind,label)
    receipt["checkpoints"]=dict(ledger["checkpoints"]);receipt["failed_sources"]=failed
    # Policy and evidence committed atomically with state. Shadow mode never sends.
    contract=config.get("coverage_contract") or {}
    required=set(contract.get("required_sources",[]))
    variant_required=set(contract.get("required_variant_editions",[]))
    minimum=contract.get("minimum_publication")
    published=receipt["checkpoints"].get("publication")
    contract_ok=bool(required and variant_required and isinstance(minimum,int) and published and ledger["checkpoints"].get("review") and ledger["documents"]) and required.issubset(seen) and variant_required.issubset(config.get("variant_editions",[])) and int(published.split("-")[0])>=minimum
    receipt["coverage_contract_verified"]=bool(contract_ok)
    receipt["review_reopened_from"]=ledger.get("review_reopened_from")
    healthy=bool(contract_ok and seen) and not failed and not sources and not receipt["errors"] and not receipt["pending"] and not ledger.get("review_reopened_from")
    receipt["recent_coverage_verified"]=healthy
    receipt["coverage"]="VERIFIED_RECENT" if healthy else ("PARTIAL" if any(a["ok"] for a in receipt["attempts"]) else "DEGRADED")
    receipt["persistence"]="SAVED";receipt["finished_at"]=_iso()
    receipt["actions"]=decide_actions(receipt,ledger)
    ledger["last_receipt"]=receipt
    try:
        if "save" in transports:
            ack=transports["save"](ledger)
            if not isinstance(ack,dict) or ack.get("ok") is not True:raise RuntimeError("missing save receipt")
        else:save_ledger(ledger_path,ledger)
    except Exception as e:
        receipt["persistence"]="FAILED";receipt["errors"].append("save: "+type(e).__name__)
        receipt["coverage"]="PARTIAL" if any(a["ok"] for a in receipt["attempts"]) else "DEGRADED"
        receipt["recent_coverage_verified"]=False;receipt["actions"]=[]
    return receipt

def main():
    p=argparse.ArgumentParser();p.add_argument("--dry-run",action="store_true",required=True);p.add_argument("--ledger",type=Path,required=True);p.add_argument("--budget",type=int,default=2);p.add_argument("--reconciliation",type=Path);p.add_argument("--variant-edition",type=int,action="append",default=[])
    a=p.parse_args()
    # Native host cannot impersonate a connector or claim external reconciliation.
    def fetch(url):
        return requests.get(url,timeout=12,headers={"Cache-Control":"no-cache"},allow_redirects=False)
    transport={"fetch":fetch}
    if a.reconciliation:
        # Explicit private host evidence; never obtained from untrusted PDF content.
        transport["reconcile"]=lambda:json.loads(a.reconciliation.read_text(encoding="utf-8"))
    r=run_once({"budget":a.budget,"variant_editions":a.variant_edition},a.ledger,transport,_iso())
    print(json.dumps(r,ensure_ascii=False))
    return 0 if r["coverage"]=="VERIFIED_RECENT" else 2
if __name__=="__main__":raise SystemExit(main())
