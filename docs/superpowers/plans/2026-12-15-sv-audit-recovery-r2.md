# Recuperação da auditoria de São Vicente R2 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Retomar o primeiro BOM juridicamente pendente sem perder trabalho entre ciclos, distinguir detecção urgente de cobertura integral e obter recibos verificáveis dos slots reais.

**Architecture:** Evoluir os módulos do PR #200, reaproveitar o ledger/host_bridge privados e manter a automação existente como executor. O runner fica shadow, sem transporte de envio nem promoção automática.

**Tech Stack:** Python, requests, BeautifulSoup, pypdf, pytest, renderizador já disponível (pypdfium2 quando verificado), Drive Docs CAS, Composio Remote Bash, Automations.

**Spec:** `docs/superpowers/specs/2026-12-01-sv-monitor-reliability.md` + `docs/superpowers/specs/2026-12-15-audit-recovery-r2.md`.

## Global Constraints

- Custo adicional zero; sem novos agendamentos, runners/Actions, alterações de destinatários/cadência/silêncio, merge, deploy ou produção sem autorização específica. Todos os envios em teste são mocks; PRODUCTION_HOLD.
- Branch existente `fix/sv-document-discovery-20261201`, código-base a4356478ccdcbbc5ef1e242355bd438a320ee685. Reusar o PR #200 draft; nenhum reset, reimplementação do plano de 01/12 ou atualização automática do SHA pinado no scheduler.
- Uma chamada Remote Bash ≤180 s, orçamento interno 120 s, um PDF por vez, revisão de até 5 páginas por bloco. Preferir HREF oficial e HTTP direto; revalidar todas as variantes e 404/403/HTML/cache. Nenhum checkpoint jurídico passa uma lacuna, novo hash ou variante tardia.
- Texto pesquisável ≠ revisão jurídica; imagem repetida ≠ decorativa comprovada; manter gate visual atual. Nenhum certificado sem prova de todas as páginas necessárias. Critério de dispensa visual só em experimento separado, proibido aplicar sem aprovação.
- Dados e registros privados apenas no Drive/snapshot autorizado; fixtures sintéticas, sem IDs privados, PII ou segredos no Git. CAS + readback, nunca inicializar vazio por erro; não regredir confirmação comprovada.
- Preservar alerta e saúde vigentes; não reduzir exigência de cobertura para envio. Testes RED/GREEN, suíte, revisão de diff e commits pequenos. Nunca contar manual como slot agendado.

## Review Focus

1. Interrupção no meio de bloco, reextração de bytes iguais e concorrência de revisão: retomada sem perda (A1).
2. Página com imagem de cabeçalho idêntica mas imagem secundária com ato; erro visual/OCR: gate não relaxado (A2).
3. HTTP 200 HTML, 404 tardio e documentos novos em fila antiga: lacuna explícita, nenhuma fome de processamento (A3).
4. Ato recente confirmado com histórico incompleto: persistir ato e sinalizar parcial, sem disparo antecipado (A4).
5. Scheduler completed, janela nominal diferente da real, recibo manual ou readback incompatível: não certificar slot (A5).

## Mapa de arquivos

| Arquivo | Responsabilidade |
|---|---|
| sv_atg/ledger.py, sv_atg/host_bridge.py | Revisão incremental e formato durável, compatível v1 |
| sv_atg/pdf.py, sv_atg/review.py | Evidência de página, atestado e decisão jurídica |
| sv_atg/discovery.py, sv_atg/run.py | HREFs, variantes, captura, orçamento, duas dimensões de cobertura |
| sv_atg/delivery.py | Política de entrega existente (somente teste de proteção) |
| sv_atg/slot_receipt.py (novo) | Associação externa do slot, verificação da cadeia de evidência |
| tests/test_sv_{pdf,review,queue,ledger,run,host_bridge,delivery}.py e tests/test_sv_slot_receipt.py (novo) | Regressões sintéticas |
| docs/runbooks/sv-atg.md | Evidências não privadas, operação e rollback |

### A0 — Baseline recuperado (sem mutação)

**Files:** Read README.md, docs/runbooks/sv-atg.md, plano/spec de 01/12, config/sources.json, monitor_runner.py; modify docs/runbooks/sv-atg.md somente com dados sanitizados.  
**Interfaces:** saída = inventário do SHA de código, diferenças docs-only, modos, autoridade privada, gate de autorização; não altera runtime.

