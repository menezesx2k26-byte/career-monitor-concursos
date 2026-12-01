from sv_atg.delivery import decide_actions,deliver,event_key
from sv_atg.ledger import new_ledger
def act(**kw):
    return {"contest":"02/2026","cargo":"ATG","type":"CONVOCACAO","internal_date":"2026-11-25","act_id":"PORTARIA-EXAMPLE","material_change":"batch-1","verified":True,"historical":False,**kw}
def run(i,coverage="VERIFIED_RECENT",acts=None):
    return {"run_id":str(i),"coverage":coverage,"persistence":"SAVED","recent_coverage_verified":coverage=="VERIFIED_RECENT","acts":acts or []}
def test_reconfirmed_act_silent():
    d=new_ledger();a=act();d["outbox"][event_key(a)]={"status":"SENT"}
    assert decide_actions(run(1,acts=[a]),d)==[]
    assert decide_actions(run(2,acts=[act(historical=True)]),d)==[]
def test_mirror_dedup():
    d=new_ledger();a=act(source_url="https://example.gov.br/a")
    assert len(decide_actions(run(1,acts=[a,act(source_url="https://mirror.gov.br/a")]),d))==1
def test_two_failures_one_notice_and_recovery():
    d=new_ledger();actions=[]
    for i,c in enumerate(["DEGRADED","DEGRADED","DEGRADED","VERIFIED_RECENT","VERIFIED_RECENT"]):
        actions.extend(decide_actions(run(i,c),d))
    assert [x["type"] for x in actions]==["OPERATIONAL_FAILURE","RECOVERY"]
def test_same_run_not_counted_twice():
    d=new_ledger();r=run(1,"DEGRADED")
    assert decide_actions(r,d)==[] and decide_actions(r,d)==[]
def test_degraded_no_contest_alert():
    assert decide_actions(run(1,"PARTIAL",[act()]),new_ledger())==[]
def test_unknown_send_not_repeated():
    calls=[]
    result=deliver({"status":"UNKNOWN","key":"abc"},lambda x:calls.append(x),lambda x:None)
    assert result["status"]=="UNKNOWN" and calls==[]
def test_confirmed_send_requires_durable_intent():
    writes=[];calls=[]
    def persist(o):writes.append(dict(o));return True
    def send(o):
        assert writes[-1]["status"]=="UNKNOWN";calls.append(o);return {"confirmed":True,"message_id":"synthetic"}
    r=deliver({"key":"abc","status":"QUEUED"},send,lambda x:None,persist)
    assert r["status"]=="SENT" and len(calls)==1 and writes[-1]["status"]=="SENT"
def test_persist_failure_prevents_send():
    calls=[]
    r=deliver({"key":"abc","status":"QUEUED"},lambda x:calls.append(x),lambda x:None,lambda x:False)
    assert r["status"]=="QUEUED" and not calls
def test_lost_ack_reconciled():
    writes=[]
    def persist(o):writes.append(dict(o));return True
    def send(o):raise TimeoutError()
    r=deliver({"key":"abc","status":"QUEUED"},send,lambda x:None,persist)
    assert r["status"]=="UNKNOWN"
    r=deliver(r,lambda x: (_ for _ in ()).throw(AssertionError("duplicate")),lambda x:{"confirmed":True,"message_id":"synthetic"},persist)
    assert r["status"]=="SENT"

def test_confirmed_act_survives_partial_to_healthy():
    d=new_ledger();a=act()
    assert decide_actions(run(1,"PARTIAL",[a]),d)==[]
    assert len(d["pending_events"])==1
    actions=decide_actions(run(2,"VERIFIED_RECENT",[]),d)
    assert [x["type"] for x in actions]==["CONTEST_ALERT"]
    assert decide_actions(run(3,"VERIFIED_RECENT",[]),d)==[]
