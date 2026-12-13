import { useEffect, useRef, useState } from 'react';
import { examples, interpret, rank } from './catalog.js';
import { named } from './discovery.js';
import { validIntent } from './intent.js';
import Answer from './Results.jsx';
import Advisor from './Advisor.jsx';
import { defaults } from './advisor.js';
import './ask.css';

export default function Ask({ catalog }) {
  const [guided, setGuided] = useState(false);
  const [values, setValues] = useState(defaults);
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState(null);
  const [reports, setReports] = useState([]);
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
    setReports([]);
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
    if (current.signal.aborted) return;
    const ids = named(catalog, text);
    const criteria = ids?.reduce((q,id)=>q.replaceAll(id.toLowerCase(), ' '), text.toLowerCase());
    const query = interpret(criteria ? criteria + ' chat' : text, ai);
    if (ids) query.ids = ids;
    show(query, source, text);
    if (import.meta.env.PUBLIC_REPORT_SEARCH !== 'on' || query.metric === 'unsupported') return;
    try {
      const response = await fetch('/api/reports', {method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({query:text}), signal:AbortSignal.any([current.signal,AbortSignal.timeout(6000)])});
      if (!response.ok) return;
      const {keys} = await response.json();
      const eligible = rank(catalog,query);
      if (!current.signal.aborted) setReports(keys.flatMap(id=>eligible.filter(r=>r.id===id)).slice(0,3));
    } catch { /* Measured results remain available without report discovery. */ }
  }
  useEffect(() => {
    try {
      const text = sessionStorage.getItem('spark-bench-question');
      sessionStorage.removeItem('spark-bench-question');
      if (text && location.hash !== '#advisor') ask(text.slice(0, 300));
    } catch { /* Optional one-time transfer from the home page. */ }
    if (location.hash === '#advisor') setGuided(true);
    const followLink = () => switchMode(location.hash === '#advisor');
    window.addEventListener('hashchange', followLink);
    return () => {
      controller.current?.abort();
      window.removeEventListener('hashchange', followLink);
    };
  }, []);
  useEffect(() => {
    for (const link of document.querySelectorAll('.top nav a[href^="/ask/"]')) {
      if ((link.hash === '#advisor') === guided) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
  }, [guided]);
  useEffect(() => {
    if (!result) return;
    results.current?.focus({ preventScroll: true });
    if (guided) results.current?.scrollIntoView({ block: 'start' });
  }, [result, guided]);
  function switchMode(value) {
    controller.current?.abort();
    setBusy(false);
    if (value || location.hash === '#advisor') {
      history.replaceState(history.state, '', location.pathname + location.search + (value ? '#advisor' : ''));
    }
    setReports([]);
    setGuided(value);
    setResult(null);
  }
  return <>
    <section className="mast ask-mast"><div className="wrap">
      <div className="kicker">DGX Spark · {catalog.length} measured configurations</div>
      <h1>{guided ? 'Model advisor' : 'Ask Spark Bench'}</h1>
      <p className="hero-lead">{guided ? 'Choose hardware and a workload to rank measured configurations.'
        : 'Find a model for your hardware, compare runtimes or explore a benchmark.'}</p>
      <div className="switches">
        <button aria-pressed={!guided} onClick={() => switchMode(false)}>Ask a question</button>
        <button aria-pressed={guided} onClick={() => switchMode(true)}>Model advisor</button>
      </div>
      {guided ? <Advisor catalog={catalog} values={values}
        update={next => { setValues(next); setResult(null); }}
        submit={(query, title) => show(query, 'Local catalog', title)}/> :
        <form className="question-box" onSubmit={e => { e.preventDefault(); ask(question); }}>
          <input type="text" aria-label="Benchmark question" required maxLength={300}
            placeholder="Which model is fastest on a single Spark?" value={question} onChange={e => setQuestion(e.target.value)}/>
          <button type="submit" className="button button--primary" disabled={busy || !question.trim()}>{busy ? 'Searching…' : 'Ask →'}</button>
        </form>}
      <p className="note">{guided ? 'The advisor uses published measurements on your device. No question is sent to AI.'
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
      {!guided && result && reports.length>0 && <section className="examples">
        <h2>Related published reports</h2>
        <ul>{reports.map(row=><li key={row.id}><a href={row.href}>{row.label}</a></li>)}</ul>
      </section>}
      {!guided && !busy && <section className="examples">
        <h2>{result ? 'Explore another question' : 'Try a question'}</h2>
        <div>{examples.map(text => <button key={text} onClick={() => {ask(text); window.scrollTo(0,0);}}>{text}<span aria-hidden="true">↗</span></button>)}</div>
      </section>}
    </div>
  </>;
}
