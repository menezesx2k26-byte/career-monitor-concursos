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
