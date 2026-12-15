# Praia Grande e consumo verificável do briefing R2 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Impedir que a vigilância de Praia Grande e o briefing diário percam pendências ou confundam e-mail entregue com pesquisa concluída.

**Architecture:** Usar a recuperação por página do plano A como componente documental, com namespaces e políticas de concursos diferentes. A camada do briefing consome evidências privadas, verifica fontes atuais e separa gates de pesquisa e entrega; roteamento real só após aprovação, não por novo scheduler.

**Tech Stack:** Python, requests/BeautifulSoup, pypdf, pytest, Drive Docs CAS, Composio Remote Bash, Automations e Gmail (conta autorizada/fallback existente).

**Spec:** `docs/superpowers/specs/2026-12-15-audit-recovery-r2.md` e os protocolos privados das automações existentes, a serem lidos integralmente antes da execução. Dependência de runtime: `docs/superpowers/plans/2026-12-15-sv-audit-recovery-r2.md`.

## Global Constraints

- Custo adicional zero, produção HOLD; nenhuma alteração de cadência, destinatários, identidade, política de silêncio/alerta, merge, deploy, nova infraestrutura ou scheduler sem aprovação. Nenhum envio real em teste ou shadow; nenhum GitHub Runner/Actions.
- Preservar o PR #200 e código pinado; somente integrar após revisão independente e provas do plano A. Não importar política SV para PG nem usar estado PG no SV. Sem PII, IDs privados ou recibos em commits.
- HTTP oficial e HREF real; um PDF por vez, deadline interno de 120 s em chamadas Remote Bash ≤180 s, blocos de no máximo 5 páginas, validação MIME/magic/hash/data/páginas/variantes. Não certificar ausência por falha de fonte nem checkpoint por extração; manter gate visual.
- Manter os 3 acompanhamentos e a pesquisa regional do briefing integralmente (PG ACS 004/2024/USAFA Aviação, SV ATG 02/2026, PG Matemática 002/2025, IFSP/TJSP/prefeituras/câmaras/estado/autarquias/universidades/federais compatíveis), no máximo cinco blocos, português e nenhuma notícia geral de IA.
- Quando edital aberto relevante, verificar órgão, cargo, local, escolaridade, remuneração, vagas/CR, prazo, taxa e fonte oficial; ato de formação não é edital. Ato relevante confirmado por segunda fonte independente quando existir. Não tratar alteração de página como ato.
- Composio Gmail só identidade exata autorizada, Gmail direto da mesma identidade como fallback, dedup SENT por data local/assunto/from/to/cc, ID e label SENT pós-envio; não usar outra conta. Envio real apenas pelos canais já autorizados e após aprovação da integração.
- CAS/readback obrigatório, nenhum estado vazio após falha; sem rebaixar marco confirmado. Persistir trabalho mesmo sob silêncio; distinguir status do scheduler, pesquisa, revisão e envio.

## Review Focus

1. DOPG antigo pendente e PDF novo urgente, OOM/interrupção: retomar sem paralelismo (B1).
2. Nome semelhante ou ACS de outra USAFA, promoção interna SV, bolsa/estágio de processo diverso: não misturar lista/edital (B1/B2).
3. Snapshot privado inválido, stale ou revisão não conferida: publicar parcial com fonte e bloqueio, não "sem mudança" (B2).
4. SENT existe mas pesquisa parcial, ou conta Composio incorreta: não reenvia, salva pendência independentemente (B3).
5. Resposta de send ambígua, falha de persistência e múltiplas execuções: deduplicar, não certificar entrega indevida, não promover runtime (B3/B4).

## Mapa de arquivos

| Arquivo | Responsabilidade |
|---|---|
| pg_acs/__init__.py, pg_acs/adapter.py (novos) | Descoberta e revisão PG, estado isolado; reutiliza evidência documental de A |
| briefing/__init__.py, briefing/evidence.py (novos) | Contrato de leitura validada e gates independentes |
| briefing/delivery_guard.py (novo) | Garantia de entrega/pesquisa, decisão pura e adapters explícitos |
| tests/test_pg_audit_adapter.py, tests/test_briefing_evidence.py, tests/test_briefing_delivery_guard.py (novos) | Testes sintéticos, nenhuma identidade real |
| docs/runbooks/briefing-audit.md (novo) | Instruções de shadow, operação, recuperação e rollback |

### B0 — Reconciliação de escopo e infraestrutura existente

