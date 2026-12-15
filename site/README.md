# Spark Bench

Static Astro site for the published DGX Spark serving benchmarks. The build
uses [the catalog](../results/catalog.json), its linked serving and tool-eval
reports, and [the standard workload](../configs/qwen-native-standard.json).
Each catalog baseline ID has a permanent path at `/models/<id>/`.

## Local build

Run from the repository root with Node 22.23.4 or newer.

```sh
npm --prefix site ci
npm --prefix site audit
ASTRO_TELEMETRY_DISABLED=1 npm --prefix site run build
npm --prefix site test
npm --prefix site run preview
```

SVGO 4.1 and css-select 6 still request css-what 7. The two npm overrides
keep both selector paths on the patched css-what 8.1.0. Remove them when
`npm --prefix site ls css-what` shows a patched parser on both paths without
overrides and the audit, build and tests pass.

Update the catalog and curated reports through the existing results workflow.
The site reads the structured measurements from the catalog and extracts
runtime provenance from the serving reports. The catalog owns checkpoint pins,
weight precision, passkey outcomes and measured latencies. Keep new report
metadata under labeled fields such as `Runtime:`, `Quantization:`, and
`Configured context:`. Record passkey outcomes explicitly. Use a pinned
recipe link in `recipe_credit` when the exact revision was known.

## Appearance

The Astro templates use HeroUI styles for buttons, cards, and chips. The shared
layout defaults to the browser's system color preference. Visitors can choose
Light or Dark in the header, and that override is saved in their browser.
Choose System to resume following the device setting.

The Workbench homepage shows the latest measured decode sweep and ranks the
five fastest configurations at concurrency 1. The bars animate once on entry
unless reduced motion is enabled. The catalog searches model names, profiles
and runtimes locally. Search terms stay out of the URL. The model family
filter combines with the other controls in shareable links such as
`/models/?family=deepseek&sparks=2`. Set each catalog model's `family` to
its published series name (for example, `Qwen` or `GLM`). The site builds
the menu from models with configurations and uses lowercase URL values.
The Advisor link opens the local questionnaire at `/ask/#advisor`.

## Installation prompts

The **Install model** button on the homepage’s latest benchmark card, catalog
cards, Top 5 rows, and benchmark pages opens a prompt visitors can copy and give
to an AI assistant. Prompts use the tested configuration, recipe and benchmark
report.
Where the report supplies launch settings in place of a recipe repository, the
prompt uses the report and model card.

## Ask Spark Bench

The home chart animates once as its rows enter the viewport. Reduced motion
and browsers without an intersection observer use the static chart. The
numeric results always display the original measurements.

Open `/ask/#advisor` to choose hardware and workload directly. More filters
holds the optional constraints. Agent workloads default to requiring a passed
tool safety gate, and long documents default to verified 240K retrieval.
Workload defaults follow the current choice. Explicit filters persist until
changed or reset. The match count uses the same ranking as the results.

The home form transfers a question to `/ask/` once through session storage.
The React island on that page submits up to 300 characters to the same-origin
`POST /api/ask` Pages Function. Cloudflare Workers AI classifies the question.
Keep sensitive data out of the question. The guided advisor works in the
browser and sends no questions. Static Astro preview has no function binding
and exercises the local fallback.

The classifier can select only enumerated filters, a chart and a secondary
measurement. The browser checks the response, applies explicit constraints,
and compiles a restricted OpenUI dashboard using IDs from the built catalog.
All figures, summaries, report links and installation prompts use published
data. No generated code runs. Install prompts require a separate manual step.
The site has no access to a private inference endpoint.

The advisor distinguishes configured context from 240K passkey evidence.
Offered concurrency can include queued requests. Tool ranking requires fully
graded evaluations. TC-51 failure searches require an explicit `fail` row.
Commercial screening removes flagged research-only or non-commercial
configurations. Verify every component's license before deployment.

The function uses the `AI` binding in `../wrangler.toml` for preview and
production. Only `/api/ask` and `/api/reports` invoke Functions. For optional related reports build with PUBLIC_REPORT_SEARCH=on, bind the matching SEARCH Vectorize index and set SEMANTIC=on. Regenerate the reviewed index after catalog changes. Results must still pass the local advisor filters. Set OPTIONAL_AI=off to suspend inference and retain local filters. Count ask_cache_hit and ask_inference events without recording questions. The edge cache stores an
enumerated interpretation for one hour under a question digest. A rotating
visitor digest counts up to six uncached calls per minute per data center.
These are best-effort limits. Cache eviction and concurrent isolates can
affect counts. Monitor Workers AI usage separately for billing. Timeouts,
invalid classifications, unavailable bindings and throttling all leave
the local filters and guided advisor available.

For a live check, submit an example twice on the same deployment. Confirm
the first response reports Workers AI and the repeat uses its cache.
Verify the chart switch, comparison link, report and installation dialog.
Include a watched site change for deployments of function or binding changes.

### Optional local OpenUI benchmark

Run `npm --prefix site run bench:openui` with `OPENUI_BASE_URL` set to an
OpenAI-compatible API base including its version path, and `OPENUI_MODEL`
set to a served model. Optional `OPENUI_API_KEY` requires HTTPS. The command
sends four synthetic questions, parses restricted statements with the same
OpenUI library and prints aggregate validity, correctness and request errors.
It saves no conversations. The site, build and CI never invoke a model for
this benchmark. Treat it as a small conformance check only.

## Cloudflare Pages

[Production](https://tomrhudson-ai.com/) also serves from
[llm-serving-bench.pages.dev](https://llm-serving-bench.pages.dev/).

| Setting | Live value |
|---|---|
| Pages project | `llm-serving-bench` |
| Git provider and repository | GitHub · `tomrhudson/llm-serving-bench` |
| Production branch | `main`, automatic deployments enabled |
| Preview branches | All non-production branches |
| Pull request comments | Enabled |
| Framework preset | None |
| Root directory | Repository root |
| Build command | `npm --prefix site ci && npm --prefix site run build` |
| Build output directory | `site/dist` |
| Production and preview variables | `NODE_VERSION=22.23.5`, `ASTRO_TELEMETRY_DISABLED=1`, `SKIP_DEPENDENCY_INSTALL=1` |
| Build watch includes | `site/*`, `results/*`, `configs/qwen-native-standard.json` |
| Build watch excludes | Empty |
| Pages custom domain | `tomrhudson-ai.com` |
| Apex DNS record | Proxied CNAME `@` → `llm-serving-bench.pages.dev`, TTL Auto |

The build command installs the pinned dependencies under `site/`. The
Cloudflare Workers & Pages GitHub app needs access to
`tomrhudson/llm-serving-bench` in its selected repositories for pushes to
trigger builds.

For a pull request, open its Pages preview and load the catalog and a
configuration link directly. After merging, confirm Pages records a
`github:push` production deployment for the merge commit, then check HTTPS
and those same routes at `tomrhudson-ai.com`.
