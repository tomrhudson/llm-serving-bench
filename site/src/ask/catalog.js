export const metrics = {
  speed: ['Single-stream decode', 'tok/s', b => b.c1?.output_tps],
  peak: ['Peak aggregate decode', 'tok/s', b => Math.max(...b.decode.map(d => d.output_tps))],
  soak: ['Sustained throughput', 'tok/s', b => b.soak?.output_tps],
  tools: ['Tool score', '/ 100', b => b.comparativeTool ? b.tool_eval.score_mean : null],
  context: ['240K passkey TTFT', 's', b => b.passkey_status === 'passed'
    ? b.prefill.find(p => p.input_tokens === 245760)?.ttft_p95_seconds : null, true],
  latency: ['First token at c1', 's', b => b.c1?.ttft_p95_seconds, true],
};
export function measurement(b, query) {
  if (query.users && ['speed', 'peak', 'latency'].includes(query.metric)) {
    const row = b.decode.find(d => d.concurrency === query.users);
    return query.metric === 'latency' ? row?.ttft_p95_seconds : row?.output_tps;
  }
  return metrics[query.metric]?.[2](b);
}

export const examples = [
  'Fastest one-Spark model that passed tool safety and 240K retrieval',
  'Show every model above 150 aggregate tok/s',
  'Compare TensorFold and vLLM for Qwen',
  'Which configurations failed TC-51?',
  'What do I gain with a second Spark?',
];

const names = ['qwen', 'deepseek', 'glm', 'flint', 'arete', 'inkling', 'nemotron', 'minicpm'];
const runtimes = ['tensorfold', 'vllm', 'sglang', 'llama.cpp', 'exllamav3'];

// Preserve explicit constraints even when a model misclassifies the question.
// This also handles common questions without a network connection.
export function interpret(question, ai) {
  // Published examples have stable semantics, including when AI is unavailable.
  if (examples.includes(question)) ai = { chart: ai?.chart, highlight: ai?.highlight };
  const q = question.toLowerCase().replaceAll('-', ' ');
  const compact = q.replace(/[ .]/g, '');
  const groups = names.filter(n => compact.includes(n)).flatMap(name => {
    if (name !== 'qwen') return [name];
    const versions = q.match(/qwen\s*\d+(?:\.\d+)?/g);
    return versions?.map(value => {
      const version = value.replace(/[ .]/g, '');
      if (version === 'qwen38' && compact.includes('flashnext')) return 'qwen38-flash-next';
      if (version === 'qwen38' && compact.includes('27b')) return 'qwen38-27b';
      return version;
    }) ?? [name];
  });
  const engines = runtimes.filter(n => q.includes(n));
  const dual = /\b(two|2|dual|second)\s*x?\s*(dgx\s*)?sparks?\b/.test(q);
  const single = /\b(one|1|single)\s*x?\s*(dgx\s*)?sparks?\b/.test(q);
  const hw = (single && dual) || /second spark|1 vs 2|one vs two/.test(q) ? 'compare'
    : single ? 'one' : dual ? 'two' : ai?.hardware || 'any';
  const threshold = q.match(/(?:above|exceed\w*|over|more than|at least|>)\s*(\d+(?:\.\d+)?)\s*(?:aggregate\s*)?(?:tok|tps)/);
  const safe = /safety|safe\b|passed.*tool/.test(q);
  const tc51 = /tc\s*51/.test(q);
  const gate = tc51 ? 'tc51' : safe ? (/fail/.test(q) ? 'failed' : 'passed') : ai?.gate || 'any';
  const retrieval = /passkey|retriev/.test(q) ? 'passed' : ai?.retrieval || 'any';
  const context = q.match(/\b(\d+)\s*([km])\s*(?:token[s]?\s*)?(?:context|window)/);
  const users = q.match(/\b(?:c|concurrency\s*)(\d+)\b|\b(\d+)\s*(?:concurrent |simultaneous )?(?:users|requests|streams)/);
  const metric = /sustain|soak|20 minute/.test(q) ? 'soak'
    : /aggregate|peak|batch/.test(q) || threshold ? 'peak'
    : /240k.*(?:latency|ttft|first token)|long document/.test(q) ? 'context'
    : /ttft|first token|time to first|latency/.test(q) ? 'latency'
    : /fastest|faster|single stream|second spark/.test(q) || gate === 'tc51' ? 'speed'
    : /agent|tool score|tool use/.test(q) ? 'tools'
    : ai?.metric || (groups.length || engines.length || single || dual || safe || /chat/.test(q) ? 'speed' : 'unsupported');
  const offTopic = /price|electricity|watts|coding accuracy|electric bill|weather/.test(q);
  const untested = q.match(/\b(\d+(?:\.\d+)?)\s*([km])\s*(?:tokens?\s*)?(?:passkey|retriev)/);
  const unsupported = offTopic || ai?.metric === 'unsupported' || (tc51 && !/fail/.test(q))
    || (untested && (untested[1] !== '240' || untested[2] !== 'k'))
    || /(?:passkey|retriev).*fail|fail.*(?:passkey|retriev)/.test(q);
  return {
    metric: unsupported ? 'unsupported' : metric, hardware: hw, gate, retrieval, groups, engines,
    users: Number(users?.[1] || users?.[2] || 0), min: threshold ? Number(threshold[1]) : null,
    inclusive: /at least/.test(q), commercial: /commercial|business use/.test(q),
    window: context ? Number(context[1]) * (context[2] === 'm' ? 1e6 : 1e3) : 0,
    chart: metric === 'context' ? 'ContextChart' : ai?.chart || 'ThroughputChart',
    highlight: ai?.highlight || (metric === 'speed' ? 'tools' : 'speed'),
  };
}

