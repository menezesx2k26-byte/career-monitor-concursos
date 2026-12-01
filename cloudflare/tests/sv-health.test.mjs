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
