import { comparableTool } from '../ask/discovery.js';
import { newestFirst } from './latest.js';
import catalog from '../../../results/catalog.json';
import suite from '../../../configs/qwen-native-standard.json';

export const repository = 'https://github.com/tomrhudson/llm-serving-bench';
const reports = import.meta.glob('../../../results/*.md', {
  eager: true, import: 'default', query: '?raw',
});
const integer = new Intl.NumberFormat('en-US');
const decimal = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const unavailable = 'Unavailable';
export const number = (value) => value == null ? unavailable : integer.format(value);
export const rate = (value) => value == null ? unavailable : decimal.format(value);
export const reportUrl = (file) => `${repository}/blob/main/results/${file}`;
export const modelUrl = (id) => `/models/${id}/`;
export const displayDate = (value) => new Intl.DateTimeFormat('en-US', {
  dateStyle: 'medium', timeZone: 'UTC',
}).format(new Date(value));

function readReport(file) {
  const report = reports[`../../../results/${file}`];
  if (!report) throw new Error(`Missing published report: ${file}`);
  return report;
}

function plain(text = '') {
  return text.replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/\*\*|`/g, '').trim();
}

function field(markdown, name) {
  // A labeled Markdown list item may continue on an indented line.
  const pattern = new RegExp(`^[-*] (?:\\*\\*)?(?:${name})(?:\\*\\*)?: *(?:\\*\\*)?([^\\n]*(?:\\n {2,}[^\\n]+)*)`, 'im');
  return markdown.match(pattern)?.[1].replace(/\n\s+/g, ' ').trim();
}

function recipe(credit, report) {
  const links = [...credit.matchAll(/\[([^\]]+)\]\((https:\/\/[^)]+)\)/g)];
  const source = links.find(([, , url]) => url.startsWith('https://github.com/')) ?? links[0];
  if (!source) return { text: plain(credit) || unavailable };

  const [, title, href] = source;
  const url = new URL(href);
  const [, author, repo, refKind, ref] = url.pathname.split('/');
  const revision = url.hostname === 'github.com' && /^[a-f\d]{7,40}$/i.test(ref ?? '') && refKind === 'tree' ? ref : undefined;
  const reportedRevision = field(report, 'Runtime recipe commit|Recipe commit')?.match(/[a-f\d]{7,40}/i)?.[0];
  const pinned = revision ?? (url.hostname === 'github.com' ? reportedRevision : undefined);
  return {
    text: plain(credit),
    title,
    author,
    revision: pinned,
    href: pinned ? `${url.origin}/${author}/${repo}/tree/${pinned}` : href,
    label: url.hostname === 'github.com' ? 'Recipe' : 'Model card',
  };
}

function parseContext(baseline, report) {
  const configured = report.match(/\b([\d,]+)[- ]token request window\b/i)?.[1]
    ?? plain(field(report, 'Configured context|Context length')).match(/^([\d,]+)/)?.[1];
  const configuredTokens = configured ? Number(configured.replaceAll(',', '')) : baseline.context_tokens;
  const prefill = [...(baseline.prefill ?? [])];

  const passed = baseline.passkey_status === 'passed';
  const skipped = baseline.passkey_status === 'not_run';
  if (prefill.some((row) => row.input_tokens === 245760) === skipped) {
    throw new Error(`Inconsistent passkey evidence for ${baseline.id}`);
  }

  const longest = Math.max(0, ...prefill.map((row) => row.input_tokens));
  return {
    configuredTokens,
    testedTokens: longest || undefined,
    validatedTokens: passed && !skipped ? 245760 : undefined,
    validation: skipped ? 'Passkey not run' : passed ? 'Passkey passed' : 'Passkey failed',
    prefill: prefill.sort((a, b) => a.input_tokens - b.input_tokens),
  };
}

function runtimeProvenance(report, runtime) {
  const runtimeText = field(report, 'Runtime|Serving engine|Engine')
    ?? report.match(/\bRuntime: ([^\n]*?)(?:\. |$)/m)?.[1];
  const image = field(report, 'Runtime image(?: digest)?|Container image|Image digest');
  const first = plain(runtimeText).split(/(?<=[\w`])\.\s|; /)[0];
  return [first && first !== runtime ? first : '', plain(image)].filter(Boolean).join(' · ') || unavailable;
}