- [ ] Recuperar head atual do PR, registrar branch/SHA, confirmar que a alteração de planejamento é documentação. Usar superpowers:using-git-worktrees na execução quando Git local suportar, senão archive isolado do SHA; não substituir diretório ativo. Verificar ausência de workflow de Actions antes de push; sem executar Actions.
- [ ] Recuperar ledger/resumo privado e envelope shadow atuais pelos identificadores já comprovados na configuração privada; comparar revisão/hash com readback, restaurar para arquivo temporário exclusivo com `host_bridge.restore`. Confirmar primeira pendência jurídica sem presumir dados históricos atualizados. Recuperar configuração dos quatro agendamentos em modo leitura; registrar cadências e política exatas privadamente. Falha de leitura = parar alteração e manter HOLD.
- [ ] Run `python -m pytest -q`, `node --test cloudflare/tests/*.test.mjs`, `python monitor.py --self-test`. Gravar contagens atuais, exit code, SHA e ferramenta. Referência histórica do candidato: 80 Python, 7 Node, self-test OK; divergência precisa investigação.
- [ ] Reproduzir em modo read-only BOM 693 e 713 Extra, uma operação PDF por vez, validar hashes da spec e registrar discrepância se conteúdo mudar; não certificar visual/jurídico por extração.
- [ ] Registrar inventário no runbook, sem dados pessoais. Commit docs: establish R2 verified baseline.

### A1 — Revisão parcial versionada e retomável

**Files:** Modify sv_atg/ledger.py, sv_atg/host_bridge.py; Test tests/test_sv_queue.py, tests/test_sv_ledger.py, tests/test_sv_host_bridge.py.  
**Interfaces:** `record_review_batch(ledger: dict, url: str, sha256: str, pages_total: int, evidence: list[dict]) -> dict` e `review_progress(ledger: dict, url: str, sha256: str) -> dict`. Progresso por versão em `documents[url].versions[sha256].review_progress`: sha256, pages_total, text_pages, visual_pages, evidence (mapa página->refs/digest/identificação do contexto). Cada registro de evidence tem page int, text_review_ref str|None, visual_review_ref str|None. Proibido evidência vazia, índices duplicados conflitantes ou fora 1..pages_total. Sem `review_complete` nesse helper.

- [ ] RED em test_sv_queue.py (usar fixture de doc registrado/extraído com hash sintético):
```python
def test_five_pages_resume(tmp_path, extracted_doc):
    ledger, url, sha = extracted_doc(7)
    e = [{"page": p, "text_review_ref": f"private:t{p}", "visual_review_ref": f"private:v{p}"} for p in range(1, 6)]
    record_review_batch(ledger, url, sha, 7, e)
    save_ledger(tmp_path/"state.json", ledger)
    restored = load_ledger(tmp_path/"state.json")
    assert review_progress(restored, url, sha)["text_pages"] == [1,2,3,4,5]
    assert restored["documents"][url]["status"] != "REVIEWED"
```
  Definir fixture via new_ledger/register_document/record_attempt. Acrescentar assert para: hash novo inicia progresso vazio; reextração do mesmo hash mantém os cinco registros; tentativa de página 8 rejeitada sem mudança; CAS writer obsoleto falha; pack/unpack restaura progresso idêntico; versão histórica sem campo carrega com conjuntos vazios, sem invalidar certificado integral prévio.
- [ ] Run `python -m pytest -q tests/test_sv_queue.py tests/test_sv_ledger.py tests/test_sv_host_bridge.py`; FAIL nos novos requisitos.
- [ ] Implementar helpers com union idempotente, ordenamento determinístico, rejeição de conflito e cópia defensiva; `record_attempt` preserva metadados de progresso apenas para mesmo SHA; `host_bridge.validate` aceita campo opcional e valida limites quando presente. Não alterar `advance_checkpoint` para aceitar parcial.
- [ ] Run comando anterior e `python -m pytest -q`; PASS sem regressões. Commit feat: resume legal review by page and content hash.

### A2 — Evidência visual e conclusão real do documento

