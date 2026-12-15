"""Pure policy and durable-intent delivery. Provider adapters are explicit."""
import hashlib,json
IDENTITY=("contest","cargo","type","internal_date","act_id","material_change")
def event_key(act:dict)->str:
    if any(not act.get(k) for k in IDENTITY):raise ValueError("incomplete identity")
    raw=json.dumps([str(act[k]).strip().casefold() for k in IDENTITY],ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()
def decide_actions(run:dict,ledger:dict)->list[dict]:
    rid=run.get("run_id")
    if not rid or run.get("persistence")!="SAVED":return []
    if ledger.get("last_policy_run")==rid:return []
    ledger["last_policy_run"]=rid
    actions=[];outbox=ledger.setdefault("outbox",{})
    health=ledger.setdefault("incident",{"consecutive":0,"opened":False,"sequence":0})
    healthy=(run.get("coverage")=="VERIFIED_RECENT" and run.get("recent_coverage_verified") is True)
    def queue(key,kind,act=None):
        if key in outbox:return
        item={"key":key,"type":kind,"status":"QUEUED"}
        if act:item["act"]={k:act[k] for k in IDENTITY}
        outbox[key]=item;actions.append(dict(item))
    pending=ledger.setdefault("pending_events",{})
    # Capture verified events even during a degraded run. Release only after
    # an authoritative healthy receipt; a reviewed document may never be read again.
    for a in run.get("acts",[]):
        if a.get("verified") is not True or a.get("historical") is not False or a.get("contest")!="02/2026" or a.get("cargo")!="ATG":continue
        try:key=event_key(a)
        except ValueError:continue
        if key not in outbox:pending[key]={k:a[k] for k in IDENTITY}
    if not healthy:
        health["consecutive"]+=1
        if health["consecutive"]>=2 and not health["opened"]:
            health["sequence"]+=1;health["opened"]=True
            queue(f"incident:{health['sequence']}:failure","OPERATIONAL_FAILURE")
        return actions
    if health["opened"]:
        queue(f"incident:{health['sequence']}:recovery","RECOVERY")
    health["opened"]=False;health["consecutive"]=0
    for key,a in list(pending.items()):
        queue(key,"CONTEST_ALERT",a)
        if key in outbox:pending.pop(key,None)
    return actions
def deliver(outbox:dict,send,lookup,persist=None)->dict:
    o=dict(outbox)
    def confirmed(r):return isinstance(r,dict) and r.get("confirmed") is True and bool(r.get("message_id"))
    def durable(x):
        if not callable(persist):return False
        try:return persist(dict(x)) is True
        except Exception:return False
    if o.get("status")=="SENT":return o
    if o.get("status")=="UNKNOWN":
        try:r=lookup(o["key"])
        except Exception:return o
        if confirmed(r):
            sent={**o,"status":"SENT","message_id":r["message_id"]}
            return sent if durable(sent) else o
        # Retry only if provider explicitly proves no delivery.
        if not isinstance(r,dict) or r.get("definitely_not_sent") is not True:return o
        failed={**o,"status":"FAILED"}
        if not durable(failed):return o
        o=failed
    if o.get("status") not in ("QUEUED","FAILED"):return o
    intent={**o,"status":"UNKNOWN"}
    if not durable(intent):return o
    try:r=send(dict(intent))
    except Exception:return intent
    if confirmed(r):
        sent={**intent,"status":"SENT","message_id":r["message_id"]}
        return sent if durable(sent) else intent
    if isinstance(r,dict) and r.get("definitely_not_sent") is True:
        failed={**intent,"status":"FAILED"}
        return failed if durable(failed) else intent
    return intent
