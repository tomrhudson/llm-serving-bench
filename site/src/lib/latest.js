// Use the local measurement date first. Older reports only have day precision.
export function newestFirst(a, b) {
  return b.date.localeCompare(a.date)
    || (b.measured_at ? Date.parse(b.measured_at) : 0) - (a.measured_at ? Date.parse(a.measured_at) : 0);
}

export function latestPilotFirst(a, b) {
  return newestFirst(a.external_evals, b.external_evals);
}

export function latestBenchmark(baselines) {
  for (const config of baselines) {
    const decode = config.decode.filter(row => Number.isFinite(row.output_tps));
    if (decode.length) return { config, decode };

    const tool = config.tool_eval;
    if (tool?.status === 'complete' && tool.completion_rate === 100
        && Number.isFinite(tool.score_mean) && Number.isFinite(tool.pass_hat_3)) {
      return { config, tool };
    }
  }
}
