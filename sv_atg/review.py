"""Conservative candidate extraction. Legal certification requires explicit review."""
import re,unicodedata,hashlib
def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD",s.lower()) if not unicodedata.combining(c))
CONTEST=re.compile(r"concurso\s+publico(?:\s+edital)?[^\d\n]{0,25}(\d{2,3}/\d{4})",re.I)
CARGO=re.compile(r"assistente[-\s]+tecnico\s+de\s+gestao",re.I)
RANK=re.compile(r"\b(\d+)\s*[º°o”]?\s*(PCD|NNA|AC)?\b",re.I)
def name_key(value):
    normalized=re.sub(r"[^a-z0-9 ]","",fold(value))
    return hashlib.sha256(" ".join(normalized.split()).encode()).hexdigest()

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
            name=re.split(r"\s+\d{3}[Xx*]{3,}|\s+\d{1,4}/\d{4}",tail[rank.end():].strip(),maxsplit=1)[0]
            result["acts"].append({"name_key":name_key(name),"type":kind,"contest":"02/2026","cargo":"ATG","rank":int(rank[1]),"modality":(rank[2] or "GERAL").upper(),"pages":[p["page"]],"source_hash":extraction.get("sha256"),"legal_effect":"CALL_CANDIDATE","verified":False})
    for p in extraction.get("pages",[]):
        blocks=re.split(r"(?i)(?=PORTARIA\s+N[.º°o\s]*[0-9])",p.get("text",""))
        for block in blocks:
            normalized=fold(block)
            m=re.match(r"portaria\s+n[.oº°\s]*([0-9.]+/seges/\d{4})",normalized,re.I)
            if not m:continue
            # Only a single clause joining exoneration and cargo, not page-wide keyword co-occurrence.
            for clause in re.split(r"(?m)\n(?=\s*(?:[IVX]+\s*[–-]|Registre-se))",block):
                c=fold(clause)
                if re.search(r"\bexonerar\b",c) and CARGO.search(c):
                    result["acts"].append({"type":"EXONERACAO","cargo":"ATG","contest":None,"rank":None,"modality":None,"pages":[p["page"]],"act_id":m[1],"source_hash":extraction.get("sha256"),"legal_effect":"EXONERATION_CANDIDATE","verified":False})
    if result["acts"]:result["status"]="PERTINENT"
    return result

def attest_review(extraction:dict,attestation:dict)->dict:
    pending={"status":"NEEDS_REVIEW","acts":[],"review_complete":False}
    if not extraction.get("extraction_complete") or attestation.get("sha256")!=extraction.get("sha256"):return pending
    if sorted(set(attestation.get("reviewed_pages",[])))!=list(range(1,extraction.get("pages_total",0)+1)):return pending
    if not attestation.get("reviewer") or not attestation.get("evidence_ref"):return pending
    if not set(extraction.get("visual_review_required",[])).issubset(attestation.get("visual_pages_reviewed",[])):return pending
    status=attestation.get("status");acts=attestation.get("acts",[])
    if status not in ("IRRELEVANT","PERTINENT") or (status=="IRRELEVANT" and acts) or (status=="PERTINENT" and not acts):return pending
    required=("contest","cargo","type","internal_date","act_id","material_change","legal_effect")
    if any(a.get("verified") is not True or a.get("source_hash")!=extraction["sha256"] or any(not a.get(k) for k in required) or a.get("contest")!="02/2026" or a.get("cargo")!="ATG" or not isinstance(a.get("historical"),bool) for a in acts):return pending
    return {"status":status,"acts":acts,"review_complete":True,"review_evidence_ref":attestation["evidence_ref"]}

