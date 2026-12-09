import pytest
from sv_atg.external_ci_gate import plan_run, status_from_receipt

REPO = "menezesx2k26-byte/career-monitor-concursos"
SHA = "a"*40
CTX = "ci/external-composio-tests"

def status(state="success", context=CTX):
    return {"context":context, "state":state}

def test_new_sha_and_dedupe():
    assert plan_run(REPO, REPO, SHA, []) == "RUN"
    assert plan_run(REPO, REPO, SHA, [status()]) == "SKIP_SUCCESS"
    assert plan_run(REPO, REPO, SHA, [status("failure"),status()]) == "RUN"
    assert plan_run(REPO, REPO, SHA, [status("pending")]) == "HOLD_PENDING"
    assert plan_run(REPO, REPO, SHA, [status(context="unrelated")]) == "RUN"

@pytest.mark.parametrize("repo,head,sha", [(REPO,"fork/career-monitor-concursos",SHA),("other/repo",REPO,SHA),(REPO,REPO,"main"),(REPO,REPO,"a"*39)])
def test_reject_unapproved_input(repo,head,sha):
    assert plan_run(repo,head,sha,[]) == "REJECT"

def receipt():
    return {"repo":REPO,"sha":SHA,"source":"composio_remote_bash","log_id":"log_synthetic","exit_code":0,"workflows_present":False,"archive_sha_verified":True,"tests":{"python":{"exit_code":0,"passed":118},"node":{"exit_code":0,"passed":7},"self_test":{"exit_code":0,"passed":True}}}

def test_status_pass():
    assert status_from_receipt(receipt(),REPO,SHA) == "success"

@pytest.mark.parametrize("key,value",[("sha","b"*40),("repo","other/repo"),("log_id",""),("source","github_actions"),("workflows_present",True),("archive_sha_verified",False),("exit_code",None)])
def test_invalid_evidence(key,value):
    r=receipt();r[key]=value
    assert status_from_receipt(r,REPO,SHA) == "error"

def test_failure_and_missing_tests():
    r=receipt();r["tests"]["node"]["exit_code"]=1;r["exit_code"]=1
    assert status_from_receipt(r,REPO,SHA) == "failure"
    r=receipt();r["tests"].pop("node")
    assert status_from_receipt(r,REPO,SHA) == "error"
    r=receipt();r["tests"]["python"]["passed"]=0
    assert status_from_receipt(r,REPO,SHA) == "error"

def test_malformed_status_list():
    assert plan_run(REPO,REPO,SHA,None) == "REJECT"
    assert plan_run(REPO,REPO,SHA,[{}]) == "REJECT"
