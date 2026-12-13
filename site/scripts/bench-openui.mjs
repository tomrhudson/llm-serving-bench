import { createParser } from '@openuidev/react-lang';
import { pathToFileURL } from 'node:url';
import { makeLibrary, panels } from '../src/ask/openui.js';

const library = makeLibrary(Object.fromEntries([...panels, 'ModelCard', 'Dashboard'].map(k => [k, () => null])));
const schema = library.toJSONSchema();
const cases = [
  ['Show the fastest single stream.', 'ThroughputChart', ['alpha']],
  ['Compare both by shortest long-context wait first.', 'ContextChart', ['beta', 'alpha']],
  ['Compare both by highest batch throughput first.', 'ThroughputChart', ['beta', 'alpha']],
  ['Show the shortest long-context wait.', 'ContextChart', ['beta']],
];
const instructions = `Return one OpenUI statement and nothing else. Use exactly this form:
root = Dashboard([ReportSummary(), ThroughputChart(), BenchmarkComparison(), ModelCard("id")])
Use ContextChart() for long-context wait. Include one ModelCard per requested configuration, in order.
Data (id, single stream tok/s, batch tok/s, long-context wait in seconds):
alpha 62 140 33
beta 40 230 18`;

// Check the restricted grammar before parsing. Never execute or display model output.
export function grade(text, chart, ids) {
  const invalid = { valid: false, correct: false };
  if (typeof text !== 'string' || text.length > 512) return invalid;
  const line = text.trim();
  if (!/^root *= *Dashboard\( *\[ *ReportSummary\(\) *, *(Throughput|Context)Chart\(\) *, *BenchmarkComparison\(\)( *, *ModelCard\("(alpha|beta)"\)){1,2} *\] *\)$/.test(line)) return invalid;
  const { root, meta } = createParser(schema, library.root).parse(line);
  if (!root || meta.errors.length || meta.incomplete) return invalid;
  const nodes = root.props.children;
  const actual = nodes.slice(3).map(node => node.props.id);
  return { valid: true, correct: nodes[1].typeName === chart && actual.join() === ids.join() };
}

export async function benchmark(base, model, key, send = fetch) {
  if (!base || !model) throw new Error('Set OPENUI_BASE_URL and OPENUI_MODEL');
  const url = new URL(base);
  if (url.username || url.password || url.search || url.hash || !['https:', 'http:'].includes(url.protocol)
    || (key && url.protocol !== 'https:')) throw new Error('Check endpoint URL. API keys require HTTPS.');
  url.pathname = url.pathname.replace(/\/$/, '') + '/chat/completions';
  const totals = { cases: cases.length, valid: 0, correct: 0, errors: 0 };
  for (const [question, chart, ids] of cases) {
    try {
      const response = await send(url, {
        method: 'POST', redirect: 'error', signal: AbortSignal.timeout(60000),
        headers: { 'Content-Type': 'application/json', ...(key ? { Authorization: 'Bearer ' + key } : {}) },
        body: JSON.stringify({ model, temperature: 0, max_tokens: 256,
          messages: [{ role: 'system', content: instructions }, { role: 'user', content: question }] }),
      });
      if (!response.ok) throw new Error();
      const result = grade((await response.json()).choices[0].message.content, chart, ids);
      totals.valid += Number(result.valid);
      totals.correct += Number(result.correct);
    } catch { totals.errors++; }
  }
  return totals;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { OPENUI_BASE_URL, OPENUI_MODEL, OPENUI_API_KEY } = process.env;
  try {
    const result = await benchmark(OPENUI_BASE_URL, OPENUI_MODEL, OPENUI_API_KEY);
    console.log(JSON.stringify(result));
    if (result.errors) process.exitCode = 1;
  } catch {
    console.error('Check OPENUI_BASE_URL and OPENUI_MODEL. API keys require HTTPS.');
    process.exitCode = 1;
  }
}
