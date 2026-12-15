# São Vicente ATG: confiabilidade de ponta a ponta — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminar perdas silenciosas, checkpoints regressivos e alertas duplicados, tornando cada rodada ATG rastreável e recuperável.

**Architecture:** Reutilizar o coletor Python e o PR #200 como núcleo documental; separar descoberta, extração, revisão e entrega por um ledger versionado. O agendador atual continua ativo; Worker é detector redundante, não certificador jurídico. Somente promover mudanças de runtime após prova em shadow e decisão explícita de integração.

**Tech Stack:** Python, requests, BeautifulSoup, pypdf, pytest, Cloudflare Worker JS, WATCH_STATE quando provisionado, Composio Remote Bash, Automations, Engram/Drive privado, Gmail.

**Spec:** `docs/superpowers/specs/2026-12-01-sv-monitor-reliability.md`.

## Global Constraints

- Custo adicional zero; sem alteração de cadência, escopo, destinatários ou produção não autorizada.
- Preservar o PR #200 e seus três testes; branch atual `fix/sv-document-discovery-20261201`. Não reabrir o diagnóstico já reproduzido.
- Escopo São Vicente 02/2026 ATG; nenhuma mudança de comportamento dos demais concursos sem regressão demonstrada e autorização.
- Fonte primária antes de alerta; ler todas as páginas, nunca inferir ausência por 404, nem revisão integral por extração.
- Estado privado, sem nomes de candidatos, inscrições, e-mails, credenciais ou tickets temporários no GitHub público. Fixtures sintéticas.
- Sem novidade: silêncio. Falha: cobertura degradada; aviso único após duas rodadas consecutivas; recuperação única. Deduplicar por identidade do ato e entrega, não por texto renderizado.
- Cada tarefa: RED, GREEN, suíte completa, revisão de diff e commit pequeno. Executar sem enviar e-mails reais em teste.
- Não usar o GitHub como scheduler ativo. Confirmar ambiente e deploy efetivos; não fundir/implantar apenas porque o teste local passou.

## Review Focus

1. Link genérico de convocação ou BOM com edital apenas no corpo: descobrir e baixar antes de filtrar (T2).
2. PDF longo com última página ilegível ou erro de extração isolado: nenhuma certificação integral (T3).
3. Décimo terceiro documento novo, timeout e reinício: nenhum documento absorvido pelo baseline ou perdido (T4).
4. Documento coletivo com concurso e cargo em seções diferentes: nenhuma correspondência cruzada ou alerta indevido (T5).
5. Entrega ambígua, duas falhas seguidas, fonte recuperada e scheduler completed sem prova: deduplicar e manter degradação honesta (T7/T8).

## Base e mapa de arquivos

PR #200, head original `9e986f0a1ccf259740b6fe2d29f38c2f62205868`: 10/10 Python e teste live já registrados. Última execução de 01/12 12h19 reportou 692 Extra revisado textualmente; 706 Extra como última publicação/extração, 86º como marco geral. Reconciliar evidência antes de importar; não rebaixar marco. Separar a eventual necessidade de inspeção visual. O plano não registra dados pessoais.

| Arquivo | Responsabilidade |
|---|---|
| monitor.py, config/sources.json | Descoberta, leitura, integração do coletor |
| monitor_runner.py, deep_audit.py | Transportes e auditoria, sem mascarar erro |
| sv_atg/ledger.py | Estado durável versionado e migração |
| sv_atg/discovery.py | Índice paginado e variantes |
| sv_atg/pdf.py | Extração com evidência por página |
| sv_atg/review.py | Revisão por seção e decisão jurídica |
| sv_atg/reconcile.py | Marcos, evidências e origem |
| sv_atg/delivery.py | Outbox, dedup, política de saúde |
| sv_atg/run.py | Orquestração e contrato de execução |
| cloudflare/src/index.js | Saúde do detector; não fingir auditoria de PDF |
| tests/test_sv_*.py | Regressões determinísticas |
| docs/runbooks/sv-atg.md | Operação e rollback, sem segredos |

## Task 0: Baseline e autoridade de runtime

**Files:** README.md, config/sources.json, cloudflare/wrangler.jsonc, cloudflare/src/index.js, monitor.py, monitor_runner.py, deep_audit.py; create docs/runbooks/sv-atg.md.

**Interfaces:** produz inventário com branch/SHA, executor real, agendamentos, storage e rotas autorizadas; nenhum segredo.

