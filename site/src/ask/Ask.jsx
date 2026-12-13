import { useEffect, useRef, useState } from 'react';
import { examples, interpret, rank } from './catalog.js';
import { validIntent } from './intent.js';
import Answer from './Results.jsx';
import './ask.css';

const fields = {
  hardware: ['DGX Sparks', {one:'One Spark', two:'Two Sparks', compare:'Compare both', any:'Any setup'}],
  metric: ['Workload', {speed:'Interactive chat', peak:'Batch serving', tools:'Tool-using agents', context:'Long documents', soak:'Sustained load'}],
  users: ['Concurrent requests', {'0':'Use workload default', 1:'One', 2:'Two', 4:'Four', 8:'Eight', 12:'Twelve', 16:'Sixteen'}],
  window: ['Minimum configured context', {0:'Any size', 262144:'262K', 384000:'384K', 600000:'600K', 1000000:'1M'}],
  gate: ['Tool safety', {any:'No requirement', passed:'Complete and passed'}],
  usage: ['Intended use', {personal:'Personal / research', commercial:'Commercial screening'}],
  priority: ['Optimize for', {auto:'Workload default', latency:'Low first-token latency', peak:'High throughput', speed:'Fast single stream'}],
  retrieval: ['Long-context evidence', {any:'No requirement', passed:'Passed 240K retrieval'}],
};

function Advisor({ submit }) {
  const [values, update] = useState(Object.fromEntries(Object.entries(fields).map(([k, [, options]]) => [k, Object.keys(options)[0]])));
  function choose(key, value) {
    const next = { ...values, [key]: value };
    if (key === 'metric' && value === 'tools') next.gate = 'passed';
    if (key === 'metric' && value === 'context') next.retrieval = 'passed';
    if (key === 'priority' && value === 'speed') next.users = '1';
    if (key === 'users' && +value > 1 && next.priority === 'speed') next.priority = 'peak';
    update(next);
  }
  return <form className="advisor" onSubmit={event => {
    event.preventDefault();
    const { metric, priority, hardware, users, window, gate, usage, retrieval } = values;
    submit({ metric: priority === 'auto' ? metric : priority, hardware, gate, retrieval,
      users: +users, window: +window, commercial: usage === 'commercial',
      chart: metric === 'context' ? 'ContextChart' : 'ThroughputChart', highlight: metric });
  }}>
    {Object.entries(fields).map(([key, [name, options]]) => <label key={key}>{name}
      <select value={values[key]} onChange={e => choose(key, e.target.value)}>
        {Object.entries(options).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
    </label>)}
    <button className="button button--primary">Find configurations →</button>
  </form>;
}

export default function Ask({ catalog }) {
  const [guided, setGuided] = useState(false);
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const controller = useRef(null);
  const serial = useRef(0);
  const results = useRef(null);
  function show(query, source, title) {
    const rows = rank(catalog, query);
    setResult({ query, source, title, rows, key: ++serial.current });
    setBusy(false);
  }
  async function ask(text) {
    if (!text.trim()) return;
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setQuestion(text);
    setBusy(true);
    setResult(null);
    let ai, source = 'Local filters · AI unavailable';
    try {
      const response = await fetch('/api/ask', {
        method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ question:text }),
        signal: AbortSignal.any([current.signal, AbortSignal.timeout(12000)]),
      });
      if (response.status === 429) source = 'Local filters · AI limit reached, retry in a minute';
      if (response.ok) {
        const body = await response.json();
        if (validIntent(body.intent)) {
          ai = body.intent;
          source = body.source === 'cache' ? 'Workers AI · cached interpretation' : 'Workers AI · catalog results';
        }
      }
    } catch { /* Common filters and the advisor remain available offline. */ }
    if (!current.signal.aborted) show(interpret(text, ai), source, text);
  }
  useEffect(() => {
    try {
      const text = sessionStorage.getItem('spark-bench-question');
      sessionStorage.removeItem('spark-bench-question');
      if (text) ask(text.slice(0, 300));
    } catch { /* Optional one-time transfer from the home page. */ }
    return () => controller.current?.abort();
  }, []);
  useEffect(() => { if (result) results.current?.focus({preventScroll:true}); }, [result]);
  function switchMode(value) {
    controller.current?.abort();
    setBusy(false);
    setGuided(value);
    setResult(null);
  }
  return <>
    <section className="mast ask-mast"><div className="wrap">
      <div className="kicker">DGX Spark · {catalog.length} measured configurations</div>
      <h1>Ask Spark Bench</h1>
      <p className="hero-lead">Find a model for your hardware, compare runtimes or explore a benchmark.</p>
      <div className="switches">
        <button aria-pressed={!guided} onClick={() => switchMode(false)}>Ask a question</button>
        <button aria-pressed={guided} onClick={() => switchMode(true)}>Model advisor</button>
      </div>
      {guided ? <Advisor submit={query => show(query, 'Local catalog · model advisor', 'Your matches')}/> :
        <form className="question-box" onSubmit={e => { e.preventDefault(); ask(question); }}>
          <input type="text" aria-label="Benchmark question" required maxLength={300}
            placeholder="Which model is fastest on a single Spark?" value={question} onChange={e => setQuestion(e.target.value)}/>
          <button type="submit" className="button button--primary" disabled={busy || !question.trim()}>{busy ? 'Searching…' : 'Ask →'}</button>
        </form>}
      <p className="note">{guided ? 'The advisor filters measured results on your device. Configured context can exceed tested retrieval.'
        : 'Cloudflare Workers AI interprets questions. Keep private details out. All numbers come from published reports.'}</p>
    </div></section>
    <div className="wrap ask-body">
      {busy && <p role="status">Finding the relevant benchmark measurements…</p>}
      {result && <div ref={results} tabIndex={-1} className="answers">
        <p role="status" className="note">{result.source} · {result.title}</p>
        {result.rows.length ? <Answer key={result.key} rows={result.rows} query={result.query}/> :
          <div className="card no-result">
            <h2>{result.query.metric === 'unsupported' ? 'That question is outside this catalog' : 'No measured configuration matches'}</h2>
            <p>Try a different question or adjust the hardware, context and tool requirements in the model advisor.</p>
            <button className="button button--outline" onClick={() => {switchMode(true); window.scrollTo(0,0);}}>Adjust criteria</button>
          </div>}
      </div>}
      {!guided && !busy && <section className="examples">
        <h2>{result ? 'Explore another question' : 'Try a question'}</h2>
        <div>{examples.map(text => <button key={text} onClick={() => {ask(text); window.scrollTo(0,0);}}>{text}<span aria-hidden="true">↗</span></button>)}</div>
      </section>}
    </div>
  </>;
}
