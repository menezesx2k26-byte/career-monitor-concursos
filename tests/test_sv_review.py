from sv_atg.review import review_document
from sv_atg.reconcile import reconcile_rank
def extraction(text):
    return {"sha256":"a"*64,"extraction_complete":True,"pages":[{"page":1,"text":text,"status":"TEXT"}],"pages_total":1,"pages_extracted":1}
def test_cross_section():
    x=review_document(extraction("CONCURSO PÚBLICO EDITAL N.º 02/2026\nConvocação Agente de Trânsito\nCONCURSO PÚBLICO EDITAL N.º 02/2025\nConvocação Assistente-Técnico de Gestão"),{})
    assert x["status"]!="PERTINENT"
def test_scope_and_rank():
    x=review_document(extraction("CONCURSO PÚBLICO EDITAL N.º 02/2026\nCONVOCAÇÃO DIA 03/12/2026\nAssistente-Técnico de Gestão 86º CANDIDATO FICTICIO 1294/2026\nAssistente-Técnico de Gestão 6º PCD CANDIDATO FICTICIO\nSão Vicente, 25 de novembro de 2026."),{})
    assert x["status"]=="PERTINENT" and x["acts"][0]["rank"]==86
    assert {a["modality"] for a in x["acts"]}=={"GERAL","PCD"}
    assert not x["review_complete"]
def test_extension_no_vacancy():
    x=review_document(extraction("Concurso Público 02/2026 Assistente Técnico de Gestão\nIntimação de prorrogação de posse"),{})
    assert not any(a.get("legal_effect")=="VACANCY_CONFIRMED" for a in x["acts"])
def test_incomplete():
    x=extraction("x");x["extraction_complete"]=False
    assert review_document(x,{})["status"]=="NEEDS_REVIEW"
def test_rank_non_regression():
    assert reconcile_rank({"rank":86,"verified":True},{"rank":65,"verified":True})["rank"]==86
def test_unverified_and_special_rank():
    a={"rank":86,"verified":True}
    assert reconcile_rank(a,{"rank":99,"verified":False})["rank"]==86
    assert reconcile_rank(a,{"rank":100,"verified":True,"modality":"PCD"})["rank"]==86

def test_atg_exoneration_without_contest_is_candidate():
    x=review_document(extraction("PORTARIA N.º 1.096/SEGES/2026\nRESOLVE:\nI – Exonerar, a pedido, a partir de 5 de outubro de 2026, CANDIDATO FICTICIO, do\ncargo de Assistente-Técnico de Gestão.\nII – Revogar a portaria anterior."),{})
    assert any(a["type"]=="EXONERACAO" and not a["verified"] for a in x["acts"])
    assert not x["review_complete"]

def test_attestation_requires_all_pages_and_exact_hash():
    from sv_atg.review import attest_review
    x=extraction("synthetic")
    a={"sha256":"b"*64,"reviewed_pages":[1],"status":"IRRELEVANT","evidence_ref":"private:synthetic","reviewer":"reviewer","acts":[]}
    assert not attest_review(x,a)["review_complete"]
    a["sha256"]=x["sha256"];a["reviewed_pages"]=[]
    assert not attest_review(x,a)["review_complete"]
    a["reviewed_pages"]=[1]
    assert attest_review(x,a)["review_complete"]

def test_verified_call_join_general_classification():
    from sv_atg.reconcile import verify_general_call
    call=extraction("CONCURSO PÚBLICO EDITAL N.º 02/2026\nCONVOCAÇÃO DIA 03/12/2026\nAssistente-Técnico de Gestão 86º CANDIDATO FICTICIO 123XXXXXXXX 1294/2026")
    classification=extraction("86” 12345 CANDIDATO FICTICIO 44,00 9,00 7,00 01/01/2000 Não AC")
    a=review_document(call,{})["acts"][0]
    assert verify_general_call(a,classification,[1])["verified"]
    assert not verify_general_call(a,classification,[])["verified"]
    classification["pages"][0]["text"]="86” 12345 OUTRO CANDIDATO 44,00 9,00 7,00 01/01/2000 Não AC"
    assert not verify_general_call(a,classification,[1])["verified"]

def test_attested_pertinent_event_requires_complete_identity():
    from sv_atg.review import attest_review
    x=extraction("synthetic")
    a={"sha256":x["sha256"],"reviewed_pages":[1],"status":"PERTINENT","evidence_ref":"private:synthetic","reviewer":"reviewer","acts":[{"source_hash":x["sha256"],"internal_date":"2026-11-25","legal_effect":"CALL_CONFIRMED","verified":True}]}
    assert not attest_review(x,a)["review_complete"]


def test_progress_and_recovery():
    from sv_atg.review import recover_review_input, attestation_from_progress, attest_review
    x = dict(extraction("body"), pages_total=2, extraction_complete=False, errors=["page 2: error"])
    x["pages"].append(dict(page=2, status="ERROR", text=""))
    sha = x["sha256"]
    proof = dict(page=2, sha256=sha, kind="VISUAL_TRANSCRIPTION", recovered_text="ato",
                 reviewer="person", evidence_ref="private:proof")
    for bad in [dict(sha256="b"*64), dict(evidence_ref=" "), dict(page=None), dict(recovered_text="")]:
        assert not recover_review_input(x, [{**proof, **bad}])["review_input_complete"]
    assert recover_review_input(x, [dict(proof, kind="VERIFIED_BLANK", recovered_text="")])["review_input_complete"]
    y = recover_review_input(x, [proof])
    assert y["review_input_complete"] and not y["extraction_complete"] and y["visual_review_required"] == [2]
    progress = dict(sha256=sha, text_pages=[1,2], visual_pages=[2],
                    evidence={"1":dict(text_review_ref="t"), "2":dict(text_review_ref="t2", visual_review_ref="v")})
    act = dict(verified=True, source_hash=sha, historical=False, contest="02/2026", cargo="ATG",
               type="CALL", internal_date="2026-11-01", act_id="1", material_change="call", legal_effect="call")
    def attest(p):
        return attestation_from_progress(y, p, "person", "ref", "PERTINENT", [act])
    for change in [dict(sha256="b"*64), dict(visual_pages=[]), dict(evidence={})]:
        assert not attest_review(y, attest({**progress, **change}))["review_complete"]
    assert not attest_review(dict(x, review_input_complete=True), attest(progress))["review_complete"]
    assert attest_review(y, attest(progress))["review_complete"]