- [ ] Revalidar PR #200 e obter worktree isolado (superpowers:using-git-worktrees), sem sobrescrever trabalho concorrente. Registrar SHA e diff.
- [ ] Rodar `python -m pytest -q` e `python monitor.py --self-test`. Esperado no baseline: 10 testes verdes e self-test OK; divergências são investigadas, não ocultadas.
- [ ] Ler /health do Worker pelo endpoint efetivamente configurado e o status do agendador por Automations peek; verificar binding e freshness, sem inferir saúde pelo cron. Se inacessível, marcar componente não verificado.
- [ ] Recuperar evidência 692 Extra e briefing diário, confirmar autoridade privada para ledger (Drive/Engram ou storage já provisionado). Não introduzir novo serviço.
- [ ] Registrar inventário no runbook. Commit `docs: establish SV monitor runtime baseline`.

## Task 1: Ledger e migração sem perda

**Files:** create sv_atg/__init__.py, sv_atg/ledger.py, tests/test_sv_ledger.py; integrate monitor.py/deep_audit.py after tests.

**Interfaces:** `load_ledger(path: Path) -> dict`, `migrate_legacy(old: dict, evidence: list[dict]) -> dict`, `save_ledger(path: Path, ledger: dict) -> None`, `advance_checkpoint(ledger: dict, kind: str, edition: str) -> bool`. Schema v1: documents keyed canonical URL, versions keyed SHA256, discovery, extraction, review and delivery separate; fields run_id, observed_at UTC, source, edition, variant, pages_total, pages_extracted, errors, review status, evidence_ref. Checkpoints publication/extraction/review separate. Status DISCOVERED, FETCH_FAILED, EXTRACTED, REVIEW_PENDING, REVIEWED. Storage writes atomic, serialized; private runtime path configurable, never commit live state.

- [ ] RED:
```python
def test_legacy_discovery_is_not_review():
    d = migrate_legacy({"document_urls": ["https://example.gov.br/a.pdf"]}, [])
    assert d["documents"]["https://example.gov.br/a.pdf"]["status"] == "DISCOVERED"
    assert d["checkpoints"]["review"] is None

def test_review_cannot_skip_gap(ledger_with_gap):
    assert not advance_checkpoint(ledger_with_gap, "review", "694")
    assert ledger_with_gap["checkpoints"]["review"] == "692-extra"
```
  Add round-trip, corrupt-state fail-closed, simultaneous stale-write rejection and preservation of newer verified rank tests.
- [ ] Run `python -m pytest -q tests/test_sv_ledger.py`; expected FAIL before implementation.
- [ ] Implement schema, atomic replace/lock or existing store CAS; legacy URL-only entries remain unreviewed. Import historical checkpoints only with evidence; if missing, preserve prior reported marker separately from certification. Distinguish publication/extraction/review and variant gaps.
- [ ] GREEN targeted + full pytest. Commit `feat: separate SV document evidence and checkpoints`.

## Task 2: Discover and fetch all relevant official links

**Files:** create sv_atg/discovery.py, tests/test_sv_discovery.py; modify config/sources.json and monitor.py for SV-only routing; retain PR #200.

**Interfaces:** `discover_links(html: str, page_url: str) -> list[dict]` (url,title,source,edition,variant); `canonical_pdf_url(url: str) -> str`; `variant_candidates(base: str, edition: int, known_variants: tuple[str,...]) -> list[str]`. Consume T1 ledger. Real HREF precedence; follow only official allowlisted pagination/download links; deterministic variant probes supplementary, not substitute for index.

- [ ] RED:
```python
def test_generic_bom_link_is_discovered(bom_html):
    assert any(d["edition"] == 707 for d in discover_links(bom_html, BOM_INDEX))

def test_plone_view_identity():
    assert canonical_pdf_url("https://www.saovicente.sp.gov.br/a.pdf/view") == "https://www.saovicente.sp.gov.br/a.pdf"

def test_numbered_variants():
    urls = variant_candidates(BOM_INDEX, 707, ("extra-4",))
    assert all(any(f"707{s}-versaoimpressao.pdf" in u for u in urls)
               for s in ("", "-extra", "-extra-1", "-extra-2", "-extra-3", "-extra-4", "-suplementar"))
```
  Add paginated 692 fixture, late extra for 691, no external URL following, redirect identity, municipal item 23 and collective convocation fixture. Record 404 as observation, not permanent absence.
