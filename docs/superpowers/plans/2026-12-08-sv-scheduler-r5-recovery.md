# São Vicente ATG — R5 Scheduler Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Recuperar a execução horária real e demonstrar continuidade durável, sem confundir o status do scheduler, o teste manual ou a extração de PDF com auditoria e entrega.

**Architecture:** Manter a automação ChatGPT como autoridade de coleta e entrega, Composio Remote Bash como transporte principal e o runner Python existente como shadow sem envio. Um verificador independente correlaciona scheduler, log remoto e snapshot privado; o código do shadow permanece fixado até completar o gate. A recuperação do scheduler e a certificação jurídica são gates independentes.

**Tech Stack:** Python, pytest, requests, BeautifulSoup, pypdf, pypdfium2 quando disponível, Composio Remote Bash, Automations peek, Google Docs CAS, Gmail, Engram, Node (regressões existentes).

**Spec:** `docs/superpowers/specs/2026-12-01-sv-monitor-reliability.md`; plano-base `docs/superpowers/plans/2026-12-01-sv-monitor-reliability.md`; runbook `docs/runbooks/sv-atg.md`; protocolo privado R1–R5 salvo na automação existente, autoridade para os detalhes de execução, destinatários e sigilo. Este plano complementa, não substitui, esses contratos.

## Global Constraints

- Custo adicional zero; nenhuma alteração de cadência, destinatários, escopo, gates, política de silêncio ou entrega.
- Escopo único: São Vicente, CP 02/2026, Assistente-Técnico de Gestão. Não modificar outros monitores.
- PROIBIDO executar, reativar, despachar, agendar ou depender de GitHub Actions, hosted/self-hosted runners, inclusive testes, coleta e recuperação.
- GitHub apenas para código/documentação/evidências sanitizadas; verificar ausência de workflows antes de publicar commits. Nenhum merge, deploy, novo Worker, nova automação ou substituição do mecanismo atual.
- PR #200 permanece draft/PRODUCTION_HOLD. Shadow exclusivamente dry_run; zero envios externos; nenhuma promoção automática.
- Não publicar identificadores privados de automação, documentos Drive, nomes, inscrições, endereços de e-mail, credenciais, envelopes ou tickets. Usar fixtures sintéticas.
- Fonte oficial primária, HREFs reais, paginação e variantes, PDF por vez, prova HTTP/MIME/magic/SHA/páginas, revisão global das seções e inspeção visual quando necessária. 404 não comprova ausência.
- Checkpoints de publicação, extração e revisão separados; nunca avançar revisão por keyword screen, nunca regredir marco comprovado.
- CAS obrigatório, requiredRevisionId, revisão do JSON +1, readback semântico, restauração independente para snapshot; conflito: reler/reconciliar uma vez, sem sobrescrever.
- Não contar teste manual, completed, descoberta ou receipt_sequence isolada como slot certificado. Não inventar trigger/ID; campo desconhecido null.
- Silêncio sem novidade; aviso operacional único após duas falhas consecutivas e deduplicação; recuperação única. E-mail somente ato pertinente novo comprovado e não enviado.
- Não pagar nem instalar serviço novo. Web nativa corrobora; diante de falha principal, duas rotas independentes autorizadas com tentativas limitadas.

## Review Focus

1. Scheduler marca completed sem invocação real ou reusa log manual: nenhum slot certificado (T1/T3).
2. Recibo tem ID anterior, chat_ref divergente, horário fora da janela ou snapshot diferente: rejeitar mesmo se a forma for válida (T3).
3. CAS colide ou resposta é sucesso, mas readback diverge/trunca JSON: não contabilizar nem sobrescrever estado concorrente (T2/T3).
4. HTTP 200 é HTML/WAF/cache antigo, PDF tem página faltante ou variante tardia: preservar lacuna; não avançar revisão (T1/T4).
5. Três slots PARTIAL/DEGRADED comprovam continuidade shadow, não saúde jurídica nem autorização de deploy; tentativa de envio ou custo invalida gate (T3/T5).

## Baseline verificável — 08/12/2026

