import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import monitor

def test_collective_convocation_is_discovered():
    cfg = json.loads(Path("config/sources.json").read_text())
    source = next(s for s in cfg["sources"] if s["id"] == "sv_convocacoes_2026")
    item = {"href": source["url"] + "/convocacao-dias-02-e-03-de-dezembro-de-2026.pdf/view",
            "title": "Convocação dias 02 e 03 de dezembro de 2026.pdf",
            "context": "Convocação dias 02 e 03 de dezembro de 2026.pdf"}
    assert monitor.discover_document(item, source)

def test_pdf_reads_page_121():
    pages = [SimpleNamespace(extract_text=lambda: "ordinary") for _ in range(120)]
    pages.append(SimpleNamespace(extract_text=lambda: "SENTINEL_PAGE_121"))
    with patch.object(monitor, "PdfReader", return_value=SimpleNamespace(pages=pages)):
        assert "SENTINEL_PAGE_121" in monitor.pdf_text(b"fixture")

def test_pdf_view_fetches_binary():
    url = "https://www.saovicente.sp.gov.br/convocacao.pdf/view"
    response = SimpleNamespace(headers={"content-type": "application/pdf"}, content=b"%PDF-test")
    with patch.object(monitor, "fetch", return_value=response) as fetch, patch.object(monitor, "pdf_text", return_value="convocacao " * 30):
        monitor.inspect_document(url, {"trigger_terms": ["convoca"]})
        fetch.assert_called_once_with(url[:-5], binary=True)