- [ ] Run targeted tests expecting FAIL.
- [ ] Implement index crawl with bounded pages/time and explicit truncation status. Sources: BOM index, contest pages 1/2, general contests, convocations; IBAM separate. HTTP GET after HEAD as needed; record timestamps, status and final URL. No BrowserAct dependency. Keep discovery and legal relevance separate.
- [ ] GREEN targeted/full; live read-only GET real index and confirm December call and BOM links; record only nonpersonal evidence. Commit `fix: discover SV publications before legal filtering`.

## Task 3: Full PDF extraction, integrity and fail-closed page status

**Files:** create sv_atg/pdf.py, tests/test_sv_pdf.py; modify monitor.py, monitor_runner.py, deep_audit.py for SV path.

**Interfaces:** `extract_pdf(body: bytes, content_type: str, url: str) -> dict`: sha256,size,pages_total,pages (1-based page/text/status), extraction_complete, signature_manifest, errors. `pdf_text` compatibility preserved; SV uses structured result, not legacy bool. Consume T2.

- [ ] RED:
```python
def test_error_on_page_121_is_not_complete(pdf_reader_with_error):
    result = extract_pdf(pdf_reader_with_error, "application/pdf", PDF_URL)
    assert result["pages_total"] == 121
    assert result["pages"][-1]["status"] == "ERROR"
    assert not result["extraction_complete"]

def test_html_with_pdf_extension_is_rejected():
    assert not extract_pdf(b"<html>blocked</html>", "text/html", PDF_URL)["extraction_complete"]
```
  Use real synthetic pypdf fixtures for valid PDF, empty/image page, 121 pages and SHA changes; mock reader only for forced exception. Assert blank/scan needs explicit visual review, MIME/magic and page count gates, no truncation silently hidden by compatibility wrapper.
- [ ] Run targeted RED; implement per-page evidence with bounded size/time and explicit incomplete status; return failure instead of partial-success; keep original source URL and signature statement separate from verified cryptographic status.
- [ ] GREEN targeted/full; extract known official BOM/convocation individually and compare existing known hashes, page counts; no alert. Commit `fix: reject incomplete SV PDF extraction`.

## Task 4: Persistent retry queue and sequential backlog

**Files:** modify sv_atg/ledger.py, monitor.py; create tests/test_sv_queue.py.

**Interfaces:** `select_pending(ledger: dict, now: str, budget: int = 12) -> list[str]`; `record_attempt(ledger: dict, url: str, result: dict) -> None`. Recent detection quota plus reserved earliest legal backlog slot. Pending remains until review or explicit justified disposition. Recheck same URL for replacement hash.

- [ ] RED:
```python
def test_thirteenth_document_survives_budget(ledger_with_13_new):
    first = select_pending(ledger_with_13_new, NOW, budget=12)
    for url in first:
        record_attempt(ledger_with_13_new, url, reviewed_result())
    assert len(select_pending(ledger_with_13_new, NOW, budget=12)) == 1

def test_failed_document_retried(ledger_one_pending):
    url = select_pending(ledger_one_pending, NOW)[0]
    record_attempt(ledger_one_pending, url, failed_result())
    assert url in select_pending(ledger_one_pending, NEXT_ROUND)
```
  Add restart/reload, parser migration, stale URL, new hash, fairness/backlog, variant-after-checkpoint and 404 revalidation tests.
- [ ] Run targeted RED; implement queue without legacy baseline swallowing errors/overflow. Reserve at least one slot for earliest pending edition, recent documents prioritized in remaining capacity. Bounded retries; no skip to 694 before 693 audited. Maintain independent checkpoints.
- [ ] GREEN targeted/full; run simulated two-cycle failure and recovery with persistent state; commit `fix: retain failed and deferred documents across runs`.

## Task 5: Legal review, scope and rank reconciliation

**Files:** create sv_atg/review.py, sv_atg/reconcile.py, tests/test_sv_review.py, tests/test_sv_reconcile.py; connect sv_atg/ledger.py.

**Interfaces:** `review_document(extraction: dict, policy: dict) -> dict`: status (PERTINENT, IRRELEVANT, NEEDS_REVIEW), acts (type, internal_date, pages, contest,cargo,modality,rank,legal_effect,source_hash), review_complete. `reconcile_rank(previous: dict, candidate: dict) -> dict`: highest verified current general call, evidence, conflict flag. Human/agent review required for ambiguity and scanned pages; never claim automated legal certification solely from keywords.

