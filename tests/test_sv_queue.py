import pytest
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

def test_recent_slot_rotates_bom_call_and_backlog():
    d=ledger_with(3)
    base="https://www.saovicente.sp.gov.br/institucional/concursos/convocacoes/convocacao-concursos-de-2026/"
    dec=base+"convocacao-dias-02-e-03-de-dezembro-de-2026.pdf"
    nov=base+"convocacao-dias-03-e-04-de-novembro-de-2026.pdf"
    generic="https://www.saovicente.sp.gov.br/institucional/concursos/concurso-no-02-2026/02-retificacao.pdf"
    for u in (dec,nov,generic):register_document(d,{"url":u,"edition":None},NOW)
    a=select_pending(d,NOW,2)
    assert a==["https://www.saovicente.sp.gov.br/0.pdf","https://www.saovicente.sp.gov.br/2.pdf"]
    for u in a:record_attempt(d,u,{"errors":["timeout"]},NOW)
    b=select_pending(d,NOW,2)
    assert b[0]==a[0] and b[1]==dec
    for u in b:record_attempt(d,u,{"errors":["timeout"]},NOW)
    c=select_pending(d,NOW,2)
    assert c[0]==a[0] and c[1] in (generic,nov,"https://www.saovicente.sp.gov.br/1.pdf")
    assert len(set(c))==2

def test_newer_bom_not_starved_by_unattempted_old_generic_links():
    d=ledger_with(4)
    newest="https://www.saovicente.sp.gov.br/3.pdf"
    record_attempt(d,newest,{"errors":["timeout"]},NOW)
    register_document(d,{"url":"https://www.saovicente.sp.gov.br/old.pdf","edition":None},NOW)
    assert newest in select_pending(d,NOW,2)


@pytest.fixture
def extracted_doc():
    def make(n):
        d = ledger_with(1)
        url = next(iter(d["documents"]))
        record_attempt(d, url, dict(sha256="a"*64, pages_total=n, pages_extracted=n, extraction_complete=True))
        return d, url, "a"*64
    return make


def test_five_pages_resume(tmp_path, extracted_doc):
    d, u, h = extracted_doc(7)
    rows = [dict(page=p, text_review_ref=f"private:t{p}", visual_review_ref=f"private:v{p}") for p in range(5, 0, -1)]
    record_review_batch(d, u, h, 7, rows)
    path = tmp_path/"state.json"
    save_ledger(path, d)
    restored = load_ledger(path)
    progress = review_progress(restored, u, h)
    assert progress["text_pages"] == progress["visual_pages"] == [1,2,3,4,5]
    assert restored["documents"][u]["status"] != "REVIEWED"
    record_attempt(restored, u, dict(sha256=h, pages_total=7, pages_extracted=7, extraction_complete=True))
    assert review_progress(restored, u, h) == progress
    record_attempt(restored, u, dict(sha256="b"*64, pages_total=7))
    assert not review_progress(restored, u, "b"*64)["evidence"]
    save_ledger(path, restored)
    with pytest.raises(RuntimeError, match="stale"):
        save_ledger(path, d)


def test_legacy_certificate():
    d = ledger_with(1)
    u = next(iter(d["documents"]))
    record_attempt(d, u, reviewed())
    assert review_progress(d, u, "a"*64)["text_pages"] == []
    assert d["documents"][u]["status"] == "REVIEWED"


def test_recovered_review_does_not_certify_extraction():
    from sv_atg.review import recover_review_input, attest_review
    d = ledger_with(1)
    d["review_anchor"] = 693
    u = next(iter(d["documents"]))
    sha = "a"*64
    x = dict(sha256=sha, pages_total=1, pages_extracted=0, extraction_complete=False,
             pages=[dict(page=1, status="ERROR", text="")], errors=["page 1: error"])
    y = recover_review_input(x, [dict(page=1, sha256=sha, kind="OCR", recovered_text="secret",
                                     reviewer="person", evidence_ref="proof")])
    a = dict(sha256=sha, reviewed_pages=[1], visual_pages_reviewed=[1], reviewer="person",
             evidence_ref="ref", status="IRRELEVANT", acts=[])
    record_attempt(d, u, {**y, **attest_review(y, a)})
    assert advance_checkpoint(d, "review", "693")
    assert not advance_checkpoint(d, "extraction", "693")
    assert d["documents"][u]["versions"][sha]["errors"] == x["errors"]
    assert "secret" not in str(d)
    record_attempt(d, u, x)
    assert d["documents"][u]["status"] == "REVIEWED"
    assert d["documents"][u]["versions"][sha]["recovery"][0]["evidence_ref"] == "proof"


def test_new_visual_gap_after_recovery_reopens_same_hash():
    from sv_atg.review import recover_review_input, attest_review
    d = ledger_with(1)
    d["review_anchor"] = 693
    u = next(iter(d["documents"]))
    sha = "a"*64
    x = dict(sha256=sha, pages_total=2, pages_extracted=1, extraction_complete=False,
             pages=[dict(page=1, status="TEXT", text="body"), dict(page=2, status="ERROR", text="")],
             errors=["page 2: error"])
    y = recover_review_input(x, [dict(page=2, sha256=sha, kind="OCR", recovered_text="secret",
                                     reviewer="person", evidence_ref="proof")])
    a = dict(sha256=sha, reviewed_pages=[1,2], visual_pages_reviewed=[2], reviewer="person",
             evidence_ref="ref", status="IRRELEVANT", acts=[])
    record_attempt(d, u, {**y, **attest_review(y, a)})
    assert advance_checkpoint(d, "review", "693")
    fresh = dict(sha256=sha, pages_total=2, pages_extracted=2, extraction_complete=True,
                 visual_review_required=[2], errors=[])
    record_attempt(d, u, fresh)
    assert d["documents"][u]["status"] == "REVIEWED"
    record_attempt(d, u, dict(fresh, visual_review_required=[1,2],
                              page_visual_observations=[dict(page=1, image_error=True)]))
    assert d["documents"][u]["status"] == "REVIEW_PENDING"
    assert not advance_checkpoint(d, "review", "693")
    v = d["documents"][u]["versions"][sha]
    assert v["recovery_errors"] == x["errors"] and v["recovery_attestation"]["visual_pages_reviewed"] == [2]
    assert v["recovery"][0]["evidence_ref"] == "proof"