- PR #200 aberto, draft, não merged. Head `fix/sv-document-discovery-20261201` em `a4356478ccdcbbc5ef1e242355bd438a320ee685`; main consultada em `f5f1b78ba74f3c69e8fe2d2322d34daf52818ebb`. Arquivos estáticos dos dois SHAs retornaram HTTP 200 e não continham .github/workflows.
- Automação original ativa, frequência horária no minuto 50. R5 presente no prompt lido de volta; R4 integralmente preservado como sufixo. Último resultado anterior à alteração: completed, mas sem captura comprovada. Ainda não existe slot R5 posterior confirmado nesta inspeção.
- Teste manual R5: quatro índices HTTP 200, BOM 710 de 08/12, PDF HTTP 200, 136 páginas, 12.316.934 bytes, SHA256 `3dd85fb1489f6da9ace573fd52b1c6c924ffa3e871a30d7b93e192f896e6021d`. Log manual guardado privadamente; NÃO usar para aceitação de slot.
- Resumo privado lido em revisão 15: publicação e extração 710 (triagem textual, não revisão jurídica); revisão sequencial 692 Extra, próximo 693; 708/709 requerem extração individual. Snapshot integral em revisão 5, formato sv-atg-shadow-v1, modo shadow. As revisões dos dois documentos são independentes.
- Briefing diário de 08/12 reportou RESEARCH_INCOMPLETE/EMAIL_DELIVERY_FAILED; sem reconciliação suficiente para encerrar lacunas.
- Runbook registra 80 Python + 7 Node e self-test no SHA fixado, segundo evidência anterior. Não alegar nova execução desses testes nesta fase de planejamento.
- Fato demonstrado: transporte manual funciona e scheduler anterior terminou sem prova de execução. Causa interna do encerramento antecipado (orçamento, roteamento, ambiente, modelo, truncamento) permanece hipótese até observação; R5 é intervenção diagnóstica, não correção de plataforma certificada.

## File map

| Path | Responsibility |
|---|---|
| docs/runbooks/sv-atg.md | Runbook operacional e critérios de recuperação (sanitizados) |
| docs/superpowers/specs/2026-12-01-sv-monitor-reliability.md | Contrato existente, não reescrever |
| sv_atg/run.py | Runner dry-run existente, fixado durante gate |
| sv_atg/host_bridge.py | pack/unpack/restore, receipt_sequence (validação de forma apenas) |
| sv_atg/discovery.py, pdf.py, review.py, reconcile.py, ledger.py, delivery.py | Componentes existentes, reutilizar sem refatorar |
| tests/test_sv_host_bridge.py, tests/test_sv_run.py, tests/test_sv_queue.py, tests/test_sv_pdf.py, tests/test_sv_delivery.py | Regressões existentes |
| sv_atg/scheduler_evidence.py (novo, somente verificador offline) | Correlacionar evidência independente, sem acesso de rede ou envio |
| tests/test_sv_scheduler_evidence.py (novo) | Fixtures sintéticas e falhas de correlação |
| Automação e dois Google Docs privados existentes | Autoridade runtime/estado, não são arquivos públicos do repo |

## Task 0: Congelar baseline e comparar contrato

**Files:** read existing spec, plan, runbook, PR #200; modify runbook only for sanitized verification history.
**Interfaces:** baseline = {task_id, schedule, enabled, prompt, code_sha, summary_revision, snapshot_revision, snapshot_hash}; keep private identifiers out of Git.

- [ ] Read Automations peek for monitor and daily briefing; preserve last_run, latest_result and run history with UTC/BRT; compare R5 prefix and R4 suffix, schedule/enabled and recipients. Read both Docs independently; JSON.parse before any mutation.
- [ ] Confirm PR head/code pin and workflow absence on target branches using static archive; if changed, stop publication and reconcile.
- [ ] In isolated Composio directory restore no real data for tests; use exact pinned archive. Run `python -m pytest -q`, `node --test` in cloudflare (reuse existing Node test command from package.json when present), `python monitor.py --self-test`. Expected baseline 80 Python, 7 Node, self-test OK; investigate discrepancy rather than lowering gates. No GitHub runner.
- [ ] Record baseline and known caveats in private checkpoint/runbook; no snapshot rewrite unless actual new evidence. Commit sanitized docs only after checking no workflow can be invoked.
- [ ] Review: baseline reproducible; no state regression; no production side effects.

## Task 1: Provar invocação agendada R5 e fallback