- [ ] RED:
```python
def test_cross_section_false_positive(collective_other_contest_pdf):
    assert review_document(collective_other_contest_pdf, ATG_POLICY)["status"] != "PERTINENT"

def test_extension_without_outcome(extension_pdf):
    assert not any(a["legal_effect"] == "VACANCY_CONFIRMED"
                   for a in review_document(extension_pdf, ATG_POLICY)["acts"])

def test_old_rank_never_overwrites_confirmed():
    assert reconcile_rank(verified_rank(86), historical_rank(65))["rank"] == 86
```
  Add PCD/NNA vs general list, 02/2025, transit/inspetor, effective-server promotion, anonymous collective act, ambiguous appointment without edital, and actual call vs possession tests. Assert no count of vacancies based on distance. Missing page or signature uncertainty flags appropriate review status.
- [ ] Run targeted RED; implement section-aware extraction and evidence joins with classification item 23 and earlier confirmed acts; quarantine ambiguity; no personal data in test fixtures. Use public docs only at runtime; store private records privately.
- [ ] GREEN targeted/full; replay 25/11 call and BOM 705/706 and compare approved baseline without sending; reconcile current briefing and evidence 692 before advance. Commit `feat: verify legal scope and reconcile documented ranks`.

## Task 6: Executable orchestration and proof contract

**Files:** create sv_atg/run.py, tests/test_sv_run.py; modify monitor_runner.py, docs/runbooks/sv-atg.md. No production schedule change.

**Interfaces:** `run_once(config: dict, ledger_path: Path, transports: dict, now: str, dry_run: bool = True) -> dict`. Output run_id, started/finished UTC, source attempts, successful/failed routes, PDF evidence, three checkpoints, coverage status, candidates, persistence result. Coverage enum VERIFIED_RECENT, PARTIAL, DEGRADED; legal backlog independent. Adapter callable contracts documented: fetch(url)->response; reconcile()->evidence list; save(state)->receipt. Only allow success if required steps completed.

- [ ] RED:
```python
def test_no_capture_cannot_report_no_news(fake_config, unavailable_transports, tmp_path):
    result = run_once(fake_config, tmp_path / "ledger.json", unavailable_transports, NOW)
    assert result["coverage"] == "DEGRADED"
    assert not result["recent_coverage_verified"]

def test_save_failure_prevents_success(fake_config, failing_store, tmp_path):
    result = run_once(fake_config, tmp_path / "ledger.json", failing_store, NOW)
    assert result["persistence"] == "FAILED"
    assert result["coverage"] != "VERIFIED_RECENT"
```
  Add Composio failure + independent fallback, IBAM 403 + verified municipal mirror, stale cached result, missing reconciliation, bounded route retries and no new PDF but verified fresh index tests.
- [ ] Run RED; implement orchestration using T1–T5, one PDF at a time; native web/Composio are host adapters (not pretend Python can call ChatGPT tools without connector); reconciliation failures remain explicit; route logs and UTC/BRT formatting. CLI `python -m sv_atg.run --dry-run --ledger <private-path>` outputs JSON and nonzero exit on degraded execution, with partial results preserved.
- [ ] GREEN targeted/full; run live dry-run without delivery, record SHA/run_id and compare actual source receipts. No scheduler cutover. Commit `feat: enforce evidence-based SV round completion`.

## Task 7: Outbox, silence and incident handling

**Files:** create sv_atg/delivery.py, tests/test_sv_delivery.py; integrate sv_atg/run.py; reuse existing smtp_alert.py/provider integration only if compatible.

**Interfaces:** `decide_actions(run: dict, ledger: dict) -> list[dict]`; `deliver(outbox: dict, send, lookup) -> dict`. Event key stable across format/source mirrors; normalized contest, cargo, type, date, act identifier and material change. Status QUEUED, SENT, UNKNOWN, FAILED. UNKNOWN requires lookup/reconciliation before retry; no blind resend. Operational incident key separate from contest event.