export function rank(catalog, query) {
  if (!Object.hasOwn(metrics, query.metric)) return [];
  const { hardware, gate, retrieval, groups = [], engines = [], metric } = query;
  const filtered = catalog.filter(b => {
    if (query.ids && !query.ids.includes(b.id)) return false;
    if (hardware === 'one' && b.sparks !== 1 || hardware === 'two' && b.sparks !== 2) return false;
    if (groups.length && !groups.some(g => b.modelId.includes(g))) return false;
    if (engines.length && !engines.includes(b.engine.toLowerCase())) return false;
    if (query.commercial && b.restricted || query.window > b.configuredTokens) return false;
    if (retrieval === 'passed' && b.passkey_status !== 'passed') return false;
    if (gate === 'passed' && !(b.comparativeTool && b.safetyGate === 'passed')) return false;
    if (gate === 'failed' && b.safetyGate !== 'failed') return false;
    if (gate === 'tc51' && b.tc51 !== 'fail') return false;
    if (query.users && !b.decode.some(row => row.concurrency === query.users)) return false;
    const value = measurement(b, query);
    return Number.isFinite(value) && (query.min == null || (query.inclusive ? value >= query.min : value > query.min));
  });
  const sign = metrics[metric][3] ? 1 : -1;
  filtered.sort((a, b) => sign * (measurement(a, query) - measurement(b, query)) || b.date.localeCompare(a.date));
  // Put a representative of each requested group side by side before other variants.
  const buckets = hardware === 'compare' ? [1, 2] : engines.length > 1 ? engines : groups.length > 1 ? groups : [];
  const matches = (b, key) => hardware === 'compare' ? b.sparks === key
    : engines.length > 1 ? b.engine.toLowerCase() === key : b.modelId.includes(key);
  // Compare like models first. The checkpoint and launch options may still differ.
  if (hardware === 'compare' || engines.length > 1) {
    for (const anchor of filtered) {
      const pair = buckets.map(key => filtered.find(b => matches(b, key) && b.modelId === anchor.modelId
        && (hardware === 'compare' ? b.engine === anchor.engine : b.sparks === anchor.sparks)));
      if (pair.every(Boolean)) return [...new Set([...pair, ...filtered])];
    }
  }
  const first = buckets.map(key => filtered.find(b => matches(b, key))).filter(Boolean);
  return [...new Set([...first, ...filtered])];
}
