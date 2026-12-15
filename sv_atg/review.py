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
    sha = extraction.get("sha256")
    total = extraction.get("pages_total")
    if not _present(sha) or attestation.get("sha256") != sha or type(total) is not int or total < 1:
        return pending
    recovered = extraction.get("extraction_complete") is not True
    if recovered:
        extraction = recover_review_input(extraction, extraction.get("recovery", []))
        if not extraction["review_input_complete"]:
            return pending
    for key in ("reviewed_pages", "visual_pages_reviewed"):
        pages = attestation.get(key, [])
        if not isinstance(pages, list) or any(type(n) is not int or not 1 <= n <= total for n in pages):
            return pending
        if len(set(pages)) != len(pages):
            return pending
    if len(attestation.get("reviewed_pages", [])) != total:
        return pending
    if not all(_present(attestation.get(k)) for k in ("reviewer", "evidence_ref")):
        return pending
    if not set(extraction.get("visual_review_required", [])).issubset(attestation.get("visual_pages_reviewed", [])):
        return pending
    status=attestation.get("status");acts=attestation.get("acts",[])
    if status not in ("IRRELEVANT","PERTINENT") or (status=="IRRELEVANT" and acts) or (status=="PERTINENT" and not acts):return pending
    required=("contest","cargo","type","internal_date","act_id","material_change","legal_effect")
    if any(a.get("verified") is not True or a.get("source_hash")!=extraction["sha256"] or any(not a.get(k) for k in required) or a.get("contest")!="02/2026" or a.get("cargo")!="ATG" or not isinstance(a.get("historical"),bool) for a in acts):return pending
    result = dict(status=status, acts=acts, review_complete=True, review_evidence_ref=attestation["evidence_ref"])
    result["visual_pages_reviewed"] = list(attestation.get("visual_pages_reviewed", []))
    if recovered:
        result["recovery_attestation"] = {k: attestation[k] for k in (
            "sha256", "reviewed_pages", "visual_pages_reviewed", "reviewer", "evidence_ref", "status")}
    return result


def _present(value):
    return isinstance(value, str) and bool(value.strip())


def recover_review_input(extraction: dict, recovered: list[dict]) -> dict:
    from copy import deepcopy
    result = deepcopy(extraction)
    result.update(review_input_complete=False, recovery=[])
    total = result.get("pages_total")
    pages = result.get("pages", [])
    if type(total) is not int or total < 1 or len(pages) != total:
        return result
    missing = set()
    for i, page in enumerate(pages, 1):
        if type(page.get("page")) is not int or page["page"] != i:
            return result
        if page.get("status") != "TEXT" or not _present(page.get("text")):
            missing.add(i)
    result["visual_review_required"] = sorted(missing.union(result.get("visual_review_required", [])))
    if not isinstance(recovered, list) or not _present(result.get("sha256")):
        return result
    if not missing:
        result["review_input_complete"] = result.get("extraction_complete") is True and not recovered
        return result
    if result.get("extraction_complete") is not False or result.get("pages_extracted", total-len(missing)) != total-len(missing):
        return result
    for row in recovered:
        n = row.get("page") if isinstance(row, dict) else None
        if type(n) is not int or n not in missing or row.get("sha256") != result["sha256"]:
            return result
        if not all(_present(row.get(key)) for key in ("reviewer", "evidence_ref")):
            return result
        text = row.get("recovered_text")
        if row.get("kind") == "VERIFIED_BLANK":
            if not isinstance(text, str) or text.strip():
                return result
        elif row.get("kind") not in ("OCR", "VISUAL_TRANSCRIPTION") or not _present(text):
            return result
        missing.remove(n)
        result["recovery"].append(deepcopy(row))
    result["review_input_complete"] = not missing
    return result


def attestation_from_progress(extraction, progress, reviewer, evidence_ref, status, acts):
    from .ledger import _progress
    sha, total = extraction.get("sha256"), extraction.get("pages_total")
    if progress.get("sha256") != sha or progress.get("pages_total", total) != total:
        return {}
    try:
        rows = []
        for key, row in progress["evidence"].items():
            n = int(key)
            if str(n) != key or row.get("page", n) != n:
                return {}
            rows.append(dict(row, page=n))
        canonical = _progress(sha, total, rows)
    except (AttributeError, KeyError, ValueError, TypeError):
        return {}
    if any(progress.get(k) != canonical[k] for k in ("text_pages", "visual_pages")):
        return {}
    return dict(sha256=sha, reviewer=reviewer, evidence_ref=evidence_ref, status=status,
                acts=acts, reviewed_pages=canonical["text_pages"],
                visual_pages_reviewed=canonical["visual_pages"])
