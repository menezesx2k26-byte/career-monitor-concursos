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
