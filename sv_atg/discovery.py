"""Discover public official links; relevance is a later gate."""
import re
from urllib.parse import urljoin,urlsplit,urlunsplit,parse_qs
from bs4 import BeautifulSoup
BASE="https://www.saovicente.sp.gov.br"
BOM_INDEX=BASE+"/transparencia/bom"
CONTEST=BASE+"/institucional/concursos/concurso-no-02-2026"
CALLS=BASE+"/institucional/concursos/convocacoes/convocacao-concursos-de-2026"
IBAM="https://www.ibamsp-concursos.org.br/informacoes/134/"
CLASSIFICATION=CONTEST+"/23-edital-de-divulgacao-da-classificacao-final-cp-02-2026.pdf"
HOSTS={"www.saovicente.sp.gov.br","saovicente.sp.gov.br","www.ibamsp-concursos.org.br","ibamsp-concursos.org.br","anexos-r2.selecao.net.br","anexos.cdn.selecao.net.br"}
def allowed(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.hostname in HOSTS and not p.username and not p.password and p.port in (None,443)
def canonical_pdf_url(url: str)->str:
    p=urlsplit(url);path=p.path
    for suffix in ("/@@download/file","/view"):
        if path.lower().endswith(".pdf"+suffix):
            path=path[:-len(suffix)];break
    return urlunsplit((p.scheme,p.netloc,path,p.query,""))
def discover_links(html: str,page_url: str)->list[dict]:
    found={}
    for a in BeautifulSoup(html,"html.parser").select("a[href]"):
        raw=urljoin(page_url,a["href"])
        if not allowed(raw):continue
        url=canonical_pdf_url(raw);path=urlsplit(url).path
        title=a.get_text(" ",strip=True)
        landing=re.search(r"/transparencia/bom/boletim-oficial-do-municipio-edicao-(\d+)(?:-(extra(?:-\d+)?|suplementar))?",path,re.I)
        if not path.lower().endswith(".pdf"):
            if landing:
                found[url]={"url":url,"title":title,"source":page_url,"edition":int(landing[1]),"variant":landing[2] or "","document_kind":"landing"}
            continue
        m=re.search(r"bom-edicao-(\d+)(?:-([a-z]+(?:-\d+)?|\d+))?-versaoimpressao(?:-\d+)?\.pdf$",path,re.I)
        found[url]={"url":url,"title":a.get_text(" ",strip=True),"source":page_url,"edition":int(m[1]) if m else None,"variant":(m[2] or "") if m else "","document_kind":"pdf"}
    return list(found.values())
def discover_pagination(html,page_url):
    found=set()
    for a in BeautifulSoup(html,"html.parser").select("a[href]"):
        u=urljoin(page_url,a["href"]);p=urlsplit(u);base=urlsplit(page_url)
        params=parse_qs(p.query)
        if allowed(u) and p.path==base.path and p.hostname==base.hostname:
            if any(k in params and params[k]!=["0"] for k in ("b_start:int","b_start","page")):
                found.add(urlunsplit((p.scheme,p.netloc,p.path,p.query,"")))
    return sorted(found)
def variant_candidates(base:str,edition:int,known_variants:tuple[str,...]=())->list[str]:
    variants=("", "extra","extra-1","extra-2","extra-3","suplementar",*known_variants)
    return [base.rstrip("/")+"/bom-edicao-"+str(edition)+("-"+v if v else "")+"-versaoimpressao.pdf" for v in dict.fromkeys(variants) if not v or re.fullmatch(r"(?:extra|suplementar)(?:-\d+)?",v)]