**Files:** existing private automation prompt; `sv_atg/discovery.py`, `sv_atg/pdf.py`, `tests/test_sv_run.py` read-only.
**Interfaces:** capture receipt = {log_id, capture_start, capture_end, index_http, pdf_http, sha256, pages, bytes, route_attempts}; missing fields -> incomplete, never success.

- [ ] Capture next real scheduled run (not manual invocation). Use direct awaited `mcp__Composio__COMPOSIO_REMOTE_BASH_TOOL({command: ...})` and the exact R4 Python bootstrap already in the task, no discovery-only call. Preserve genuine response and UTC timestamps.
- [ ] Verify actual log_id, CAPTURE_START/END, four index results, PDF HTTP and SHA. Continue beyond bootstrap: discover all pages/HREFs, verify official MIME/magic, probe next variants including extra-1/2/3 and supplements; web nativa for corroboration. No fixed latest edition assumption; preserve previous 710 as historical floor.
- [ ] If primary unavailable, execute authorized native web and independent direct HTTP/host route; record actual failures and cache Age. No unverified paid service. If all fail, coverage degraded and deduplicated private receipt; never stop after discovery.
- [ ] Reconcile briefing, Gmail/Engram and private ledger. Failure of one source does not stop research, but marks incomplete reconciliation. No personal details in logs published to repo.
- [ ] If R5 again terminates without call, capture failing scheduled interval and result, compare manual and scheduled tool availability/selection and actual invocation evidence. Do not assume same permissions. Review platform-visible configuration and environment; distinguish no invocation from connector error. Only then propose minimal R6 (e.g. compact executable entrypoint with exact preserved contract); save R5 rollback text privately and compare semantic constraints before any approved prompt change. Do not create a new automation, change cadence, or use another scheduler.
- [ ] Exit: genuine scheduled capture receipt (or explicit blocker and actual fallback attempts). No claim scheduler fixed from manual capture.

## Task 2: Shadow e persistência CAS real

**Files:** `sv_atg/run.py`, `sv_atg/host_bridge.py`, `tests/test_sv_host_bridge.py` unchanged; two existing private Docs.
**Interfaces:** existing pack(d), unpack(e), restore(e,path); CAS outcome = {previous_revision, store_revision, state_sha256, readback_equal, restore_verified, conflict}; only same-slot evidence.

- [ ] Read current envelope and Docs revision ID, validate format/mode/hash; use new private temp directory and the exact pinned code archive. Restore with `python -m sv_atg.host_bridge restore <dir>/ledger.json --envelope <dir>/envelope.json`. Never print envelope in chat or repo.
- [ ] Build reconcile.json using only consulted sources; set ok true only on actual verification. Include general_classification_pages [4,5,6] only if proven.
- [ ] Run `python -m sv_atg.run --dry-run --ledger <dir>/ledger.json --budget 2 --variant-edition 707 --reconciliation <dir>/reconcile.json` exactly as R2, without modifying runtime pin. The separate primary capture handles current editions/variants, not just 707. Exit 2 is expected for incomplete coverage, not a crash; inspect receipt and source attempts.
- [ ] Pack with `python -m sv_atg.host_bridge pack <dir>/ledger.json`; validate envelope revision old+1, schema and hash. Use private Docs batch_update_document with write_control.requiredRevisionId; deleteContentRange 1 to exact last textual endIndex (do not subtract 1) then insertText at 1 in same batch. Do not overwrite if preflight invalid.
- [ ] Read back JSON, compare semantic equality and restore to another new private path. On conflict reload/reconcile once; do not blindly retry. On invalid readback repair only via fresh CAS preserving concurrent state; if unsuccessful mark persistence failed. Never mark readback complete based solely on API success.
- [ ] CAS update summary with actual receipt, code SHA, capture log, state hash, attempts, coverage, three checkpoints, reconciliation, null scheduler IDs until independently bound; retain last three receipts per protocol. Verify readback. Manual recovery uses dedicated manual receipt, not the scheduled slot sequence.
- [ ] Review: no shadow send, no false certification, no loss of pending queue, no downgrade of older proven facts.

## Task 3: Verificador independente de vínculo e gate de três slots

