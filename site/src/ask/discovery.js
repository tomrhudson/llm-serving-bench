// Only compare records already eligible under the measured-data constraints.
export function named(catalog, text) {
  const tokens = new Set(text.toLowerCase().match(/[a-z0-9_.-]+/g));
  const requested = catalog.filter(row=>tokens.has(row.id.toLowerCase()));
  return requested.length ? requested.map(row=>row.id) : undefined;
}

export function reportSummary(row) {
  const speed=row.decode.find(point=>point.concurrency===1)?.output_tps;
  const sections=[];
  if (Number.isFinite(speed)) sections.push('Single-stream decode reached '+speed.toFixed(2)+' tok/s.');
  if (row.passkey_status==='passed') sections.push('This run passed 240K retrieval.');
  if (row.safetyGate==='failed') sections.push('The tool safety check failed.');
  return sections.join(' ');
}
