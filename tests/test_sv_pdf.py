from io import BytesIO
from pypdf import PdfWriter
from sv_atg.pdf import extract_pdf
def test_html():
    assert not extract_pdf(b"<html>blocked</html>","text/html","https://example.gov.br/a.pdf")["extraction_complete"]
def test_blank_page():
    p=PdfWriter();p.add_blank_page(width=100,height=100);b=BytesIO();p.write(b)
    r=extract_pdf(b.getvalue(),"application/pdf","https://example.gov.br/a.pdf")
    assert r["pages_total"]==1 and r["pages"][0]["status"]=="NEEDS_VISUAL" and not r["extraction_complete"]
def test_error_page_121(monkeypatch):
    import sv_atg.pdf as m
    class Page:
        def extract_text(self):return "test page"
    class Error:
        def extract_text(self):raise ValueError("bad page")
    class Reader:
        def __init__(self,*a):self.pages=[Page()]*120+[Error()]
    monkeypatch.setattr(m,"PdfReader",Reader)
    r=extract_pdf(b"%PDF-fixture","application/pdf","https://example.gov.br/a.pdf")
    assert r["pages_total"]==121 and r["pages"][-1]["status"]=="ERROR" and not r["extraction_complete"]
def test_hash_changes():
    a=extract_pdf(b"%PDF-bad","application/pdf","https://example.gov.br/a.pdf")
    b=extract_pdf(b"%PDF-other","application/pdf","https://example.gov.br/a.pdf")
    assert a["sha256"]!=b["sha256"] and not a["extraction_complete"]

def test_mixed_text_and_image_requires_visual_attestation(monkeypatch):
    import sv_atg.pdf as m
    from sv_atg.review import attest_review
    class Page:
        images=[object()]
        def extract_text(self):return "text with embedded image"
    class Reader:
        def __init__(self,*a):self.pages=[Page()]
    monkeypatch.setattr(m,"PdfReader",Reader)
    x=extract_pdf(b"%PDF-fixture","application/pdf","https://example.gov.br/a.pdf")
    assert x["extraction_complete"] and x["visual_review_required"]==[1]
    a={"sha256":x["sha256"],"reviewed_pages":[1],"status":"IRRELEVANT","evidence_ref":"private:synthetic","reviewer":"synthetic","acts":[]}
    assert not attest_review(x,a)["review_complete"]
    a["visual_pages_reviewed"]=[1]
    assert attest_review(x,a)["review_complete"]


def test_repeated_header_secondary_act_and_image_error(monkeypatch):
    from types import SimpleNamespace as NS
    header = NS(data=b"header")
    class Broken:
        def extract_text(self): return "body"
        @property
        def images(self): raise ValueError()
    pages = [NS(images=images, extract_text=lambda: "body")
             for images in ([header], [header, NS(data=b"PORTARIA")])]
    monkeypatch.setattr("sv_atg.pdf.PdfReader", lambda _: NS(pages=pages+[Broken()]))
    x = extract_pdf(b"%PDF-fixture", "application/pdf", "url")
    assert x["visual_review_required"] == [1, 2, 3]
    a, b, c = x["page_visual_observations"]
    assert a["image_digests"] == b["image_digests"][:1] and len(b["image_digests"]) == 2
    assert c["image_error"] and c["text_chars"] == 4