**Files:** create `sv_atg/scheduler_evidence.py`, `tests/test_sv_scheduler_evidence.py`; existing `sv_atg/host_bridge.py` read-only. This verifier is executed separately from the frozen runtime; do not change the pinned shadow SHA in automation.
**Interfaces:** `validate_binding(receipt: dict, last_run: dict, latest_result: dict, persisted: dict) -> bool`; `certify_sequence(rows: list[dict], task_id: str, code_sha: str) -> bool`. Rows contain receipt, scheduler record, result and verified durable evidence. Use existing receipt_sequence for final shape/cadence test, not as substitute for binding.

- [ ] RED: add synthetic tests in tests/test_sv_scheduler_evidence.py with a fixture valid_slot() providing matching task, distinct scheduled_run_id/run_id, matching result chat_ref, scheduled_for, UTC start/end, capture log, summary revision/hash, snapshot revision/hash/readback/restore, zero sends/cost and PARTIAL coverage. Assert valid passes; all following mutations fail.
  - test_completed_without_capture: remove log_id; scheduler completed -> False.
  - test_manual_or_wrong_slot: trigger manual, or scheduler ID from preceding slot -> False.
  - test_result_mismatch: result run_id/chat_ref/scheduled_for mismatch -> False.
  - test_timestamps_outside_window: capture starts before scheduler started_at or finishes after completed_at -> False.
  - test_unverified_store: missing readback or restore verification, mismatching state_sha256, wrong revision -> False.
  - test_sequence: three distinct matching hourly slots with consecutive snapshot revisions pass; duplicate, gap, mixed code_sha, production_sends=1, cost_additional=1 each fail.
- [ ] Run `python -m pytest tests/test_sv_scheduler_evidence.py -q`; expected RED because module absent.
- [ ] Implement validate_binding: require last_run.id == latest_result.run_id == receipt.scheduled_run_id, same chat_ref and scheduled_for, timestamps timezone-aware and within actual interval, genuine capture log from private host, matching persisted run_id/code_sha/revision/hash, CAS readback and restore verified. Manual/missing/null IDs reject. Do not infer a receipt from text saying completed. Compare source log only from independently observed private evidence, not arbitrary scheduler prose. Any missing/type error -> False.
- [ ] Implement certify_sequence: each row validates; pass normalized receipts to existing receipt_sequence; require three consecutive real hourly slots and consecutive snapshot revisions of identical code SHA, with no send/cost. Return boolean only; no mutations or delivery.
- [ ] GREEN `python -m pytest tests/test_sv_scheduler_evidence.py tests/test_sv_host_bridge.py -q`; then full suite and self-test. Review independently. Commit `test: verify scheduled shadow evidence independently` (sanitized, isolated branch only, no workflows).
- [ ] Reconcile actual scheduler records retrospectively (including already completed prior slot if independently proven); if no ID or chat_ref available, keep null and not certified. Never count a manual run.
- [ ] Exit: three verified rows certify only shadow continuity, including PARTIAL/DEGRADED, not legal completeness or production. If any slot missing, gate stays pending.

## Task 4: Recuperar cobertura documental sem bloquear detecção recente

**Files:** `sv_atg/discovery.py`, `sv_atg/pdf.py`, `sv_atg/review.py`, `sv_atg/ledger.py`, `sv_atg/reconcile.py` reuse; `tests/test_sv_pdf.py`, `tests/test_sv_queue.py`, `tests/test_sv_review.py` regression suite.
**Interfaces:** per-document evidence = {url,http,mime,magic,sha256,bytes,pages_total,pages_extracted,reviewed_pages,visual_review_required,visual_pages_reviewed,review_complete,acts}; edition checkpoints independently typed.

- [ ] Prioritize current official index and collective calls plus item 23. Discover and extract latest documents individually, including 708 and 709 Extra pending from baseline; 710 already text-extracted manually, re-fetch only for material verification/inspection; retain SHA and internal date. Test variants of current + next edition and late variants without assuming 404 final.
- [ ] Audit first historical pending edition 693, real HREF bom-edicao-693-1-versaoimpressao-1.pdf (55 pages previously extracted). Resume bounded batches; inspect all pages required by extraction/attestation. If a page cannot be reviewed, record explicit gap. Do not repeat 692 unless variant/hash differs.
- [ ] Cross-check named acts within same cargo/edital/modality/section. Separate convocação, nomeação, posse, prorrogação, exoneration. No inferred vacancies. A historical candidate is not a new alert.
- [ ] Run existing `python -m pytest tests/test_sv_pdf.py tests/test_sv_queue.py tests/test_sv_review.py tests/test_sv_discovery.py tests/test_sv_run.py -q`. Expected existing gates pass: missing page, WAF/HTML, late variant, stale cache, queue and section boundaries. If new regression found, isolate RED/GREEN on a separate branch; do not change code pin before gate.
- [ ] Persist verified publication/extraction/review separately via T2 CAS. Advance review only across contiguous certified editions and variants. Record remaining gaps; recent detection continues independently.
- [ ] Exit: no lost editions, no false legal review, no duplicate alert. Do not require all history completed in one slot.

