import test from 'node:test';
import assert from 'node:assert/strict';
import worker, {classifyCoverage, detectorReceipt, permitsDirectAlert} from '../src/index.js';
test('HTML only is detector only',()=>{
  assert.equal(classifyCoverage({indexOk:true,pdfAudited:false}),'DETECTOR_ONLY');
  assert.equal(classifyCoverage({indexOk:false,pdfAudited:false}),'DEGRADED');
});
test('no direct SV contest alert, PG unaffected',()=>{
  assert.equal(permitsDirectAlert('sv_conv'),false);
  assert.equal(permitsDirectAlert('pg_conc'),true);
});
test('receipt retains last successful scan on failure',()=>{
  const r=detectorReceipt('2026-12-01T15:00:00Z',[{id:'sv_conv',ok:false}],{last_success:'2026-12-01T14:45:00Z'});
  assert.equal(r.coverage,'DEGRADED');
  assert.equal(r.last_success,'2026-12-01T14:45:00Z');
  assert.equal(r.role,'DETECTOR');
  assert.equal(r.legal_review_verified,false);
});
test('legacy scheduler heartbeat cannot imply legal coverage',async()=>{
  const env={WATCH_STATE:{get:async (key)=>key==='heartbeat:cloudflare'?{at:'2026-12-01T15:00:00Z'}:null}};
  const response=await worker.fetch(new Request('https://example.invalid/health'),env);
  const data=await response.json();
  assert.equal(data.ok,false);
  assert.equal(data.coverage,'UNVERIFIED');
  assert.equal(data.legal_review_verified,false);
});

test('WAF page and empty HTML cannot be detector success',async()=>{
  const {usableIndex}=await import('../src/index.js');
  assert.equal(usableIndex('<title>Access denied</title>'),false);
  assert.equal(usableIndex(''),false);
  assert.equal(usableIndex('<html><main>Boletim Oficial do Município — São Vicente</main><a href="/transparencia/bom/a.pdf">documento</a></html>'),true);
});
test('stale detector receipt is explicitly stale',async()=>{
  const env={WATCH_STATE:{get:async (key)=>key==='heartbeat:cloudflare'?{coverage:'DETECTOR_ONLY',last_success:'2020-01-01T00:00:00Z'}:null}};
  const data=await (await worker.fetch(new Request('https://example.invalid/health'),env)).json();
  assert.equal(data.coverage,'STALE');assert.equal(data.ok,false);
});
test('edge preserves official SV href candidates',async()=>{
  const {candidateHrefs}=await import('../src/index.js');
  const b='https://www.saovicente.sp.gov.br/transparencia/bom';
  assert.deepEqual(candidateHrefs('<a href="/transparencia/bom/bom-edicao-707-extra.pdf/view">x</a><a href="https://evil.invalid/a.pdf">bad</a>',b),['https://www.saovicente.sp.gov.br/transparencia/bom/bom-edicao-707-extra.pdf/view']);
});
