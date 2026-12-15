import { latestBenchmark, latestPilotFirst, newestFirst } from '../src/lib/latest.js';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { comparisonPath } from '../src/lib/comparison.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const { baselines, models } = JSON.parse(read('../../results/catalog.json'));
const passkey = b => b.prefill.find(row => row.input_tokens === 245760);
const number = value => value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

test('catalog offers each published family once and tags every configuration by model', () => {
  const html = read('../dist/models/index.html');
  const menu = html.match(/<select id="family">([\s\S]*?)<\/select>/)[1];
  const options = [...menu.matchAll(/<option value="([^"]*)">([^<]+)<\/option>/g)].map(m => m.slice(1));
  const byModel = new Map(models.map(m => [m.id, m.family]));
  const families = [...new Set(baselines.map(b => byModel.get(b.model_id)))].sort();
  assert.deepEqual(options, [['', 'Any'], ...families.map(f => [f.toLowerCase(), f])]);
  assert.equal(new Set(options.map(([value]) => value)).size, options.length);
  for (const label of ['Qwen', 'DeepSeek', 'GLM']) assert.ok(families.includes(label));

  const cards = new Map([...html.matchAll(/<article [^>]*aria-labelledby="card-([^ "]+)[^>]*data-family="([^"]+)"/g)]
    .map(m => m.slice(1)));
  assert.equal(cards.size, baselines.length);
  for (const b of baselines) assert.equal(cards.get(b.id), byModel.get(b.model_id).toLowerCase(), b.id);
});

test('comparison templates and detail pages agree with every baseline', () => {
  const html = read('../dist/compare/index.html');
  const columns = new Map([...html.matchAll(/<template data-comparison-template="([^"]+)">([\s\S]*?)<\/template>/g)]
    .map(([, id, column]) => [id, [...column.matchAll(/<div>([\s\S]*?)<\/div>/g)].map(m => m[1])]));
  assert.equal(columns.size, baselines.length);
  for (const b of baselines) {
    const cells = columns.get(b.id);
    assert.equal(cells.length, 12, b.id);
    assert.ok(cells[0].includes(`href="/models/${b.id}/"`));
    const point = passkey(b);
    assert.equal(cells[9], point ? `${number(point.ttft_p95_seconds)} s` : 'Unavailable', b.id);
    const page = read(`../dist/models/${b.id}/index.html`);
    assert.equal(page.includes('245,760 input tokens'), Boolean(point), b.id);
    if (point) assert.ok(page.includes(`<td>${number(point.input_tps)}</td><td>${number(point.ttft_p95_seconds)}</td>`), b.id);
    if (b.tool_eval) {
      assert.ok(cells[10].includes(`>${b.tool_eval.status}</span>`), b.id);
      assert.ok(cells[11].includes(b.tool_eval.safety_passed ? '>passed</span>' : '>failed</span>'), b.id);
    }
  }
});

