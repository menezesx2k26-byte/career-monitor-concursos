"""Never replace a verified general-list rank by a weaker claim."""
def reconcile_rank(previous:dict,candidate:dict)->dict:
    p=dict(previous)
    if not candidate.get("verified") or candidate.get("modality","GERAL") not in ("GERAL","AC"):
        return p
    if p.get("verified") and candidate.get("rank",0)<p.get("rank",0):
        return {**p,"conflict":True}
    return dict(candidate)


def verify_general_call(act:dict,classification:dict,general_pages:list[int])->dict:
    import re
    from .review import name_key
    out={**act,"verified":False}
    if act.get("type")!="CONVOCACAO" or act.get("modality") not in ("GERAL","AC") or not classification.get("extraction_complete"):return out
    for page in classification.get("pages",[]):
        if page.get("page") not in general_pages:continue
        for line in page.get("text","").splitlines():
            m=re.match(r'^\s*(\d+)[”º°"]\s+\d+\s+(.+?)\s+\d+,\d{2}\s',line)
            if m and int(m[1])==act.get("rank") and name_key(m[2])==act.get("name_key"):
                return {**out,"verified":True,"classification_hash":classification["sha256"],"classification_page":page["page"]}
    return out
