import pytest
from sv_atg.ledger import new_ledger, register_document, save_ledger, load_ledger
from sv_atg.host_bridge import pack, unpack, restore, receipt_sequence
NOW="2026-12-01T15:00:00+00:00"
def test_roundtrip(tmp_path):
    d=new_ledger()
    register_document(d,{"url":"https://example.gov.br/a.pdf","edition":693},NOW)
    save_ledger(tmp_path/"a.json",d)
    e=pack(d)
    assert unpack(e)==d
    restore(e,tmp_path/"b.json")
    assert load_ledger(tmp_path/"b.json")==d
    with pytest.raises(FileExistsError):restore(e,tmp_path/"b.json")
def test_bad_hash_and_mode():
    e=pack(new_ledger())
    for bad in [{**e,"sha256":"0"*64},{**e,"mode":"production"},{**e,"revision":1}]:
        with pytest.raises(ValueError):unpack(bad)
def test_bad_schema():
    with pytest.raises(ValueError):pack({"schema":1})
def test_scheduler_receipts():
    def r(h):
        return {"scheduled_run_id":f"s-{h}","run_id":f"r-{h}","task_id":"task","code_sha":"a"*40,
        "scheduled_for":f"2026-12-01T{h}:50:00+00:00","trigger":"scheduled","dry_run":True,
        "persistence":"SAVED","durable_readback":True,"store_revision":int(h),"state_sha256":"b"*64,
        "source_attempts":3,"production_sends":0,"cost_additional":0,"coverage":"PARTIAL"}
    rows=[r("13"),r("14"),r("15")]
    assert receipt_sequence(rows,"task","a"*40)
    assert not receipt_sequence([rows[0],{**rows[1],"trigger":"manual"},rows[2]],"task","a"*40)
    assert not receipt_sequence([rows[0],rows[0],rows[2]],"task","a"*40)
    assert not receipt_sequence([rows[0],{**rows[1],"durable_readback":False},rows[2]],"task","a"*40)
    assert not receipt_sequence([{"recorded_status":"completed"}]*3,"task","a"*40)


def test_optional_progress():
    from sv_atg.ledger import record_attempt, record_review_batch
    d, h = new_ledger(), "a"*64
    register_document(d, {"url":"u"}, NOW)
    record_attempt(d, "u", dict(sha256=h, pages_total=1))
    record_review_batch(d, "u", h, 1, [dict(page=1, text_review_ref="t")])
    assert unpack(pack(d)) == d
    d["documents"]["u"]["versions"][h]["review_progress"]["text_pages"] = [2]
    with pytest.raises(ValueError):
        pack(d)
