"""Conservative candidate extraction. Legal certification requires explicit review."""
import re,unicodedata
def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD",s.lower()) if not unicodedata.combining(c))
CONTEST=re.compile(r"concurso\s+publico(?:\s+edital)?[^\d\n]{0,25}(\d{2,3}/\d{4})",re.I)
CARGO=re.compile(r"assistente[-\s]+tecnico\s+de\s+gestao",re.I)
RANK=re.compile(r"\b(\d+)\s*[º°o”]?\s*(PCD|NNA|AC)?\b",re.I)
def review_document(extraction:dict,policy:dict)->dict:
    result={"status":"NEEDS_REVIEW","acts":[],"review_complete":False}
    if not extraction.get("extraction_complete"):return result
    contest=None;kind=None;dates=[]
    for p in extraction.get("pages",[]):
        for original in p.get("text","").splitlines():
            line=fold(original)
            m=CONTEST.search(line)
            if m:contest=m[1];kind=None
            if re.search(r"\bconvocacao\s+(?:dia|para)",line):kind="CONVOCACAO"
            if not contest or contest not in ("02/2026","002/2026"):continue
            cargo=CARGO.search(line)
            if not cargo:continue
            if re.search(r"prorrogacao|intimacao|designacao|promocao|aposentadoria",line):continue
            if kind!="CONVOCACAO":continue
            tail=original[cargo.end():].strip()
            rank=RANK.match(tail)
            if not rank or "convocado(a) na vaga" in line:continue
            result["acts"].append({"type":kind,"contest":"02/2026","cargo":"ATG","rank":int(rank[1]),"modality":(rank[2] or "GERAL").upper(),"pages":[p["page"]],"source_hash":extraction.get("sha256"),"legal_effect":"CALL_CANDIDATE","verified":False})
    if result["acts"]:result["status"]="PERTINENT"
    return result
