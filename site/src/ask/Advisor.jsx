import { advisorQuery, changeChoice, defaults } from './advisor.js';
import { rank } from './catalog.js';

const hardware = { one:'One Spark', two:'Two Sparks', compare:'Compare both', any:'Any setup' };
const workloads = {
  speed: ['Interactive chat', 'Single-stream speed'],
  peak: ['Batch serving', 'Peak throughput'],
  tools: ['Tool-using agents', 'Graded tool score'],
  context: ['Long documents', '240K retrieval time'],
  soak: ['Sustained load', 'Sustained throughput'],
};
const filters = {
  users: ['Concurrent requests', {0:'Workload default', 1:'One', 2:'Two', 4:'Four', 8:'Eight', 12:'Twelve', 16:'Sixteen'}],
  window: ['Minimum configured context', {0:'Any size', 262144:'262K', 384000:'384K', 600000:'600K', 1000000:'1M'}],
  priority: ['Optimize for', {auto:'Workload default', latency:'Low first-token latency', peak:'High throughput', speed:'Fast single stream'}],
  gate: ['Tool safety', {auto:'Workload default', any:'No requirement', passed:'Complete and passed'}],
  retrieval: ['Long-context evidence', {auto:'Workload default', any:'No requirement', passed:'Passed 240K retrieval'}],
  usage: ['Intended use', {personal:'Personal / research', commercial:'Commercial screening'}],
};

export default function Advisor({ catalog, values, update, submit }) {
  const query = advisorQuery(values);
  const count = rank(catalog, query).length;
  const custom = Object.keys(filters).filter(key => values[key] !== defaults[key]);
  const choose = (key, value) => update(changeChoice(values, key, value));
  function radio(key, value) {
    return <input type="radio" name={key} value={value} checked={values[key] === value}
      onChange={() => choose(key, value)}/>;
  }
  return <form className="advisor" onSubmit={event => {
    event.preventDefault();
    if (count) submit(query, hardware[values.hardware] + ' · ' + workloads[values.metric][0]);
  }}>
    <fieldset>
      <legend>Hardware</legend>
      <div className="hardware-options">{Object.entries(hardware).map(([id, label]) =>
        <label key={id}>{radio('hardware', id)}{label}</label>)}</div>
    </fieldset>
    <fieldset>
      <legend>Workload</legend>
      <div className="workload-options">{Object.entries(workloads).map(([id, [label, description]]) =>
        <label key={id}>{radio('metric', id)}<span>{label}<small>{description}</small></span></label>)}</div>
    </fieldset>
    <details>
      <summary>More filters{custom.length > 0 && ' (' + custom.length + ')'}</summary>
      <div className="advisor-filters">
        {Object.entries(filters).map(([key, [label, options]]) =>
          <label key={key}>{label}
            <select value={values[key]} onChange={event => choose(key, event.target.value)}>
              {Object.entries(options).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
            </select>
          </label>)}
      </div>
      <p className="note">Configured context can exceed tested retrieval. The 240K ranking requires a passed retrieval check.</p>
    </details>
    <div className="advisor-actions">
      <button className="button button--primary" disabled={!count}>
        {count ? 'Show ' + count + (count === 1 ? ' match' : ' matches') + ' →' : 'No matches'}
      </button>
      <button className="button button--ghost" type="button" onClick={() => update(defaults)}>Reset</button>
      <p role="status">
        <span className="visually-hidden">{count} matching configurations. </span>
        {!count ? 'Relax a filter or reset.' : [
          query.gate === 'passed' && 'Safety gate required',
          query.retrieval === 'passed' && '240K retrieval required',
        ].filter(Boolean).join(' · ')}
      </p>
    </div>
  </form>;
}