**Files:** Modify sv_atg/pdf.py, sv_atg/review.py; Test tests/test_sv_pdf.py, tests/test_sv_review.py.  
**Interfaces:** mantém `extract_pdf(body: bytes, content_type: str, url: str) -> dict`, acrescenta `page_visual_observations` (page, image digest(s), image_error, text_chars), sem retirar `visual_review_required`. Produz `recover_review_input(extraction: dict, recovered: list[dict]) -> dict` (cada entrada: sha256, page, recovered_text, kind OCR|VISUAL_TRANSCRIPTION|VERIFIED_BLANK, reviewer, evidence_ref; retorna cópia, preserva erro/estado de extração e acrescenta review_input_complete somente se TODAS as páginas estiverem legíveis ou recuperadas com prova, nunca altera extraction_complete). Produz `attestation_from_progress(extraction: dict, progress: dict, reviewer: str, evidence_ref: str, status: str, acts: list[dict]) -> dict` para `attest_review` (não certifica por si).

- [ ] RED:
```python
def test_progress_does_not_invent_visual():
    ext={"sha256":"a"*64,"pages_total":2,"extraction_complete":True,"visual_review_required":[1,2]}
    progress={"sha256":"a"*64,"text_pages":[1,2],"visual_pages":[1],"evidence":{"1":{"text_review_ref":"private:t1","visual_review_ref":"private:v1"},"2":{"text_review_ref":"private:t2"}}}
    a=attestation_from_progress(ext,progress,"reviewer","private:r","IRRELEVANT",[])
    assert not attest_review(ext,a)["review_complete"]
```
  Estender `test_mixed_text_and_image_requires_visual_attestation` com imagem repetida em duas páginas e imagem secundária contendo texto: ambas páginas continuam em visual_review_required, hash da imagem é apenas observação. Acrescentar erro de enumeração de imagens, blank/escaneada e mudança de hash; nenhum pode certificar incompleto. Atestado com prova faltante ou conjunto visual não correspondente deve falhar. Fixture com 2 páginas, p2 ERROR: recuperação p2 com hash incorreto ou referência ausente não torna review_input_complete; recuperação visual válida de p2 mantém extraction_complete false, exige visual p2 e permite atestado apenas quando ambos conjuntos de revisão estão completos. VERIFIED_BLANK exige identificação de página e prova visual. Atestado integral com evidência e identidade de ato completas passa.
- [ ] Run `python -m pytest -q tests/test_sv_pdf.py tests/test_sv_review.py`; FAIL nos novos testes.
- [ ] Implementar observações sem reter bytes das imagens no ledger; exceção mantém página exigida. Construir atestado somente a partir de revisão registrada com digest correspondente; usar helper de A1. Preservar regra fail-closed de `attest_review`: entrada com extraction_complete false só pode prosseguir pela recuperação explícita, validada e vinculada a hash/páginas de todos os erros; não confiar em flag recebida sem sua evidência. Manter integridade de identidade jurídica e separar estado de extração de revisão. Ajustar `record_attempt`/checkpoint jurídico para aceitar revisão completa recuperada, com prova completa e sem marcar extraction_complete true; `advance_checkpoint(..., "extraction", ...)` só avança com extraction_complete true no SHA atual, não por status REVIEWED sozinho. Adicionar regressão em test_sv_queue.py: recuperação válida certifica jurídico mas não altera checkpoint de extração textual e evidências de erro original permanecem. Se renderizador/OCR autorizado indisponível, página pendente. Não mudar política visual automaticamente.
- [ ] GREEN targeted/full, incluindo `python -m pytest -q tests/test_sv_queue.py`. Revisar manualmente e registrar até 5 páginas por bloco do primeiro BOM pendente (atualmente 693 se reconfirmado) no snapshot shadow; usar texto e visual de cada página quando exigido, revisar seções/listas e documentos coletivos. Reler referência/hash de cada bloco. Páginas restantes ficam pendentes; ao fechar documento, atestado completo e confirmação de variantes permite avanço sequencial.
- [ ] Commit feat: evidence-backed staged legal attestation. Proposta futura de deduplicação de recurso decorativo deve permanecer estudo separado; nenhuma dispensa automática por contagem de imagens.

### A3 — Orçamento, HREFs e justiça entre filas

