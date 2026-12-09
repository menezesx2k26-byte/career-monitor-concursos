from copy import deepcopy
import pytest
from sv_atg.scheduler_evidence import validate_binding, certify_sequence

TASK="synthetic-task"
CODE="a"*40
HASH="b"*64

def valid_slot(h=13):
    def at(m): return f"2026-12-08T{h:02d}:{m}:00+00:00"
    sid=f"slot-{h}"
    chat={"type":"chatgpt","id":f"chat-{h}"}
    receipt=dict(task_id=TASK,scheduled_run_id=sid,scheduled_for=at("50"),chat_ref=chat,trigger="scheduled",run_id=f"shadow-{h}",code_sha=CODE,log_id=f"log-{h}",capture_start=at("51"),capture_end=at("52"),shadow_started_at=at("52"),shadow_finished_at=at("53"),store_revision=h,state_sha256=HASH,dry_run=True,persistence="SAVED",durable_readback=True,coverage="PARTIAL",source_attempts=4,production_sends=0,cost_additional=0)
    scheduler=dict(id=sid,recorded_status="completed",scheduled_for=at("50"),started_at=at("50"),completed_at=at("54"),chat_ref=chat)
    result=dict(run_id=sid,scheduled_for=at("50"),chat_ref=chat,completed_at=at("54"),is_failure_message=False)
    persisted=dict(task_id=TASK,run_id=receipt["run_id"],code_sha=CODE,log_id=receipt["log_id"],capture_start=receipt["capture_start"],capture_end=receipt["capture_end"],shadow_started_at=receipt["shadow_started_at"],shadow_finished_at=receipt["shadow_finished_at"],store_revision=h,state_sha256=HASH,source_attempts=4,summary_revision=h+10,summary_readback=True,durable_readback=True,restore_verified=True,source_log_verified=True,production_sends=0,cost_additional=0,dry_run=True,coverage="PARTIAL")
    return deepcopy(dict(receipt=receipt,last_run=scheduler,latest_result=result,persisted=persisted))

def bound(row): return validate_binding(**row)

def test_valid_slot():
    assert bound(valid_slot())

@pytest.mark.parametrize("section,key,value",[
    ("receipt","log_id",None),
    ("receipt","trigger","manual"),
    ("receipt","scheduled_run_id","previous-slot"),
    ("latest_result","run_id","wrong"),
    ("latest_result","chat_ref",{"type":"chatgpt","id":"wrong"}),
    ("latest_result","scheduled_for","2026-12-08T12:50:00Z"),
    ("last_run","recorded_status","failed"),
    ("latest_result","is_failure_message",True),
    ("persisted","source_log_verified",False),
    ("persisted","log_id","manual-log"),
    ("persisted","durable_readback",False),
    ("persisted","summary_readback",False),
    ("persisted","restore_verified",False),
    ("persisted","state_sha256","c"*64),
    ("persisted","store_revision",99),
    ("persisted","run_id","wrong-shadow"),
    ("persisted","production_sends",1),
    ("persisted","cost_additional",1),
    ("receipt","source_attempts",True),
    ("receipt","source_attempts",0),
    ("receipt","dry_run",False),
    ("receipt","persistence","FAILED"),
])
def test_reject_bad_binding(section,key,value):
    row=valid_slot()
    row[section][key]=value
    assert not bound(row)

@pytest.mark.parametrize("key,value",[
    ("capture_start","2026-12-08T13:49:59+00:00"),
    ("capture_end","2026-12-08T13:54:01+00:00"),
    ("shadow_started_at","2026-12-08T13:55:00+00:00"),
    ("shadow_finished_at","2026-12-08T13:54:01+00:00"),
    ("capture_start","2026-12-08T13:51:00"),
    ("capture_end","2026-12-08T13:50:59+00:00"),
])
def test_timestamps_outside_window(key,value):
    row=valid_slot()
    row["receipt"][key]=row["persisted"][key]=value
    assert not bound(row)

def test_equivalent_utc_offsets():
    row=valid_slot()
    row["latest_result"]["scheduled_for"]="2026-12-08T10:50:00-03:00"
    assert bound(row)

def test_sequence():
    rows=[valid_slot(h) for h in (13,14,15)]
    assert certify_sequence(rows,TASK,CODE)
    assert not certify_sequence([rows[0],rows[0],rows[2]],TASK,CODE)
    assert not certify_sequence([rows[0],rows[1],valid_slot(16)],TASK,CODE)
    assert not certify_sequence(rows,TASK,"c"*40)
    assert not certify_sequence(rows,"other-task",CODE)
    for k,v in [("production_sends",1),("cost_additional",1),("store_revision",99),("code_sha","c"*40)]:
        bad=deepcopy(rows)
        bad[1]["receipt"][k]=bad[1]["persisted"][k]=v
        assert not certify_sequence(bad,TASK,CODE)
    bad=deepcopy(rows)
    bad[1]["receipt"]["run_id"]=bad[1]["persisted"]["run_id"]=bad[0]["receipt"]["run_id"]
    assert not certify_sequence(bad,TASK,CODE)

def test_missing_or_wrong_shape():
    assert not validate_binding({}, {}, {}, {})
    assert not validate_binding(None,None,None,None)
    assert not certify_sequence(None,TASK,CODE)
    assert not certify_sequence([{}]*3,TASK,CODE)


def test_existing_chat_reuse_is_valid():
    rows=[valid_slot(h) for h in (13,14,15)]
    for row in rows:
        for key in ("receipt","last_run","latest_result"):
            row[key]["chat_ref"]={"type":"chatgpt","id":"same-existing-chat"}
    assert certify_sequence(rows,TASK,CODE)

def test_coverage_must_match_persisted():
    row=valid_slot()
    row["persisted"]["coverage"]="DEGRADED"
    row["receipt"]["coverage"]="VERIFIED_RECENT"
    assert not bound(row)

def test_missing_persisted_coverage():
    row=valid_slot()
    row["persisted"].pop("coverage",None)
    assert not bound(row)

def test_zulu_scheduler_slot_is_accepted():
    rows=[valid_slot(h) for h in (13,14,15)]
    for row in rows:
        for k in ("receipt","last_run","latest_result"):
            row[k]["scheduled_for"]=row[k]["scheduled_for"].replace("+00:00","Z")
    assert certify_sequence(rows,TASK,CODE)

def test_scheduler_may_start_before_nominal_slot():
    row=valid_slot()
    row["last_run"]["started_at"]="2026-12-08T13:39:00+00:00"
    for key,value in {
        "capture_start":"2026-12-08T13:40:00+00:00",
        "capture_end":"2026-12-08T13:41:00+00:00",
        "shadow_started_at":"2026-12-08T13:41:00+00:00",
        "shadow_finished_at":"2026-12-08T13:42:00+00:00",
    }.items():
        row["receipt"][key]=row["persisted"][key]=value
    row["last_run"]["completed_at"]=row["latest_result"]["completed_at"]="2026-12-08T13:43:00+00:00"
    assert bound(row)

def test_duplicate_capture_log_rejected():
    rows=[valid_slot(h) for h in (13,14,15)]
    rows[1]["receipt"]["log_id"]=rows[1]["persisted"]["log_id"]=rows[0]["receipt"]["log_id"]
    assert not certify_sequence(rows,TASK,CODE)
