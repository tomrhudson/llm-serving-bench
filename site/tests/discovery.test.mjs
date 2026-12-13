import {test} from 'node:test';
import assert from 'node:assert/strict';
import {named,reportSummary} from '../src/ask/discovery.js';
import {rank,interpret} from '../src/ask/catalog.js';
import {onRequest} from '../../functions/api/reports.js';

test('ignore invented measurements and filter named comparisons by safety',()=>{
  const first={id:'example-a',modelId:'sample',safetyGate:'failed',decode:[{concurrency:1,output_tps:22}],c1:{output_tps:22}};
  const second={...first,id:'example-b',safetyGate:'passed',comparativeTool:true};
  const catalog=[first,second,{...second,id:'other'}];
  const query={...interpret('fastest safe model'),ids:named(catalog,'Compare example-a and example-b')};
  assert.deepEqual(rank(catalog,query),[second]);
  assert.match(reportSummary(first),/22.00 tok\/s.*failed/);
  assert.equal(reportSummary({decode:[]}), '');
});
test('report search is gated and returns no text',async()=>{
  const request=new Request('https://bench.invalid/api/reports',{method:'POST',headers:{origin:'https://bench.invalid'}});
  assert.equal((await onRequest({request,env:{}})).status,503);
});
