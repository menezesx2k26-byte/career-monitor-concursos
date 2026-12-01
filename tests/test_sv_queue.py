from sv_atg.ledger import *
NOW="2026-12-01T15:00:00+00:00"
def ledger_with(n):
    d=new_ledger()
    for i in range(n):
        url=f"https://www.saovicente.sp.gov.br/{i}.pdf"
        register_document(d,{"url":url,"edition":693+i,"variant":"","source":"BOM"},NOW)
    return d
def reviewed():
    return {"sha256":"a"*64,"pages_total":2,"pages_extracted":2,"extraction_complete":True,"review_complete":True,"status":"IRRELEVANT"}
def test_budget_overflow_survives_restart(tmp_path):
    d=ledger_with(13)
    first=select_pending(d,NOW,budget=12)
    assert len(first)==12
    for u in first:record_attempt(d,u,reviewed())
    p=tmp_path/"private.json";save_ledger(p,d)
    assert len(select_pending(load_ledger(p),NOW,budget=12))==1
def test_retry_after_failure():
    d=ledger_with(1);u=select_pending(d,NOW)[0]
    record_attempt(d,u,{"errors":["timeout"]})
    assert d["documents"][u]["status"]=="FETCH_FAILED"
    assert u in select_pending(d,NOW)
def test_earliest_slot_reserved():
    d=ledger_with(13)
    assert "https://www.saovicente.sp.gov.br/0.pdf" in select_pending(d,NOW,budget=2)
    assert "https://www.saovicente.sp.gov.br/12.pdf" in select_pending(d,NOW,budget=2)
def test_changed_hash_reopens():
    d=ledger_with(1);u=select_pending(d,NOW)[0]
    record_attempt(d,u,reviewed())
    record_attempt(d,u,{"sha256":"b"*64,"pages_total":2,"pages_extracted":2,"extraction_complete":True})
    assert d["documents"][u]["status"]=="REVIEW_PENDING"
    assert len(d["documents"][u]["versions"])==2
def test_late_variant_reopens_checkpoint():
    d=ledger_with(1);u=select_pending(d,NOW)[0];record_attempt(d,u,reviewed())
    d["checkpoints"]["review"]="693"
    register_document(d,{"url":"https://www.saovicente.sp.gov.br/extra.pdf","edition":693,"variant":"extra-1"},NOW)
    assert d["review_reopened_from"]==693
    assert not advance_checkpoint(d,"review","693")
def test_partial_never_reviewed():
    d=ledger_with(1);u=select_pending(d,NOW)[0]
    record_attempt(d,u,{"sha256":"a"*64,"pages_total":121,"pages_extracted":120,"extraction_complete":False,"review_complete":True})
    assert d["documents"][u]["status"]!="REVIEWED"

def test_reviewed_document_is_due_for_recheck():
    from sv_atg.ledger import select_rechecks
    d=ledger_with(1);u=select_pending(d,NOW)[0];record_attempt(d,u,reviewed(),NOW)
    assert select_rechecks(d,"2026-12-02T15:01:00+00:00",1)==[u]

def test_same_hash_recheck_preserves_verified_review():
    d=ledger_with(1);u=select_pending(d,NOW)[0];record_attempt(d,u,reviewed(),NOW)
    record_attempt(d,u,{"sha256":"a"*64,"pages_total":2,"pages_extracted":2,"extraction_complete":True},NOW)
    assert d["documents"][u]["status"]=="REVIEWED"

def test_budget_one_alternates_history_and_recent():
    d=ledger_with(3)
    a=select_pending(d,NOW,1)[0]
    record_attempt(d,a,{"errors":["unavailable"]},NOW)
    b=select_pending(d,NOW,1)[0]
    assert a!=b and b=="https://www.saovicente.sp.gov.br/2.pdf"

def test_failed_reviewed_recheck_reopens():
    d=ledger_with(1);u=select_pending(d,NOW)[0];record_attempt(d,u,reviewed(),NOW)
    d["checkpoints"]["review"]="693"
    record_attempt(d,u,{"errors":["timeout"]},NOW)
    assert d["review_reopened_from"]==693