test('240K rankings include the fastest passed configuration per model and hardware filter', () => {
  const section = read('../dist/summary/index.html').split('id="long-context-prefill"')[1].split('</section>')[0];
  for (const count of ['', '1', '2']) {
    const ranked = baselines.filter(b => b.hardware.startsWith(count) && b.passkey_status === 'passed')
      .sort((a, b) => passkey(a).ttft_p95_seconds - passkey(b).ttft_p95_seconds
        || b.date.localeCompare(a.date) || a.id.localeCompare(b.id));
    const expected = ranked.filter((b, i) => ranked.findIndex(x => x.model_id === b.model_id) === i).slice(0, 5);
    const marker = count ? `data-ranking-sparks="${count}"` : 'data-ranking-sparks>';
    const list = section.split(marker)[1].split('</ol>')[0];
    const actual = [...list.matchAll(/class="summary-model" href="\/models\/([^/]+)\//g)].map(m => m[1]);
    assert.deepEqual(actual, expected.map(b => b.id));
    assert.deepEqual([...list.matchAll(/<strong>([\d.,]+)<\/strong>/g)].map(m => m[1]),
      expected.map(b => number(passkey(b).ttft_p95_seconds)));
  }
});

test('comparison links round-trip selected IDs in order', () => {
  const ids = baselines.slice(0, 3).map(b => b.id);
  const url = new URL(comparisonPath(ids), 'https://example.test');
  assert.equal(url.pathname, '/compare/');
  assert.deepEqual(url.searchParams.getAll('config'), ids);
});

test('latest benchmark uses measured time, including same-day tool runs', () => {
  const tools = baselines.filter(b => b.id.startsWith('glm53-flash-tf130-p4-tools-'));
  const fixture = [...tools].sort(newestFirst);
  assert.deepEqual(fixture.map(b => b.id.split('-').at(-1)), ['totals', 'low', 'off']);
  const newer = { ...fixture[0], date: '2026-12-14', measured_at: undefined,
    tool_eval: { ...fixture[0].tool_eval, score_mean: 80 } };
  assert.equal(latestBenchmark([fixture[0], newer].sort(newestFirst)).config, newer);
  const sweep = baselines.find(b => b.decode.some(row => Number.isFinite(row.output_tps)));
  const unfinished = { ...newer, tool_eval: { ...newer.tool_eval, status: 'incomplete' } };
  const sample = latestBenchmark([unfinished, sweep]);
  assert.equal(sample.config, sweep);
  assert.deepEqual(sample.decode, sweep.decode.filter(row => Number.isFinite(row.output_tps)));
  assert.equal(sample.tool, undefined);
});

test('homepage shows the latest result with metrics from that run only', () => {
  const home = read('../dist/index.html');
  const sample = home.split('<figure class="wrap sample">')[1].split('</figure>')[0];
  const { config: latest, tool, decode } = latestBenchmark([...baselines].sort(newestFirst));
  assert.ok(sample.includes(`href="/models/${latest.id}/"`));
  assert.ok(sample.includes(`datetime="${latest.date}"`));
  if (tool) {
    assert.ok(sample.includes(`${tool.score_mean}/100`));
    const attempts = tool.scenarios_per_trial * tool.trials;
    assert.ok(sample.includes(`${attempts}/${attempts}`));
    assert.ok(sample.includes(`${tool.pass_hat_3}%`));
    assert.equal(sample.includes('Prompt-tuned'), Boolean(tool.prompt_tuned));
    assert.doesNotMatch(sample, /Aggregate output|tok\/s|<dt>c\d+/);
  } else {
    assert.deepEqual([...sample.matchAll(/<dt>c(\d+)<\/dt><dd>([\d.,]+)/g)].map(m => m.slice(1)),
      decode.map(row => [String(row.concurrency), number(row.output_tps)]));
  }
  if (latest.tool_eval?.safety_passed != null) {
    assert.ok(sample.includes(`Safety gate ${latest.tool_eval.safety_passed ? 'passed' : 'failed'}`));
  }
});

test('homepage ranks the five fastest measured single-stream configurations', () => {
  const table = read('../dist/index.html').split('id="speed-heading"')[1].split('</table>')[0];
  const leaders = baselines.map(b => [b.id, b.decode.find(row => row.concurrency === 1)?.output_tps])
    .filter(([, rate]) => Number.isFinite(rate)).sort((a, b) => b[1] - a[1]).slice(0, 5);
  assert.deepEqual([...table.matchAll(/href="\/models\/([^/]+)\/"/g)].map(m => m[1]), leaders.map(([id]) => id));
  assert.deepEqual([...table.matchAll(/<strong>([\d.,]+)<\/strong>/g)].map(m => m[1]), leaders.map(([, rate]) => number(rate)));
});

test('same-day pilot order follows pilot timestamps independently of the serving dates', () => {
  const earlier = { date: '2026-12-13', external_evals: {
    date: '2026-12-14', measured_at: '2026-12-14T09:40:33-05:00',
  }};
  const later = { date: '2026-12-12', external_evals: {
    date: '2026-12-14', measured_at: '2026-12-14T10:37:43-05:00',
  }};
  assert.deepEqual([earlier, later].sort(latestPilotFirst), [later, earlier]);
});

test('external pilots link their report and show each benchmark on the model page and latest pilot on home', () => {
  const pilots = baselines.filter(b => b.external_evals)
    .sort(latestPilotFirst);
  for (const [i, b] of pilots.entries()) {
    const pages = [read(`../dist/models/${b.id}/index.html`)];
    if (!i) pages.push(read('../dist/index.html'));
    for (const html of pages) {
      assert.ok(html.includes(b.external_evals.report), b.id);
      for (const row of b.external_evals.benchmarks) {
        assert.ok(html.includes(row.name), row.name);
        if (typeof row.result === 'string') assert.ok(html.includes(row.result), row.name);
        else for (const run of row.result.runs) {
          assert.ok(html.includes(run.label), row.name);
          assert.ok(html.includes(run.score), row.name);
        }
      }
    }
  }
});
