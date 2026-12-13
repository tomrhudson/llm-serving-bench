// The model selects a view and a set of filters. It cannot supply text, URLs,
// executable UI, scores or identifiers to the renderer.
export const choices = {
  metric: ['speed', 'peak', 'soak', 'tools', 'context', 'latency', 'unsupported'],
  hardware: ['any', 'one', 'two', 'compare'],
  gate: ['any', 'passed', 'failed', 'tc51'],
  retrieval: ['any', 'passed'],
  chart: ['ThroughputChart', 'ContextChart'],
  highlight: ['speed', 'tools', 'context', 'soak', 'latency'],
};

export function validIntent(value) {
  return value && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).length === Object.keys(choices).length
    && Object.entries(choices).every(([key, allowed]) => allowed.includes(value[key]));
}
