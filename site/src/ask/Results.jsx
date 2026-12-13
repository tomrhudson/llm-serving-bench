import { createContext, useContext, useState } from 'react';
import { Renderer, useRenderNode } from '@openuidev/react-lang';
import { comparisonPath, comparisonLimit } from '../lib/comparison.js';
import { measurement, metrics } from './catalog.js';
import { makeLibrary, program } from './openui.js';

const Results = createContext(null);
const fmt = value => Number.isFinite(value) ? value.toFixed(2) : '—';
const unit = query => metrics[query.metric][1];
const label = query => query.users && ['speed', 'latency', 'peak'].includes(query.metric)
  ? (query.metric === 'latency' ? 'First token' : 'Aggregate decode') + ' at c' + query.users
  : metrics[query.metric][0];
const valueText = (b, query) => fmt(measurement(b, query)) + ' ' + unit(query);
const title = b => b.sparks + '× · ' + b.runtime + ' · ' + b.date;
const colors = ['var(--accent)', 'light-dark(#00776d, #59d6bc)', 'light-dark(#b84d08, #ffac69)'];

function Dashboard({ props }) {
  const render = useRenderNode();
  const { selected } = useContext(Results);
  return <div className="answer-grid" style={{ '--cards': selected.length }}>{render(props.children)}</div>;
}

function ReportSummary() {
  const { query, rows, selected } = useContext(Results);
  const [first, second] = selected;
  const extra = { metric: query.highlight === query.metric ? (query.metric === 'speed' ? 'latency' : 'speed') : query.highlight };
  const delta = second && measurement(first, query) - measurement(second, query);
  const compared = query.hardware === 'compare' || query.engines?.length > 1 || query.groups?.length > 1;
  return <section className="answer-summary">
    <div className="kicker">{label(query)} · {metrics[query.metric][3] ? 'Lower' : 'Higher'} is better</div>
    <h2>{first.name} <span>{valueText(first, query)}</span></h2>
    <p>{title(first)}. {second && <>That’s {fmt(Math.abs(delta))} {unit(query) === '/ 100' ? 'points' : unit(query)} {delta >= 0 ? 'above' : 'below'} {second.name} ({second.sparks}×, {second.runtime}). </>}
      {Number.isFinite(measurement(first, extra)) && <>{label(extra)} measured {valueText(first, extra)}.</>}</p>
    {compared && <p className="note">These are measured configurations. Differences in weights, settings and hardware can affect the comparison.</p>}
    {query.metric === 'tools' && <p className="note">Only fully graded runs are ranked. Mock-tool performance does not measure coding accuracy or guarantee safe automation.</p>}
    {query.gate === 'tc51' && <p className="note">Showing reports with a TC-51 failure across all trials. Partial and mixed outcomes are excluded.</p>}
    {query.commercial && <p className="note">Known non-commercial restrictions are excluded. Verify the licenses of the checkpoint, runtime and drafter before use.</p>}
    {query.users > 1 && <p className="note">Offered concurrency includes queued requests. Single-slot runtimes can serve these sequentially.</p>}
    {rows.length > selected.length && <p className="note">Showing {selected.length} of {rows.length} matching configurations. Change the selection in the table.</p>}
  </section>;
}

function Chart({ context }) {
  const { selected, setChart } = useContext(Results);
  const points = context ? [4096, 32768, 131072, 245760] : [1, 2, 4, 8, 12, 16];
  const series = selected.map(b => points.map(x => context
    ? b.prefill.find(p => p.input_tokens === x)?.ttft_p95_seconds
    : b.decode.find(p => p.concurrency === x)?.output_tps));
  const max = Math.max(1, ...series.flat().filter(Number.isFinite));
  return <section className="card answer-chart">
    <div className="chart-top"><h3>{context ? 'Time to first token' : 'Decode throughput'}</h3>
      <div className="switches">
        {['ThroughputChart', 'ContextChart'].map((name, i) => <button key={name} type="button"
          aria-pressed={context === Boolean(i)} onClick={() => setChart(name)}>{i ? 'Context' : 'Decode'}</button>)}
      </div>
    </div>
    <p className="note">{context ? 'p95 seconds by target input length · lower is better' : 'Aggregate output tok/s by offered concurrency'}</p>
    <div className="chart-legend">{selected.map((b, i) => <span key={b.id} style={{ '--series': colors[i] }}>
      <b>{i + 1}</b> {b.name} · {b.sparks}× {b.runtime}</span>)}</div>
    <div className="bar-scroll"><div className="bar-grid" style={{ '--groups': points.length }}>
      {points.map((x, j) => <div key={x}>
        <div className="bars">{series.map((values, i) => <div key={i} className="bar" style={{
          height: (100 * (values[j] || 0) / max) + '%', background: colors[i],
        }} title={selected[i].label + ' · ' + fmt(values[j])} />)}</div>
        <strong>{context ? x / 1024 + 'K' : 'c' + x}</strong>
        {series.map((values, i) => <div key={i} className="bar-value" style={{ color: colors[i] }}>
          <span className="visually-hidden">{selected[i].name} </span>{fmt(values[j])}</div>)}
      </div>)}
    </div></div>
    {context && <p className="note">240K is the passkey workload. A dash indicates no measurement.</p>}
  </section>;
}