**Files:** Read config/sources.json, deep_audit.py, monitor_runner.py, docs/runbooks/sv-atg.md; Create docs/runbooks/briefing-audit.md.  
**Interfaces:** inventário privado de configuração e state namespaces PG, SV e briefing; flags permitidas, fonte e fonte alternativa. Não escreve estado ativo.

- [ ] Verificar branch/SHA e disponibilidade de worktree/archive conforme A0; listar módulos existentes que A criou e nomes/assinaturas; se divergência, ajustar plano com revisão antes de codar. Executar baseline pytest, Node e self-test; documentar exit code/SHA.
- [ ] Ler prompts atuais das quatro automações em modo leitura; extrair e guardar no registro privado a configuração exata, conta remetente, CC, cadência, silêncio, último estado e referências do ledger. Verificar DOPG 500/501 por fonte oficial/estado privado sem presumir que o prompt histórico é autoridade; preservar baseline comprovado. Se não houver storage PG autorizado/snapshot recuperável, marcar integração PG bloqueada, não inicializar vazio.
- [ ] Revisar catálogo Composio e Gmail direto para verificar disponibilidade da identidade exata, sem enviar; confirmar quais fallbacks podem operar legalmente/grátis. Verificar estado de entrega separado do estado de pesquisa. Não criar/conectar serviço novo tarifado ou alterar conta.
- [ ] Gravar inventário sanitizado no runbook, referenciando configuração privada sem identificadores. Commit docs: reconcile existing briefing and PG runtime.

### B1 — Adapter do DOPG e evidência de concurso

**Files:** Create pg_acs/__init__.py, pg_acs/adapter.py, tests/test_pg_audit_adapter.py.  
**Interfaces:** `discover_pg_editions(html: str, page_url: str) -> list[dict]` (canonical_url, edition int, variant, source, published_date_hint, document_kind); `match_pg_acts(extraction: dict, policy: dict) -> list[dict]` (act_id, contest, unit, legal_effect, page, source_hash, verified=False até atestado); `pg_review_step(ledger: dict, capture: dict, policy: dict, now: str, limit_pages: int=5) -> dict` retorna receipt e ledger atualizado, usando helpers A1/A2. ledger PG separado, namespace `PG_ACS`, never passing SV rules. Private policy supplies contest=004/2024, unit=USAFA Aviação, private nominal id. Alvos = URLs já presentes no config, HREFs reais do portal DOPG, sem adivinhar IDs de CDN.

- [ ] RED: fixtures HTML de índice/visualizador com link PDF real, página seguinte, extra/suplemento e URL externa; fixtures PDF sintéticas com 501/502 e atos das listas diferentes:
```python
def test_other_usafa_not_target(pg_text_fixture):
    p={"contest":"004/2024","unit":"USAFA Aviação","nominal_key":"synthetic"}
    ext=pg_text_fixture("Concurso 004/2024 — ACS — USAFA Melvi — convocação")
    assert match_pg_acts(ext,p)==[]
```
  Acrescentar registro positivo na unidade correta (candidato, não atestado), duas seções distintas com nome/unidade falsa correspondência; link sem palavra ACS ainda descoberto; URL externa não seguida; PDF 501 7 páginas, após 5 páginas e reinício restam 6–7, 502 recente em fila sem avançar jurídico; hash mudou/revisita extra reabre; exceção OOM simulada salva trabalho anterior e impede certificado atual.
- [ ] Run `python -m pytest -q tests/test_pg_audit_adapter.py`; FAIL.
- [ ] Implementar descoberta allowlist PG independente do módulo SV, dados de publicação oficiais/HTML→PDF original, e matcher de seção/unidade/edital sem converter indício de repasse em convocação. Reusar evidência A1/A2 quando genérica, parâmetros privados sem duplicação de infraestrutura. `pg_review_step` só retorna certificados completos com atestado PG de todos os requisitos; não usar `attest_review` SV para política PG sem extrair validador comum fail-closed com teste de regressão.
- [ ] GREEN targeted/full; smoke oficial PG: atualizar índice, primeiro pendente e edição mais recente um PDF por vez. Sem certificação automática, registrar bloqueios e CAS em namespace PG shadow. Commit feat: resumable PG audit with scoped ACS evidence.

### B2 — Contrato de leitura dos checkpoints e gates do briefing

