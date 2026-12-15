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


def test_atomic_union():
    d, h = new_ledger(), "a"*64
    register_document(d, {"url":"u"}, "now")
    record_attempt(d, "u", dict(sha256=h, pages_total=7))
    row = dict(page=2, text_review_ref="t")
    first = record_review_batch(d, "u", h, 7, [row, row])
    first["evidence"].clear()
    merged = record_review_batch(d, "u", h, 7, [dict(page=2, visual_review_ref="v")])
    assert merged["text_pages"] == merged["visual_pages"] == [2]
    for bad in [[], [dict(page=1)], [row, dict(row, page=8)], [dict(row,page=1), dict(row,text_review_ref="other")]]:
        with pytest.raises(ValueError):
            record_review_batch(d, "u", h, 7, bad)
        assert review_progress(d, "u", h) == merged