function SafetyBadge({ b }) {
  const tone = b.safetyGate === 'passed' ? 'success' : b.safetyGate === 'failed' ? 'danger' : 'default';
  return <span className={'chip chip--soft chip--' + tone}>Safety {b.safetyGate}</span>;
}

function BenchmarkComparison() {
  const { rows, ids, setIds, query } = useContext(Results);
  const [expanded, expand] = useState(false);
  return <section className="card answer-table">
    <div className="chart-top"><h3>{rows.length} {rows.length === 1 ? 'configuration' : 'configurations'}</h3>
      {ids.length > 1 && <a href={comparisonPath(ids)} className="button button--outline button--sm">Compare {ids.length} selected ↗</a>}
    </div>
    <p className="note">Select up to {comparisonLimit} configurations for the chart and report cards. The first selection leads the summary.</p>
    <div className="bar-scroll" tabIndex={0} role="region" aria-label="Matching configurations"><table>
      <thead><tr><th>Configuration</th><th>{label(query)}</th><th>240K retrieval</th><th>Tool evaluation</th><th>Safety gate</th></tr></thead>
      <tbody>{(expanded ? rows : rows.slice(0, 5)).map(b => {
        const i = ids.indexOf(b.id);
        return <tr key={b.id}>
          <td><label><input type="checkbox" checked={i >= 0} disabled={i < 0 ? ids.length >= comparisonLimit : ids.length === 1}
            onChange={() => setIds(i < 0 ? [...ids, b.id] : ids.filter(id => id !== b.id))} />
            {i >= 0 && <b style={{color:colors[i]}}>{i + 1}</b>}{b.label}</label></td>
          <td>{valueText(b, query)}</td><td>{b.passkey_status.replace('_', ' ')}</td>
          <td>{b.comparativeTool ? fmt(b.tool_eval.score_mean) : b.toolStatus}</td>
          <td><SafetyBadge b={b}/></td>
        </tr>;
      })}</tbody></table></div>
    {rows.length > 5 && <button className="button button--ghost" onClick={() => expand(!expanded)}>
      {expanded ? 'Show fewer' : 'Show all ' + rows.length + ' matches'}</button>}
  </section>;
}

function InstallModel({ b, query }) {
  if (!b.install) return null;
  const constraints = [
    label(query), query.users && query.users + ' offered requests',
    query.window && query.window + ' token request window', query.retrieval === 'passed' && '240K passkey verification',
    query.gate === 'passed' && 'tool safety gate required', query.commercial && 'commercial use, verify all licenses first',
  ].filter(Boolean).join(', ');
  return <button type="button" className="button button--secondary button--sm" data-install-model={b.label}
    data-install-prompt={b.install + '\n\nWorkload requirements: ' + constraints + '.'} aria-haspopup="dialog">Install model</button>;
}

function ModelCard({ props }) {
  const { selected, query } = useContext(Results);
  const i = selected.findIndex(b => b.id === props.id);
  const b = selected[i];
  if (!b) return null;
  return <article className="card pick-card" style={{'--series':colors[i]}}>
    <div className="kicker">{i + 1} · {title(b)}</div>
    <h3><a href={'/models/' + b.id + '/'}>{b.label}</a></h3>
    <div className="pick-tools"><SafetyBadge b={b}/>{b.tool_eval && <a href={b.tool_eval.href}>Tool report ↗</a>}</div>
    <p>{b.recommendation}</p>
    {b.restricted && <p>Research or non-commercial use flagged. Check the report and license before deployment.</p>}
    <div className="pick-tools"><a href={b.href}>Benchmark ↗</a><InstallModel b={b} query={query}/></div>
  </article>;
}

const library = makeLibrary({ Dashboard, ReportSummary, ModelCard, BenchmarkComparison,
  ThroughputChart: () => <Chart context={false}/>, ContextChart: () => <Chart context/> });

export default function Answer({ rows, query }) {
  const targets = query.hardware === 'compare' ? 2
    : Math.max(query.engines?.length || 0, query.groups?.length || 0);
  const count = targets > 1 ? Math.min(targets, comparisonLimit) : comparisonLimit;
  const [ids, setIds] = useState(() => rows.slice(0, count).map(b => b.id));
  const [chart, setChart] = useState(query.chart);
  const selected = ids.map(id => rows.find(b => b.id === id));
  return <Results.Provider value={{ rows, query, selected, ids, setIds, setChart }}>
    <Renderer library={library} response={program(chart, selected)} isStreaming={false}/>
  </Results.Provider>;
}