export function installPrompt(config) {
  const report = readReport(config.report);
  const hasRecipe = config.recipe.label === 'Recipe';
  const settings = field(report, 'Serving configuration|Serving settings|Serving');
  if (!hasRecipe && !settings) return;

  const pin = ({ repository, revision }) =>
    repository && revision && `https://huggingface.co/${repository}/tree/${revision}`;
  const checkpoint = pin(config.checkpoint) || field(report, 'Checkpoint') || field(report, 'Model');
  const weights = checkpoint?.match(/\]\((https:\/\/huggingface\.co\/[^)\s]+)\)/)?.[1] ?? plain(checkpoint);
  const drafter = pin(config.checkpoint.drafter ?? {}) || field(report, 'Drafter');
  const configuration = [
    `Configuration: ${config.label}`,
    `Hardware: ${config.hardware}`,
    `Runtime: ${config.runtime}`,
    config.runtimeProvenance !== unavailable && `Tested runtime: ${config.runtimeProvenance}`,
    config.configuredTokens && `Configured context: ${number(config.configuredTokens)} tokens`,
    config.recipe.href && `${hasRecipe ? 'Serving recipe' : 'Model card'}: ${config.recipe.href}`,
    weights && weights !== config.recipe.href && `Tested checkpoint: ${weights}`,
    drafter && `Tested drafter: ${drafter}`,
    settings && `Tested serving settings: ${plain(settings)}`,
    `Benchmark report: ${reportUrl(config.report)}`,
  ].filter(Boolean).join('\n');

  const followSources = hasRecipe
    ? 'Read the recipe README at the linked revision and the benchmark report. Use the recipe’s install and launch steps with the checkpoint and serving settings documented for this run.'
    : 'Read the benchmark report and model card. Use the reported runtime, checkpoint revision, and launch settings to reproduce this configuration.';

  return `Install and serve this Spark Bench configuration on my NVIDIA DGX Spark setup.

${configuration}

1. Inspect the target host or hosts first. Check the Spark count, available memory and disk, runtime prerequisites, and any port or GPU conflicts. For a multi-Spark setup, verify the node-to-node links and SSH access. Tell me what is missing if the machine or cluster does not meet the requirements.
2. ${followSources} Check the checkpoint and any drafter license for my intended use. If a documented revision or setting is unavailable, explain the difference before substituting it.
3. Install and start the model using host-specific paths and settings. Ask before interrupting an existing service or exposing the endpoint beyond the local network.
4. Verify that the API lists the model and completes a short inference request. Report the endpoint, model ID, changes made, and how to stop or restart the service.`;
}

if (catalog.schema_version !== 6) throw new Error('Unsupported benchmark catalog schema');
const models = new Map(catalog.models.map((model) => [model.id, model]));

