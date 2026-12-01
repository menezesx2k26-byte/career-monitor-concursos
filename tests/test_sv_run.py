from types import SimpleNamespace
from sv_atg.run import run_once
from sv_atg.discovery import BOM_INDEX, CONTEST, CALLS
NOW="2026-12-01T15:00:00+00:00"
def response(url, body="", code=200, age="0"):
    return SimpleNamespace(url=url,status_code=code,text=body,content=body.encode(),headers={"content-type":"text/html","age":age})
def good(url):return response(url,"<main>official index</main>")
def config():return {"sources":[BOM_INDEX,CONTEST,CALLS],"budget":2,"variant_editions":[]}
def reconcile():return {"ok":True,"evidence":[]}
def test_no_capture(tmp_path):
    def fail(u):raise TimeoutError()
    r=run_once(config(),tmp_path/"state.json",{"fetch":fail,"reconcile":reconcile},NOW)
    assert r["coverage"]=="DEGRADED" and not r["recent_coverage_verified"]
def test_fallback(tmp_path):
    def fail(u):raise TimeoutError()
    r=run_once(config(),tmp_path/"state.json",{"fetch":fail,"fallbacks":[good],"reconcile":reconcile},NOW)
    assert r["coverage"]=="VERIFIED_RECENT" and any(a["route"]=="fallback-1" and a["ok"] for a in r["attempts"])
def test_save_failure(tmp_path):
    def save(d):raise OSError()
    r=run_once(config(),tmp_path/"state.json",{"fetch":good,"reconcile":reconcile,"save":save},NOW)
    assert r["persistence"]=="FAILED" and r["coverage"]!="VERIFIED_RECENT"
def test_stale(tmp_path):
    r=run_once(config(),tmp_path/"state.json",{"fetch":lambda u:response(u,"<main>old</main>",age="9000"),"reconcile":reconcile},NOW)
    assert r["coverage"]=="DEGRADED"
def test_no_reconciliation(tmp_path):
    r=run_once(config(),tmp_path/"state.json",{"fetch":good},NOW)
    assert r["coverage"]!="VERIFIED_RECENT"
def test_http_200_non_pdf_is_pending(tmp_path):
    u=BOM_INDEX+"/bom-edicao-707-versaoimpressao.pdf"
    def fetch(url):
        return response(url,f'<a href="{u}">BOM 707</a>' if url==BOM_INDEX else "<main>html</main>")
    r=run_once(config(),tmp_path/"state.json",{"fetch":fetch,"reconcile":reconcile},NOW)
    assert r["coverage"]!="VERIFIED_RECENT" and r["pending"]==1
def test_fresh_no_news(tmp_path):
    r=run_once(config(),tmp_path/"state.json",{"fetch":good,"reconcile":reconcile},NOW)
    assert r["coverage"]=="VERIFIED_RECENT" and r["persistence"]=="SAVED"

def test_waf_html_is_not_fresh_index(tmp_path):
    r=run_once(config(),tmp_path/"state.json",{"fetch":lambda u:response(u,"<title>Access denied</title>"),"reconcile":reconcile},NOW)
    assert r["coverage"]!="VERIFIED_RECENT"

def test_run_receipt_survives_restart(tmp_path):
    from sv_atg.ledger import load_ledger
    p=tmp_path/"state.json"
    r=run_once(config(),p,{"fetch":good,"reconcile":reconcile},NOW)
    assert load_ledger(p)["last_receipt"]["run_id"]==r["run_id"]
    assert load_ledger(p)["last_receipt"]["persistence"]=="SAVED"

def test_degraded_runs_policy_persisted(tmp_path):
    from sv_atg.ledger import load_ledger
    p=tmp_path/"state.json"
    def fail(u):raise TimeoutError()
    for i in range(2):r=run_once(config(),p,{"fetch":fail,"reconcile":reconcile},NOW)
    assert [a["type"] for a in r["actions"]]==["OPERATIONAL_FAILURE"]
    assert len(load_ledger(p)["outbox"])==1
    assert r["dry_run"]

def test_live_mode_without_provider_is_forbidden(tmp_path):
    r=run_once(config(),tmp_path/"state.json",{"fetch":good,"reconcile":reconcile},NOW,dry_run=False)
    assert r["coverage"]=="DEGRADED" and r["persistence"]!="SAVED"

def test_cached_index_retains_discovery_without_fresh_coverage(tmp_path):
    from sv_atg.ledger import load_ledger
    u=BOM_INDEX+"/bom-edicao-707-versaoimpressao.pdf"
    def fetch(url):
        return response(url,f'<a href="{u}">BOM 707</a>' if url==BOM_INDEX else "<main>other</main>",age="9000")
    p=tmp_path/"state.json"
    r=run_once(config(),p,{"fetch":fetch,"reconcile":reconcile},NOW)
    assert r["coverage"]!="VERIFIED_RECENT"
    assert u in load_ledger(p)["documents"]
    assert r["checkpoints"]["publication"] is None
    assert any(a.get("cached_hint") for a in r["attempts"])
