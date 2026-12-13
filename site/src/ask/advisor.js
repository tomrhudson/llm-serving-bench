// Derived requirements follow the workload until the visitor explicitly chooses one.
export const defaults = {
  hardware: 'one', metric: 'speed', users: '0', window: '0', gate: 'auto',
  usage: 'personal', priority: 'auto', retrieval: 'auto',
};

export function changeChoice(values, key, value) {
  const next = { ...values, [key]: value };
  if (key === 'priority' && value === 'speed') next.users = '1';
  if (key === 'users' && +value > 1 && next.priority === 'speed') next.priority = 'peak';
  return next;
}

export function advisorQuery({ metric, priority, hardware, users, window, gate, usage, retrieval }) {
  const ranking = priority === 'auto' ? metric : priority;
  return {
    metric: ranking, hardware, users: +users, window: +window, commercial: usage === 'commercial',
    gate: gate === 'auto' ? (metric === 'tools' ? 'passed' : 'any') : gate,
    retrieval: ranking === 'context' || (retrieval === 'auto' && metric === 'context')
      ? 'passed' : retrieval === 'auto' ? 'any' : retrieval,
    chart: metric === 'context' ? 'ContextChart' : 'ThroughputChart', highlight: metric,
  };
}