**Files:** Create briefing/__init__.py, briefing/evidence.py, tests/test_briefing_evidence.py.  
**Interfaces:** `read_monitor_view(envelope: dict, source: str, now: str, max_age_seconds: int=7200) -> dict` (valid, fresh, source, publication, extraction, review, first_gap, recent_findings, evidence_refs, reasons). Reuse pack/unpack + metadados de comparação; max_age é proposta de tolerância de 2 ciclos horários, nunca demonstra frescor da fonte por si só. `briefing_gates(views: dict, checks: list[dict], mail: dict, local_date: str) -> dict`: SEARCH_DONE (bool), OFFICIAL_SOURCES_CHECKED (bool), BOM_AUDIT_STATUS (COMPLETE/PENDING), EMAIL_SENT_ID (str|None), research_status (COMPLETE/PARTIAL), email_status, pending list, sections (máximo 5); cada check identifica scope/source/HTTP/data interna/páginas/estado e evidência, cada mail corresponde identidade/assunto/data real/ID/SENT.

- [ ] RED:
```python
def test_sent_is_not_complete(stale_sv_view, fresh_pg_view, daily_checks):
    g=briefing_gates({"SV":stale_sv_view,"PG":fresh_pg_view},daily_checks,
                    {"identity_verified":True,"sent_verified":True,"message_id":"synthetic","local_date":"2026-12-15"},"2026-12-15")
    assert g["EMAIL_SENT_ID"]=="synthetic"
    assert g["BOM_AUDIT_STATUS"]=="PENDING"
    assert g["research_status"]=="PARTIAL"
```
  Fixture com checks de todos os escopos mas SV stale e lacuna antiga. Testar troca de namespace, SHA inválido, revisão sem evidência, truncamento, fonte não consultada, resposta HTML 200 com PDF esperado, snapshot novo sem todas as fontes; todos devolvem estado degradado explícito. Testar ato novo com fonte oficial/documento data interna > último ato confirmado; não repetir marco antigo nem misturar promoção de servidor, edital diferente ou modalidade. Novo edital relevante exige todos campos ou marca faltantes; não inventar dados. Somente dados realmente revalidados naquela rodada podem ser "reconfirmados".
- [ ] Run `python -m pytest -q tests/test_briefing_evidence.py`; FAIL.
- [ ] Implementar contrato com validação de schema/hash/revisão e timestamp, origem e escopo. A falta de uma fonte vira motivo, não elimina outros achados; incluir três acompanhamentos, editais abertos, movimentos oficiais, educação/serviço e leitura crítica em até 5 blocos. SEARCH_DONE e OFFICIAL_SOURCES_CHECKED true apenas se todos os escopos exigidos com prova; BOM_AUDIT_STATUS COMPLETE só checkpoint jurídico consistente/sem lacunas até alvo e variantes. EMAIL_SENT_ID independente e exige identidade/data/label; renderer pode mostrar histórico com caveat. Não chamar entrega automaticamente no shadow.
- [ ] GREEN targeted/full. Criar fixture de resultado diário parcial/sent que reproduz 15/12, sem PII; conteúdo em português, não inserir notícias gerais de IA. Commit feat: build briefing from verified monitor checkpoints.

### B3 — Separar garantia de e-mail e recuperação de auditoria

**Files:** Create briefing/delivery_guard.py, tests/test_briefing_delivery_guard.py; reuse sv_atg/delivery.py apenas helper de durable intent quando aplicável (sem mudar política SV).  
**Interfaces:** `decide_guarantee(gates: dict, sent_match: dict|None, local_date: str) -> dict` retorna send_allowed, audit_followup, status. `resolve_sender(accounts: list[dict], expected_address: str, direct_verified: bool) -> str|None` retorna COMPOSIO, GMAIL_DIRECT ou None; matching identidade exata + ACTIVE. `run_guarantee(gates: dict, config: dict, adapters: dict, dry_run: bool=True) -> dict` usa adapters lookup_sent, persist_pending, readback_pending; envio falso no shadow, futuro adapter send só após aprovação, com durable intent e segunda busca SENT.

- [ ] RED:
```python
def test_sent_partial_queues_audit_only():
    x=decide_guarantee({"research_status":"PARTIAL"},{"confirmed":True,"message_id":"synthetic","local_date":"2026-12-15"},"2026-12-15")
    assert x["send_allowed"] is False
    assert x["audit_followup"] is True
```
  Testar account ACTIVE errada + direct_verified true → GMAIL_DIRECT; conta exata ACTIVE → COMPOSIO; nenhuma → None; subject/local date/from/to/cc divergente não serve para dedup; SENT parcial registra pendência uma única vez por escopo/data e não notifica; SENT comprovado + pesquisa completa não envia nem altera backlog; ausência de SENT + pesquisa parcial não fabrica gate; mock envio ambíguo exige lookup antes de retry; CAS falha bloqueia envio e mantém erro. `dry_run=True` nunca chama send, `dry_run=False` bloqueado enquanto adapter live não autorizado.
