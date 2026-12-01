import pytest
from sv_atg.ledger import *
def test_legacy_not_reviewed(tmp_path):
    d=migrate_legacy({"document_urls":["https://example.gov.br/a.pdf"]},[])
    assert d["documents"]["https://example.gov.br/a.pdf"]["status"]=="DISCOVERED"
    assert d["checkpoints"]["review"] is None
    p=tmp_path/"state.json";save_ledger(p,d)
    assert load_ledger(p)==d
def test_gap():
    d=new_ledger()
    d["checkpoints"]["review"]="692-extra"
    d["documents"]["x"]={"edition":693,"variant":"","status":"REVIEW_PENDING"}
    d["documents"]["y"]={"edition":694,"variant":"","status":"REVIEWED"}
    assert not advance_checkpoint(d,"review","694")
    assert d["checkpoints"]["review"]=="692-extra"
def test_stale_writer(tmp_path):
    p=tmp_path/"state.json";d=new_ledger();save_ledger(p,d)
    a=load_ledger(p);b=load_ledger(p);save_ledger(p,a)
    with pytest.raises(RuntimeError): save_ledger(p,b)
def test_corruption(tmp_path):
    p=tmp_path/"bad";p.write_text("{")
    with pytest.raises(ValueError):load_ledger(p)

def test_no_unanchored_legal_jump():
    d=new_ledger();d["documents"]["x"]={"edition":706,"status":"REVIEWED"}
    assert not advance_checkpoint(d,"review","706")

def test_stale_lock_file_not_permanent(tmp_path):
    p=tmp_path/"state.json"
    p.with_name("state.json.lock").write_text("prior crashed worker")
    d=new_ledger();save_ledger(p,d)
    assert load_ledger(p)["revision"]==1
