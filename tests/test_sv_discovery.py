from sv_atg.discovery import *
def test_bom():
    u=BOM_INDEX+"/bom-edicao-707-extra-2-versaoimpressao.pdf/view"
    d=discover_links(f'<a href="{u}">Boletim</a><a href="https://evil.invalid/a.pdf">PDF</a>', BOM_INDEX)
    assert len(d)==1 and d[0]["edition"]==707 and d[0]["variant"]=="extra-2"
def test_view():
    assert canonical_pdf_url("https://www.saovicente.sp.gov.br/a.pdf/view")=="https://www.saovicente.sp.gov.br/a.pdf"
    assert canonical_pdf_url("https://www.saovicente.sp.gov.br/a.pdf/@@download/file")=="https://www.saovicente.sp.gov.br/a.pdf"
def test_variants():
    u=variant_candidates(BOM_INDEX,707,("extra-4",))
    assert len(u)==7 and any("707-extra-4-" in x for x in u)
def test_generic_collective():
    u="https://www.saovicente.sp.gov.br/institucional/concursos/convocacoes/convocacao-dias-02-e-03-de-dezembro-de-2026.pdf/view"
    assert discover_links(f'<a href="{u}">Convocação</a>',BOM_INDEX)[0]["url"]==u[:-5]
def test_pagination():
    assert discover_pagination('<a href="?b_start:int=20">2</a><a href="https://evil.invalid/?b_start:int=40">3</a>',BOM_INDEX)==[BOM_INDEX+"?b_start:int=20"]