- [ ] Run `python -m pytest -q tests/test_briefing_delivery_guard.py tests/test_sv_delivery.py`; FAIL.
- [ ] Implementar decisão pura e contrato privado de pendência separado de outbox; reconciliar status SENT e CAS/readback independentemente. Usar outra identidade nunca; falha de ambos gera EMAIL_DELIVERY_FAILED quando live autorizado. Garantia não executa segundo e-mail se existe SENT; não finalizar auditoria só por dedup.
- [ ] GREEN targeted/full e teste do dia sintético/virada BRT. Commit feat: repair audit continuity independently of email delivery.

### B4 — Integração supervisionada, registros e aceitação

**Files:** Modify docs/runbooks/briefing-audit.md; Test suites acima e `tests/test_sv_slot_receipt.py`/A5.  
**Interfaces:** contrato de recibo por tarefa: task_id (privado), scheduled_run_id, schedule time, actual capture/log, sources, checkpoints, SHA/revision, independent_readback, search gates, delivery expectation/evidence. Separar registros de SV, PG, briefing, garantia; jamais substituir um pelo outro.

- [ ] Run `python -m pytest -q`, `node --test cloudflare/tests/*.test.mjs`, `python monitor.py --self-test`. Revisar diff por SHA de forma independente. Nenhum resultado anterior é prova do SHA atual.
- [ ] Smoke somente leitura: índice novo PG/ACS, SV via checkpoint A e fonte atual, Matemática 002/2025 (requisitos/atribuição), IFSP/TJSP e escopo regional conforme contrato; registrar fontes e lacunas. Simular renderização de briefing real sem envio. Consultar SENT da conta exata no canal autorizado; validar ID/label/remetente/TO/CC e data sem enviar.
- [ ] **Requer aprovação de alteração de configuração:** conectar adapters shadow no scheduler existente, sem mudar horário, destinatário, política, thread ou enabled; readback de cada configuração. Não criar nova automação. Preservar canal real preexistente, shadow não manda e-mail. Para PG, comprovar 3 slots horários consecutivos com progress/erro concreto e readback. Para diário e garantia, comprovar 3 execuções diárias reais de cada, associação independente de recibo e sem duplicação. Não usar manual como horário. A evidência da entrega preexistente pode ser observada por leitura SENT sem novo envio; ausência = pendente.
- [ ] Exigir fluxo PG e SV recuperável, cobertura real, integração privada, zero duplicatas, datas corretas, auditoria parcial declarada quando falta revisão. Se qualquer gate falhar, registrar causa e retornar configuração anterior somente com autorização e preservando progresso confirmado; manter HOLD.
- [ ] Registrar resultado sanitizado no runbook, private handoff com referências a recibos, e commit docs: certify shadow or record explicit blockers. Produção, alteração de política e merge dependem decisão nova.

## Definition of Done do plano B

- [ ] Validação PG específica, sem misturar listas ou escopos; revisão retomável e primeira lacuna preservada até atestado.
- [ ] Briefing consome evidência dos dois monitores, consulta fontes atuais, preserva o escopo e os 5 blocos, distingue estado da pesquisa, envio e pendências.
- [ ] SENT parcial não apaga fila; conta exata e dedup independentes, nenhum envio em shadow, zero duplicatas.
- [ ] Três slots reais consecutivos de PG e três dias de briefing/garantia com prova por tarefa; nenhum slot manual conta. Adapter indisponível, consumo privado sem hash/revisão ou log sem prova = integração não certificada.
- [ ] Todos os testes passam e revisão independente final; estado privado recuperável. PRODUCTION_HOLD até autorização específica.

## Handoff

Aprovação do planejamento não é autorização de deploy ou alteração automática de política. Se o host não oferecer capacidade de persistência/freshness observável, deixar bloqueador específico, manter vigilâncias originais e reutilizar somente os fallbacks já autorizados. O backlog pode ser reduzido antes de homologação de runtime, sem avançar sobre lacuna e sem mandar alertas duplicados.