**Files:** Modify sv_atg/discovery.py, sv_atg/ledger.py, sv_atg/run.py; Test tests/test_sv_discovery.py, tests/test_sv_queue.py, tests/test_sv_run.py.  
**Interfaces:** mantém `variant_candidates`, `select_pending`, `run_once`; adiciona `required_variant_editions(ledger: dict, observed_editions: list[int]) -> list[int]` (intervalo contínuo entre primeira lacuna reconfirmada e última publicada, mais numerações antigas cuja rechecagem periódica está vencida), `select_review_batches(ledger: dict, now: str, limit_pages: int=5) -> list[dict]` (URL, sha256, pages). Recibo acrescenta `variant_observations`, `budget_exhausted`, `next_pending`. Tempo injetável `transports["monotonic"]` opcional (default time.monotonic); config budget_seconds=120, review_batch_pages=5.

- [ ] RED:
```python
def test_variant_numbers_no_skip(ledger_with_692):
    assert required_variant_editions(ledger_with_692,[693,695]) == [693,694,695]
```
  Injetar relógio 0→121 e fonte fake: não iniciar PDF após budget, fila persistida, recibo budget_exhausted true. HREF não padrão 693, HTML 200 de 714, 404 extra e reaparecimento em rodada posterior: observar sem certificar inexistência, reabrir lacuna quando PDF surgir. `select_review_batches` limita 5 páginas não revisadas da edição mais antiga; reiniciar após 5/7 → [6,7]; nova chamada oficial recebe tentativa mesmo com pendências antigas; nenhum PDF em paralelo. Falha de fallback não vira ausência.
- [ ] Run `python -m pytest -q tests/test_sv_discovery.py tests/test_sv_queue.py tests/test_sv_run.py`; FAIL.
- [ ] Implementar probe determinístico paginado com HREF real/variantes, observações persistidas e cursor retomável; manter budget de documentos e reservar tentativa recente sem consumir todo tempo histórico. HTTP 404/HTML e cache só observações, sem marcar review. Antes de cada PDF/bloco verificar restante do tempo, limitar timeout ao orçamento restante e registrar next_pending. Continuar do cursor em próxima rodada.
- [ ] GREEN targeted/full; read-only oficial confirmar HREF, MIME e variante, sem paralelismo. Commit fix: bounded audit progress and deterministic variant probes.

### A4 — Recibos de cobertura separados e proteção do alerta

**Files:** Modify sv_atg/run.py; Test tests/test_sv_run.py, tests/test_sv_delivery.py; não alterar policy de delivery sem aprovação.  
**Interfaces:** `summarize_coverage(ledger: dict, capture_receipt: dict) -> dict` produz `history_complete`, `recent_detection_verified`, `legal_checkpoint`, `pending_documents`, `first_gap`, `coverage_reasons`. `recent_coverage_verified` e `coverage` legados permanecem conservadores; campos novos não autorizam envio.

- [ ] RED:
```python
def test_recent_evidence_does_not_certify_history(ledger_with_pending, fresh_recent_receipt):
    x=summarize_coverage(ledger_with_pending,fresh_recent_receipt)
    assert x["recent_detection_verified"] is True
    assert x["history_complete"] is False
    assert x["first_gap"] is not None
```
  Fixture prova fontes recentes exigidas e chamadas atuais, com hash / data interna / páginas e pendência antiga. Cobertura recente false se qualquer fonte/variante atual não resolvida; histórico false em reopened gap. Adicionar teste de integração: ato confirmado em recibo parcial persiste em pending_events, sem CONTEST_ALERT; repetir mesmo run_id não duplica aviso; execução saudável posterior libera somente o ato original pela política existente. Falha CAS/readback impede certificação e entrega.
- [ ] Run `python -m pytest -q tests/test_sv_run.py tests/test_sv_delivery.py`; FAIL só no novo contrato.
- [ ] Implementar sumário sem rebaixar certificado ou chamar silêncio de cobertura. Anexar a recibo e persistir junto, com evidência nominal e legal distintas. Manter decisão de envio atual, não confundir `recent_detection_verified` com `recent_coverage_verified`. Nenhum e-mail em shadow.
- [ ] GREEN targeted/full. Commit feat: separate historical gap from recent documentary findings.

