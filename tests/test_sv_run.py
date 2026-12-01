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
    assert r["coverage"]=="PARTIAL" and any(a["route"]=="fallback-1" and a["ok"] for a in r["attempts"])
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
    assert r["coverage"]=="PARTIAL" and r["persistence"]=="SAVED"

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

def test_empty_html_never_certifies_required_sources(tmp_path):
    r=run_once(config(),tmp_path/"state.json",{"fetch":good,"reconcile":reconcile},NOW)
    assert r["coverage"]!="VERIFIED_RECENT"

def test_landing_resolves_official_pdf(tmp_path,monkeypatch):
    from sv_atg import run as m
    landing=BOM_INDEX+"/boletim-oficial-do-municipio-edicao-701-extra-16-11-2026"
    pdf=BOM_INDEX+"/bom-edicao-701-extra-versaoimpressao.pdf"
    def fetch(url):
        if url==BOM_INDEX:return response(url,f'<a href="{landing}">BOM</a>')
        if url==landing:return response(url,f'<a href="{pdf}/view">PDF oficial</a>')
        return response(url,"<main>official index</main>")
    monkeypatch.setattr(m,"extract_pdf",lambda body,ctype,url:{"url":url,"sha256":"a"*64,"size":20,"pages_total":1,"pages_extracted":1,"extraction_complete":True,"pages":[{"page":1,"text":"synthetic","status":"TEXT"}],"errors":[]})
    r=run_once(config(),tmp_path/"state.json",{"fetch":fetch,"reconcile":reconcile},NOW)
    assert r["pdfs"][0]["resolved_url"]==pdf
    assert any(a["url"]==pdf for a in r["attempts"])

def test_verified_contract_requires_real_baseline(tmp_path):
    from sv_atg.ledger import new_ledger,register_document,record_attempt,save_ledger
    p=tmp_path/"state.json";d=new_ledger()
    u=BOM_INDEX+"/bom-edicao-706-extra-versaoimpressao.pdf"
    register_document(d,{"url":u,"edition":706,"variant":"extra","discovery_fresh":True},NOW)
    record_attempt(d,u,{"sha256":"a"*64,"pages_total":1,"pages_extracted":1,"extraction_complete":True,"review_complete":True,"status":"IRRELEVANT"},NOW)
    d["checkpoints"]["review"]="706-extra";save_ledger(p,d)
    cfg=config();cfg["variant_editions"]=[706];cfg["coverage_contract"]={"required_sources":cfg["sources"],"required_variant_editions":[706],"minimum_publication":706}
    def fetch(url):
        if url==BOM_INDEX:return response(url,f'<a href="{u}">BOM 706</a>')
        if url.endswith(".pdf"):return response(url,code=404)
        return response(url,"<main>official index</main>")
    r=run_once(cfg,p,{"fetch":fetch,"reconcile":reconcile},NOW)
    assert r["coverage"]=="VERIFIED_RECENT" and r["coverage_contract_verified"]