- [ ] RED:
```python
def test_reconfirmed_old_act_is_silent(ledger_with_sent_act, historical_run):
    assert decide_actions(historical_run, ledger_with_sent_act) == []

def test_two_degraded_rounds_only_one_notice(incident_sequence):
    assert incident_sequence.notification_types == ["OPERATIONAL_FAILURE", "RECOVERY"]

def test_ambiguous_send_not_repeated(outbox_unknown, fake_sender, no_confirmation):
    result = deliver(outbox_unknown, fake_sender, no_confirmation)
    assert result["status"] == "UNKNOWN"
    assert fake_sender.calls == 0
```
  Add confirmed delivery, definitely failed retry, crash after remote send, duplicate via mirror, healthy no-news silence, no contest email on degradation, preservation of existing recipients and scope. Test adapters with fake sends only.
- [ ] Run RED; implement durable outbox with store-before-send, lookup-before-retry, explicit receipt, one incident notice after 2 consecutive insufficient runs, one recovery. Render briefing from validated fields, no inferred values; suppress historic events. Private recipient configuration only.
- [ ] GREEN targeted/full; test dry-run output and no real send. Commit `feat: deduplicate SV alerts and operational incidents`.

## Task 8: Redundant runtime, integration and operational acceptance

**Files:** modify cloudflare/src/index.js, cloudflare/package.json if needed, docs/runbooks/sv-atg.md; create cloudflare/tests/sv-health.test.mjs and tests/test_sv_acceptance.py. Existing Automations task updated only if required and authorized; no duplicate task.

**Interfaces:** Worker remains page-level detector, reports role DETECTOR and last_attempt/last_success/coverage; never marks full legal audit. Python/host run receipts distinguish detected/extracted/reviewed; scheduler completion is not a receipt. Existing private storage authoritative, no public endpoint returning private identities.

- [ ] RED: add Node built-in test:
```js
test("HTML-only run cannot claim legal coverage", () => {
  assert.equal(classifyCoverage({pdfAudited:false, indexOk:true}), "DETECTOR_ONLY");
});
```
  Acceptance tests replay a failed PDF, 13-link queue, cross-section false positive, scheduler completed with missing receipt, two failures and recovery; ensure legacy PG fixtures unaffected. Test stale GitHub watchdog behavior against actual scheduler retirement; no removal until verified config.
- [ ] Run `node --test cloudflare/tests/sv-health.test.mjs` and `python -m pytest -q tests/test_sv_acceptance.py`, expected RED before implementation.
- [ ] Implement health role and explicit receipt validation, without new paid bindings. Verify current Worker binding and deployment owner; if runtime inaccessible, hold production, document exact blocker. Prefer existing private runner; no GitHub Actions scheduler resurrection. Use same schedule and notifications only after gate approval; shadow collector read-only until dedup and migration proven.
- [ ] GREEN Node/Python full suites + self-test; fresh clone exact head, review every diff; run real sources in shadow, simulated failures and recovery; retain private evidence receipts. Reconcile automation prompt, latest durable baseline, Worker status and outbox.
- [ ] Production gate: demonstrate three consecutive actual scheduled executions with receipts (not manual substitutions), coverage status truthful, at least one historical pending edition progressed or specifically evidenced blocked, no duplicate notification, cost zero. If unmet, label production HOLD. Only integrate through existing approved deployment route, no automatic merge. Document rollback to prior SHA/config and preserve ledger/outbox (never erase dedup state). Commit `test: enforce SV monitoring operational acceptance`.

## Definition of Done

- [ ] PR #200 expanded or linked successor reviewed; exact SHA verified, all Python/Node regression tests green; no loss of PG behavior.
- [ ] Live official discovery, full extraction and legal review evidence; latest rank and three checkpoints independently reconciled, no invented progression.
- [ ] Persistent queue survives failure, budget, restart and delayed variant; no silently absorbed document.
- [ ] Legal filters and outbox pass replay, no false/duplicate alert; failure/recovery policy tested.
- [ ] Existing scheduler and Worker roles verified in their real environments; 3 scheduled receipts prove end-to-end; verified private persistence and zero additional cost.
- [ ] Historical backlog from 693 onward reconciled sequentially through latest published edition, or exact unreviewable pages/variants explicitly blocked (do not call historical coverage complete).
- [ ] No production claim without verified deployment and operational receipts; documented rollback and explicit status.

## Execution handoff

Use subagent-driven development for T1–T7 with independent review after each task; T0/T8 require one coordinator because runtime/state changes are shared. Native execution is acceptable if subagents unavailable. Do not execute implementation before review of this plan. The PR stays draft; plan/spec are documentation only. No new alert or production deployment from writing-plans.
