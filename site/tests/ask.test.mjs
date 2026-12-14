import { comparableTool } from '../src/ask/discovery.js';
import { advisorQuery, changeChoice, defaults } from '../src/ask/advisor.js';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { examples, interpret, measurement, rank } from '../src/ask/catalog.js';
import { program } from '../src/ask/openui.js';
import { benchmark, grade } from '../scripts/bench-openui.mjs';
import { onRequest } from '../../functions/api/ask.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const { baselines } = JSON.parse(read('../../results/catalog.json'));
const catalog = baselines.map(b => ({
  ...b, modelId: b.model_id, sparks: parseInt(b.hardware), configuredTokens: b.context_tokens,
  c1: b.decode.find(d => d.concurrency === 1), engine: b.runtime.split(' ')[0],
  comparativeTool: comparableTool(b.tool_eval),
  safetyGate: b.tool_eval?.safety_passed ? 'passed' : 'failed',
  tc51: b.tool_eval && read('../../results/' + b.tool_eval.report).match(/^\| TC-51 \| . \| (\w+) /m)?.[1],
}));
const ask = q => rank(catalog, interpret(q));

test('published examples use measured constraints even without the AI binding', () => {
  const [safe, peak, engines, failures, hardware] = examples.map(ask);
  assert.ok(safe.length && safe.every(b => b.sparks === 1 && b.passkey_status === 'passed'
    && b.tool_eval.safety_passed && b.comparativeTool));
  assert.ok(safe.every((b, i) => !i || b.c1.output_tps <= safe[i - 1].c1.output_tps));
  assert.equal(peak.length, baselines.filter(b => b.decode.some(d => d.output_tps > 150)).length);
  assert.ok(peak.length && peak.every(b => measurement(b, { metric: 'peak' }) > 150));
  assert.deepEqual(engines.slice(0, 2).map(b => b.engine), ['TensorFold', 'vLLM']);
  assert.equal(engines[0].modelId, engines[1].modelId);
  assert.equal(engines[0].sparks, engines[1].sparks);
  assert.ok(failures.length && failures.every(b => b.tc51 === 'fail'));
  assert.deepEqual(hardware.slice(0, 2).map(b => b.sparks), [1, 2]);
  assert.equal(hardware[0].modelId, hardware[1].modelId);
  assert.equal(hardware[0].engine, hardware[1].engine);
});

test('advisor handles missing evidence, restrictions and measured concurrency', () => {
  assert.deepEqual(ask('How much electricity does Qwen use?'), []);
  assert.deepEqual(ask('fastest at 99 concurrent users'), []);
  assert.deepEqual(ask('Which models passed TC-51?'), []);
  assert.deepEqual(ask('Fastest with 1M retrieval'), []);
  assert.equal(interpret('chatbot with quickest first token on one Spark').metric, 'latency');
  const flash = ask('Compare TensorFold and vLLM for Qwen3.8 Flash Next');
  assert.ok(flash.length && flash.every(b => b.modelId === 'qwen38-flash-next'));
  assert.equal(ask('Fastest Qwen3.8 27B')[0].modelId, 'qwen38-27b');
  const agents = ask('Best tool score');
  assert.ok(agents.length && agents.every(b => b.comparativeTool));
  const query = interpret('lowest latency for 4 users');
  const rows = rank(catalog, query);
  assert.ok(rows.length && rows.every(b => measurement(b, query) === b.decode.find(r => r.concurrency === 4).ttft_p95_seconds));
  assert.ok(measurement(rows[0], query) <= measurement(rows.at(-1), query));
  assert.deepEqual(rank([{ ...catalog[0], restricted: true }], interpret('fastest commercial model')), []);
  assert.deepEqual(rank([{ ...catalog[0], configuredTokens: 262144 }], interpret('fastest 1M context')), []);
  assert.deepEqual(rank([{ ...catalog[0], passkey_status: 'not_run' }], { metric: 'context' }), []);
  assert.match(read('../dist/ask/index.html'), /Ask Spark Bench/);
  assert.deepEqual(JSON.parse(read('../dist/_routes.json')).include, ['/api/ask', '/api/reports']);
});

