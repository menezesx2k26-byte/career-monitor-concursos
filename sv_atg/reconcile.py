"""Never replace a verified general-list rank by a weaker claim."""
def reconcile_rank(previous:dict,candidate:dict)->dict:
    p=dict(previous)
    if not candidate.get("verified") or candidate.get("modality","GERAL") not in ("GERAL","AC"):
        return p
    if p.get("verified") and candidate.get("rank",0)<p.get("rank",0):
        return {**p,"conflict":True}
    return dict(candidate)