## Task 5: Operação, aceitação e rollback

**Files:** `docs/runbooks/sv-atg.md`, `tests/test_sv_delivery.py`; existing private automation and checkpoints.
**Interfaces:** runtime acceptance = {capture_verified, durable_readback, slots_certified, recent_coverage, legal_review, delivery_dedup, production_hold}; each independent.

- [ ] Verify R5 configuration readback, same schedule/enabled and preserved full prior contract. For each slot review capture, attempts, CAS, reconciliation and history independently.
- [ ] Validate no-new-act and degraded paths with existing `python -m pytest tests/test_sv_delivery.py tests/test_sv_run.py -q`. No real mail in test. Deduplicate by act identity and prior delivery; ambiguous provider delivery must be reconciled before retry. For actual novel verified act use existing production authority only, with preexisting private recipients and proof of delivery; shadow never sends.
- [ ] Confirm single operational incident notification after two consecutive failures only if no prior notice, recovery once, silence otherwise. Do not use plan progress as contest alert.
- [ ] Record the gate matrix below, reviewer evidence, gaps and next step in private state; commit sanitized runbook only if material new lesson and no workflows present.
- [ ] Rollback if R5 worsens behavior: restore exact previous prompt from verified private backup via existing automation update and readback; preserve task ID, schedule, enabled, recipients, all proven checkpoints and current snapshot. Never revert state to old revision; no new task or production deploy. If prompt rollback would remove required safety, stop and propose corrected reversible intervention.
- [ ] Independent final review: compare spec, all three slot receipts, CAS proofs, tests, and no-send/no-runner invariants. Keep PR #200 draft and PRODUCTION_HOLD even if shadow accepted; separate later explicit production authorization and independent review required.

## Definition of Done

| Gate | Evidence required |
|---|---|
| Configuration | R5 saved and read back; original contract unchanged |
| Scheduler recovery | A real scheduled slot produces fresh actual capture evidence (not merely completed), fallback where needed and persisted receipt |
| Durable continuity | Summary/snapshot CAS readback and restore independently verified |
| Shadow acceptance | Three consecutive real slots, same pinned SHA, no send/cost, verified link and revision progression |
| Recent source coverage | Actual current official documents and variants checked; no unresolved recent source gaps for a claim of verified coverage |
| Legal review | Contiguous review checkpoint, visual evidence where required; backlog remains explicit |
| Delivery | Dedup and real provider proof for novel act only; otherwise silence |
| Production | HOLD throughout this plan; no merge, deploy, replacement or GitHub runner |

## Scope separation / later follow-up

The existing CLI constructs config without coverage_contract, while run_once requires a nonempty contract for VERIFIED_RECENT. This is visible in the pinned source, not a newly reproduced runtime failure. Do not weaken the gate or classify exit 2 as success. A separately approved runtime-integration plan can bind a verified coverage_contract, independent fresh source and provider adapters, with RED/GREEN tests. The current plan targets scheduler execution and durable shadow evidence, not production migration. If an actual scheduled run cannot access the required tools, report that platform blocker rather than declaring success or circumventing access controls.

## Self-review

Contract mapped to T0 (baseline/invariants), T1 (capture/reconciliation/fallback), T2 (durable CAS/shadow), T3 (real slot gate), T4 (document/legal), T5 (silence/dedup/rollback). Five review-focus failures map to tests or explicit operational probes. New verifier is a proposed offline helper; no code or tests implemented by this planning document. Manual evidence is intentionally excluded from slot acceptance. No private envelope/IDs, no paid services, no production modifications. Native execution recommended for T0–T2 because live CAS and scheduler are sequential; independent reviewer for T3/T5 and bounded audit work.