### A5 — Bridge de slot real, aceitação e rollback

**Files:** Create sv_atg/slot_receipt.py, tests/test_sv_slot_receipt.py; Modify sv_atg/host_bridge.py, docs/runbooks/sv-atg.md.  
**Interfaces:** `verify_slot(receipt: dict, scheduler_record: dict, before: dict, after: dict, capture_log: dict) -> dict` retorna ok bool e reasons list[str]. before/after = store_revision, state_sha256, readback_verified, code_sha; scheduler_record = task_id, run_id, scheduled_for, started_at, completed_at, recorded_status obtidos externamente; capture_log = log_id, capture_start/end UTC, source_attempts, document_evidence, independente do texto do slot. Extende `receipt_sequence(rows, task_id, code_sha)` apenas por verificações explícitas, sem usar shape como prova externa.

- [ ] RED:
```python
def test_manual_cannot_certify(scheduled_fixture):
    a=scheduled_fixture()
    a[0]["trigger"]="manual"
    assert verify_slot(*a)["ok"] is False
```
  Fixture sintética com três slots e revisões contíguas. Exigir vínculo por ID/horário nominal, start/end da execução real inclusive execução antes do horário nominal; prova log inexistente, SHA errado, revisão não incremental, readback inconsistente, repetição de ID, completed sem fonte, sem evidência de progresso ou motivo concreto: rejeitar. Três slots únicos + CAS/readback independente + source_attempts>0 + progresso ou bloqueio concreto, sem envio/custo: aceitação shadow, não produção.
- [ ] Run `python -m pytest -q tests/test_sv_slot_receipt.py tests/test_sv_host_bridge.py`; FAIL.
- [ ] Implementar verificador; documentar procedimento real de coleta de metadados Automations, log Composio e readback privado. Caso API não exponha log independente, status SLOT_UNVERIFIED, não fabricar prova. Reaproveitar snapshot CAS atual; persistir recibo de bloco/slot mesmo sob silêncio. Verificar que formato antigo restaura e que rollback só reverte candidato, nunca progresso confirmado.
- [ ] GREEN targeted/full; `node --test cloudflare/tests/*.test.mjs`, `python monitor.py --self-test`. Revisão independente de toda a diff do SHA final (Sem produção, sem runners). Commit feat: verify durable scheduled shadow receipts.
- [ ] **Gate externo, requer aprovação para alteração de automação:** instalar somente modo shadow no agendamento já existente, preservando prompt/proibições/cadência/silêncio e pinando SHA aprovado. Ler configuração de volta. Aguardar e verificar 3 slots reais consecutivos com log + CAS readback associáveis externamente; execução manual nunca vale. Verificar avanço comprovado do backlog ou registro de bloqueio concreto e próximo passo, e tentativa recente em cada slot. Se falhar, preservar estado e configuração anterior/rollback autorizado; não criar tarefa. Só recomendar avaliação de produção após prova dos adapters, cobertura fresca e recuperação. Não promover produção por conta própria.

## Definition of Done do plano A

- [ ] Todos os testes novos e antigos passam no SHA exato e revisão independente sem bloqueantes.
- [ ] Snapshot restaurado, CAS stale rejeitado, readback hash/versão, progresso por página retomado após interrupção, sem perda de baseline.
- [ ] Primeira edição pendente retomada ou bloqueio documental específico comprovado; eventual checkpoint jurídico avançado apenas sobre revisão integral e variantes resolvidas. Detecção recente reservada.
- [ ] Três recibos horários reais consecutivos verificados independentemente, sem envio e custo adicional; nenhuma regressão de cadência/silêncio/alerta. Ausência de observabilidade externa = SLOT_UNVERIFIED.
- [ ] Estado de execução e backlog no registro privado, sem PII em commits. PRODUCTION_HOLD permanece; merge/deploy exige decisão posterior.

## Handoff

Não executar B em runtime antes de A ter recebido aceitação shadow. A identificação da primeira lacuna, o tempo de revisão integral e a disponibilidade de logs externos são verificações, não promessas. Se houver publicação recente confirmada, aproveitar evidência no briefing mantendo a distinção de auditoria. Não construir pipeline novo ou comprar crawler.