test('OpenUI programs are restricted to approved components and the expected ordered cards', async () => {
  const line = program('ContextChart', [{ id: 'beta' }, { id: 'alpha' }]);
  assert.deepEqual(grade(line, 'ContextChart', ['beta', 'alpha']), { valid: true, correct: true });
  assert.equal(grade(line, 'ContextChart', ['alpha', 'beta']).correct, false);
  assert.equal(grade(line + '\nmalformed', 'ContextChart', []).valid, false);
  assert.ok(!program('Untrusted()', []).includes('Untrusted'));
  const aggregate = await benchmark('https://example.test/v1', 'mock', undefined, async () =>
    Response.json({ choices: [{ message: { content: line } }] }));
  assert.deepEqual(aggregate, { cases: 4, valid: 4, correct: 1, errors: 0 });
  await assert.rejects(benchmark('http://example.test', 'mock', 'dummy'));
});

const origin = 'https://example.test';
const intent = { metric: 'speed', hardware: 'one', gate: 'any', retrieval: 'any', chart: 'ThroughputChart', highlight: 'tools' };
const post = (question, env, from = origin) => onRequest({ env, request: new Request(origin + '/api/ask', {
  method: 'POST', headers: { Origin: from, 'Content-Type': 'application/json' }, body: JSON.stringify({ question }),
}) });

test('Pages function validates origin, bounds requests, caches only validated intent and throttles misses', async t => {
  const entries = new Map();
  const previous = globalThis.caches;
  t.after(() => { globalThis.caches = previous; });
  globalThis.caches = { default: {
    match: async key => entries.get(key)?.clone(),
    put: async (key, response) => entries.set(key, response),
  } };
  let calls = 0;
  const env = { AI: { run: async () => { calls++; return { response: JSON.stringify(intent) }; } } };
  assert.equal((await post('hello', env, 'https://other.test')).status, 403);
  assert.equal((await post(' ', env)).status, 400);
  assert.equal((await post('x'.repeat(301), env)).status, 400);
  assert.equal((await post('x'.repeat(1601), env)).status, 413);
  assert.equal((await post('hello', {})).status, 503);
  assert.equal(calls, 0);
  const bad = { AI: { run: async () => ({ response: { ...intent, html: 'untrusted' } }) } };
  assert.equal((await post('hello', bad)).status, 502);
  assert.deepEqual(await (await post('hello', env)).json(), { intent, source: 'ai' });
  assert.equal((await (await post('HELLO', env)).json()).source, 'cache');
  assert.equal(calls, 1);
  assert.ok([...entries.keys()].every(key => !key.includes('hello')));
  for (let i = 0; i < 4; i++) assert.equal((await post('q' + i, env)).status, 200);
  assert.equal((await post('limit', env)).status, 429);
  assert.equal((await post('hello', env)).status, 200);
});

test('advisor workload defaults, explicit requirements and reset stay consistent', () => {
  const agents = changeChoice(defaults, 'metric', 'tools');
  assert.equal(advisorQuery(agents).gate, 'passed');
  const documents = changeChoice(agents, 'metric', 'context');
  assert.equal(advisorQuery(documents).gate, 'any');
  assert.equal(advisorQuery(documents).retrieval, 'passed');
  const chat = changeChoice(documents, 'metric', 'speed');
  assert.deepEqual(advisorQuery(chat), advisorQuery(defaults));
  const explicit = changeChoice(agents, 'gate', 'passed');
  assert.equal(advisorQuery(changeChoice(explicit, 'metric', 'peak')).gate, 'passed');
  const speed = changeChoice(defaults, 'priority', 'speed');
  assert.equal(advisorQuery(speed).users, 1);
  assert.equal(advisorQuery(changeChoice(speed, 'users', '8')).metric, 'peak');
  const noMatches = { ...agents, window: '1000000', hardware: 'one', retrieval: 'passed' };
  assert.equal(rank(catalog.map(b => ({ ...b, configuredTokens: 262144 })), advisorQuery(noMatches)).length, 0);
  assert.ok(rank(catalog, advisorQuery(defaults)).length);
});

test('tool-only GLM retests retain their scores outside the standard rankings', () => {
  const runs = catalog.filter(b => b.id.startsWith('glm53-flash-tf130-p4-tools-'));
  assert.deepEqual(runs.map(b => b.tool_eval.score_mean).sort((a, b) => a - b), [96, 99, 100]);
  const ranked = ask('Best tool score');
  for (const run of runs) {
    assert.equal(run.comparativeTool, false);
    assert.equal(run.safetyGate, 'passed');
    assert.equal(run.decode.length, 0);
    assert.ok(!ranked.some(row => row.id === run.id));
  }
});