export const baselines = catalog.baselines.map((baseline) => {
  const report = readReport(baseline.report);
  const title = plain(report.match(/^# (.+)$/m)?.[1]) || baseline.label;
  // Use the measurement date when the report distinguishes it from its date label.
  const date = report.match(/^Date: \d{4}-\d{2}-\d{2} \(measured (\d{4}-\d{2}-\d{2})\)/m)?.[1] ?? baseline.date;
  const sparks = Number(baseline.hardware.match(/^(\d+)\s*[x×]\s*NVIDIA DGX Spark/i)?.[1]);
  const model = models.get(baseline.model_id);
  if (!sparks || !model) throw new Error(`Unrecognized hardware or model in ${baseline.id}`);

  if (!model.family?.trim()) throw new Error(`Missing model family for ${model.id}`);

  const tool = baseline.tool_eval;
  if (tool) readReport(tool.report); // Fail the build on a dangling report.
  if (baseline.external_evals) readReport(baseline.external_evals.report);
  return {
    ...baseline,
    toolOnly: Boolean(tool && !baseline.decode.length),
    ...parseContext(baseline, report),
    date,
    model,
    title,
    sparks,
    engine: baseline.runtime.startsWith('vLLM') ? 'vLLM' : baseline.runtime,
    c1: baseline.decode?.find((row) => row.concurrency === 1),
    quantization: baseline.checkpoint.quantization ?? unavailable,
    runtimeProvenance: runtimeProvenance(report, baseline.runtime),
    recipe: recipe(baseline.recipe_credit ?? '', report),
    safetyGate: tool?.safety_passed == null ? 'unavailable' : tool.safety_passed ? 'passed' : 'failed',
    toolStatus: tool?.status ?? 'unavailable',
    comparativeTool: comparableTool(tool),
  };
}).sort(newestFirst);

// Send only curated fields needed by the advisor to the browser.
export function advisorCatalog() {
  return baselines.map(b => {
    const { id, label, engine, runtime, sparks, configuredTokens, date, c1, decode,
      prefill, soak, passkey_status, safetyGate, toolStatus, comparativeTool,
      recommendation, report, tool_eval: tool } = b;
    const tc51 = tool && readReport(tool.report).match(/^\| TC-51 \| [A-O] \| (\w+) \|/m)?.[1];
    return {
      id, label, engine, runtime, sparks, configuredTokens, date, c1, decode, prefill, soak,
      passkey_status, safetyGate, toolStatus, comparativeTool, recommendation, tc51,
      modelId: b.model_id, name: label.split(' (')[0], href: reportUrl(report), install: installPrompt(b),
      restricted: /non.commercial|CC BY-NC|research.only/i.test(readReport(report) + '\n' + recommendation),
      tool_eval: tool && { score_mean: tool.score_mean, href: reportUrl(tool.report) },
    };
  });
}

export const modelGroups = [...models.values()].map((model) => ({
  ...model,
  configs: baselines.filter((baseline) => baseline.model_id === model.id),
})).filter((model) => model.configs.length > 0)
  .sort((a, b) => Number(b.configs.length > 1) - Number(a.configs.length > 1) || a.name.localeCompare(b.name));

export const modelFamilies = [...new Set(modelGroups.map(model => model.family))].sort();
export const engines = [...new Set(baselines.map((baseline) => baseline.engine))].sort();
export const sparkCounts = [...new Set(baselines.map((baseline) => baseline.sparks))].sort((a, b) => a - b);

export function peakDecode(points) {
  let peak;
  for (const point of points ?? []) {
    if (point.output_tps != null && (!peak || point.output_tps > peak.output_tps)) peak = point;
  }
  return peak;
}

const decode = suite.scenarios.find((scenario) => scenario.name === 'decode-c1');
const soak = suite.scenarios.find((scenario) => scenario.name.startsWith('soak-'));
const passkey = suite.scenarios.find((scenario) => scenario.name === 'needle-240k-c1');
export const decodeWorkload = `~${decode.prompt_tokens} input / ${decode.output_tokens} output tokens per request`;
export const soakWorkload = `~${soak.prompt_tokens} input / ${soak.output_tokens} output tokens per request`;
export const passkeyTokens = passkey.prompt_tokens;
export const soakMinutes = soak.duration_seconds / 60;
export const soakConcurrency = soak.concurrency;

export function benchmarkLeaders(sparks) {
  const configs = new Map(baselines.map((config) => [config.id, config]));

  function rank(measure, direction = -1) {
    // Rank the same catalog series shown in the README and detail pages.
    const ranked = catalog.baselines.flatMap((baseline) => {
      const config = configs.get(baseline.id);
      if (sparks != null && config.sparks !== sparks) return [];
      const result = measure(baseline);
      return Number.isFinite(result?.value) ? [{ ...result, config }] : [];
    }).sort((a, b) => direction * (a.value - b.value) || b.config.date.localeCompare(a.config.date) || a.config.id.localeCompare(b.config.id));

    const seen = new Set();
    const leaders = [];
    for (const row of ranked) {
      if (seen.has(row.config.model_id)) continue;
      seen.add(row.config.model_id);
      leaders.push(row);
      if (leaders.length === 5) break;
    }
    return leaders;
  }

  return {
    decode: rank((baseline) => {
      const peak = peakDecode(baseline.decode);
      return { value: peak?.output_tps, concurrency: peak?.concurrency };
    }),
    prefill: rank((baseline) => ({
      value: baseline.passkey_status === 'passed'
        ? baseline.prefill.find((point) => point.input_tokens === passkeyTokens)?.ttft_p95_seconds
        : undefined,
    }), 1),
    soak: rank((baseline) => {
      const result = baseline.soak;
      if (result?.minutes === soakMinutes && result.concurrency === soakConcurrency && result.errors === 0) {
        return { value: result.output_tps };
      }
    }),
  };
}
