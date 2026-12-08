# How Clarchy is designed

This page explains how Clarchy is put together and why. The reasons come from the
decision records in [docs/decisions](decisions), the commit history and the code. Where
the code shows *what* was done but nothing records *why*, the page says so with an
**Open question** for the author instead of guessing; they are collected at the end.

For running Clarchy, see the [README](../README.md); for how designs are evaluated, see
[EVALS.md](EVALS.md); for threats to clarchy.com, see the
[threat model](threat-model.md); for the look of the site, see
[VISUAL-DESIGN.md](VISUAL-DESIGN.md).

## What it does

Clarchy turns a requirements document into a cloud architecture: a diagram, an
explanation of every choice, the workflows, a cost estimate and the questions the
document leaves open. The design is made once, then shown on AWS, Azure, Google Cloud
and open source, so the four are a like-for-like comparison.

## Principles

Each principle is a decision record; the record has the context and the trade-offs.

| Principle | Why | Record |
|---|---|---|
| A design is written in cloud-neutral **capabilities**, and each cloud maps them to its services | Comparing three separately generated designs, each with its own sizing, would not be fair | [0001](decisions/0001-cloud-neutral-spec.md) |
| **The model proposes, code calculates.** Prices, diagram layout and validation are code | Models give plausible but sometimes wrong prices and inconsistent layouts; trust is the point | [0003](decisions/0003-llm-proposes-code-calculates.md), [0007](decisions/0007-cost-estimates-from-price-lists.md) |
| The AI planner designs **through tools**, and every result is checked | No invented services, no unexplained choices, no quotes the document never said | [0004](decisions/0004-agent-designs-with-mcp-tools.md) |
| A **rule-based planner** does the same job with no model | Clarchy always works offline, and is the fallback when a model fails ([README](../README.md)) | [0004](decisions/0004-agent-designs-with-mcp-tools.md) |
| Every design gets a **security baseline** | 19 of 22 designs checked lacked a firewall, encryption keys or an audit trail when the brief didn't ask | [0010](decisions/0010-security-records-and-policies-in-every-design.md), [0017](decisions/0017-a-security-baseline-in-every-design.md) |
| Plans run **in the visitor's browser** | No backend to pay for and no API key to hold; uploads stay in the browser | [0008](decisions/0008-plans-run-in-the-browser.md) |
| **Free services only** for hosting and data refresh | Stated in the context of [0011](decisions/0011-accounts-and-credits-on-the-edge.md) and [0014](decisions/0014-daily-prices-for-every-region.md) | - |
| **Prices from the providers' own price data**, per region, daily | Prices must be traceable and current without hand editing | [0007](decisions/0007-cost-estimates-from-price-lists.md), [0014](decisions/0014-daily-prices-for-every-region.md) |

> **Open question Q1.** The engine is Python, and the website runs that same Python in
> the browser through Pyodide (about 15 MB on first use, per ADR 0008). Nothing records
> why Python was chosen over, for example, TypeScript, which would run in the browser
> natively. Was it for the MCP and Anthropic SDKs, for pydantic, for familiarity, or
> something else?

## The parts

```mermaid
flowchart LR
  Doc[Requirements<br/>text, PDF, Word, Excel] --> Ingest[ingest.py]
  Ingest --> Pipeline
  subgraph Pipeline[planner/pipeline.py]
    direction LR
    Read[read] --> Understand[understand] --> Design[design] --> Security[security] --> Toolchain[toolchain] --> Workflows[workflows] --> Map[map]
  end
  Design -. rules .-> Rules[planner/rules.py]
  Design -. model .-> Agent[planner/agent.py] -- tools --> Tools[tools.py]
  Pipeline --> Spec[(Cloud-neutral spec<br/>spec.py)]
  Spec --> Mapping[mapping.py<br/>+ data/mappings] --> Out
  subgraph Out[For each cloud]
    Render[render_doc.py<br/>diagram]
    Pricing[pricing.py<br/>cost]
    Explain[explain.py<br/>explanation]
  end
  Out --> CLI[cli.py] & Web[web.py] & Site[export.py + site.py<br/>static site] & MCP[mcp_server.py]
```

| Part | Files | Job |
|---|---|---|
| Spec | `spec.py` | The cloud-neutral design: requirements, components (each a capability, with sizing, rationale and evidence quotes), edges, workflows, assumptions, open questions and how it was made. Pydantic validates every spec, whoever wrote it. |
| Catalog | `catalog.py`, `data/*.yaml` | The data Clarchy is built on: 42 capabilities, 8 regions, a mapping file per provider, starter patterns, sample briefs, price books and service directories. |
| Reading | `ingest.py` | Turns typed text, PDF, Word and Excel into plain text, with a size limit. |
| Planning | `planner/` | The pipeline below. |
| Mapping | `mapping.py` | Resolves each capability to one provider's service, with a fidelity (`exact`, `close`, `partial`) and a note when it isn't exact. |
| Security baseline | `security.py` | Adds the web firewall, secrets, encryption keys, audit trail and monitoring every design gets. |
| Toolchain | `delivery.py` | Derives source control, build, registry, deploy and infrastructure as code from the runtime design. |
| Workflows | `workflows.py` | Derives step-by-step request, async and data flows from the design's graph. |
| Cost | `pricing.py`, `data/prices` | A neutral usage model turns sizing and requirements into quantities; billing models and price books turn them into money. |
| Diagrams | `render.py`, `render_doc.py`, `icons.py` | Deterministic SVG. Each cloud is drawn the way its own documentation draws one; open source keeps Clarchy's cards. |
| Explanation and policies | `explain.py`, `policies.py` | Why each service was chosen, its alternatives, and which AI and data policies apply. |
| Tools | `tools.py`, `mcp_server.py`, `planner/toolbox.py`, `planner/local_toolbox.py` | One implementation of Clarchy's tools, served to the agent, over MCP to other clients, or in-process in the browser. |
| Front ends | `cli.py`, `web.py`, `export.py`, `site.py`, `browser.py`, `static/` | The command line, a local web app, and the static site with its in-browser engine. |
| Prices and directories | `aws_prices.py`, `azure_prices.py`, `gcp_prices.py`, `directory.py` | Refresh price books and each cloud's list of services from the providers. |
| Evaluation | `evaluation.py`, `quality.py`, `evals/` | Compare designs with reference architectures, and score them brief by brief ([EVALS.md](EVALS.md)). |

## Planning

`run_plan` in `planner/pipeline.py` always runs the same seven stages and streams an
event for each, which the web page shows as the run's progress:

1. **Read**: the document as plain text, with any answers to an earlier plan's
   questions appended (`planner/answers.py`), so re-planning builds on them.
2. **Understand** and 3. **Design**: by the rules, or by a model.
4. **Security**: the baseline, added to whatever the design step returned.
5. **Toolchain** and 6. **Workflows**: derived by code; a model may write the workflows.
7. **Map**: to every provider.

**The rule-based planner** (`planner/rules.py`) reads the text with regular expressions:
numbers (users, peak traffic, data, availability, budget, developers, retention),
compliance regimes, a region, and 35 needs (uploads, payments, search,
retrieval, agents, streams and so on), each with the sentence that shows it. It then
builds the design step by step (`_Draft`). Every component it adds carries a rationale,
and an evidence quote when one sentence called for it. What the document doesn't say
becomes an assumption or an open question, using the defaults in `spec.py`.

**The AI planner** (`planner/agent.py`, ADR 0004) uses the model for three steps only:

- **understand**: structured output, against a JSON schema;
- **design**: a tool-use loop with seven tools (`AGENT_TOOL_NAMES` in `tools.py`). It
  ends only when the model calls `submit_design` with a spec that validates and maps
  to every provider; otherwise the errors go back to the model, for up to 14 turns.
  Quotes not found in the document are removed;
- **workflows**: structured output, naming only real component ids.

Any model failure falls back to the rule-based planner, and the run says so.

The agent reaches a model through a small `LLM` interface (`planner/llm.py`): Claude on
the Anthropic API or Amazon Bedrock, or any OpenAI-compatible endpoint through
`planner/openai_compat.py`, which translates requests and replies so the same loop
runs on every model. Tests drive the whole loop with a scripted model.

> **Open question Q2.** The design loop stops after 14 turns (`MAX_DESIGN_TURNS`).
> ADR 0004 states the number but not how it was chosen.

> **Open question Q3.** The default open models are `Qwen/Qwen2.5-72B-Instruct` on
> Hugging Face and `qwen2.5:7b` on Ollama (`planner/openai_compat.py`). Nothing records
> why these models were chosen.

## Data

Most of what Clarchy knows is data, not code, so adding a cloud or a service is mostly a
YAML change (ADR 0001):

- `capabilities.yaml`: each capability's tier and category. Tests require every
  provider to map every capability, so adding one forces a decision for every cloud.
- `mappings/<provider>.yaml`: the service for each capability, its fidelity, a note,
  documentation links, alternatives and where it sits in the diagram.
- `regions.yaml`: the regions offered and each cloud's region code.
- `patterns/`: starter designs the agent can adapt; `samples/`: the site's sample briefs.
- `prices/`: a price book per cloud and the billing models (`models.yaml`).
- `directory/`: every service each cloud lists, from its own product list.

> **Open question Q4.** Clarchy offers eight regions: US East, US West, Western Europe,
> Central Europe, the United Kingdom, India (West), Singapore and Australia (East).
> Nothing records why these eight. Briefs set in Canada, Brazil, Japan or the Middle East
> get US East and an assumption that says so.

## Cost

`pricing.estimate` prices one design on one cloud. The usage model turns each
component's sizing and the requirements into quantities (requests, GB-months, hours,
active users), each with the assumption it rests on. Estimates cover 1, 6, 12 and 36
months with growth, free allowances and commitment rates (ADR 0007).

Where prices come from:

| Cloud | Source | Refresh |
|---|---|---|
| AWS | AWS Price List API, every offered region | Daily, by the Prices workflow (`prices.yml`, 04:41 UTC), which commits only when a price changes |
| Azure | Azure Retail Prices API, 55 named meters per region; a few prices the API lacks stay hand-compiled and are labelled approximate | Daily, same workflow |
| Google Cloud | Google's pricing pages, compiled by hand and labelled approximate | By hand; the Cloud Billing Catalog API needs a `GCP_API_KEY` secret the repository doesn't have |
| Open source | Not priced: no list price for running software yourself | - |

> **Open question Q5.** When a brief doesn't give them, designs are sized for 10,000
> users, 20 GB of data and 600 requests per user a month (`DEFAULT_USERS`,
> `DEFAULT_DATA_GB` and `REQUESTS_PER_USER_MONTH` in `spec.py`). Average load is taken
> as 30% of the stated peak (`pricing.py`), events from 1,000 a second become a stream
> (`STREAM_RATE` in `rules.py`), and one request in 50 is assumed to be a search.
> Nothing records where these numbers come from. Are they rules of thumb, from a
> source, or placeholders to revisit?

> **Open question Q6.** Is adding a `GCP_API_KEY`, so Google Cloud prices refresh like
> the others, planned, or should Google Cloud stay hand-compiled?

## Diagrams

Layout is deterministic code, never the model's output (ADR 0003), so the same spec
always gives the same drawing; golden files in the tests pin it. Each cloud is drawn in
its own documentation's style (ADR 0016): AWS and Azure with their official icons,
bundled unmodified under their terms (ADR 0012), and groups for the cloud, region,
network and subnets; Google Cloud with product cards on grey zones. The request
workflow is numbered on the links and written out underneath.

## Where it runs

| Where | How |
|---|---|
| Command line | `clarchy plan`, `render`, `explain`, `eval`, `quality` and more (`cli.py`) |
| Local web app | `clarchy serve` (`web.py`): the same pages as the site, with a server-side planner that can use Claude or other MCP servers |
| MCP clients | `clarchy mcp` (`mcp_server.py`): Claude Desktop, Claude Code or any MCP client can draft, validate, map, price and draw designs |
| clarchy.com | A static site (`clarchy export-site`): one page per address, rendered before it is sent (ADR 0013), and the Python engine in the browser with Pyodide (ADR 0008). Samples replay recorded runs; typed or uploaded briefs are planned live. |

**Hosting.**

- **Production:** clarchy.com is the Cloudflare Worker `clarchy`, serving `site/` as
  static assets (`wrangler.jsonc`). Cloudflare Workers Builds builds every push with
  `make prices site`.
- **Previews:** every branch gets a preview build. The `dev` branch's preview shows
  the full site.
- **Coming soon:** on the production build, the variable `CLARCHY_COMING_SOON=1`
  replaces the site with a single Coming soon page, which allows no scripts.
- **Fallback:** the Pages workflow can also deploy to Cloudflare when run by hand, and
  publishes to GitHub Pages when Pages is turned on.

> **Open question Q7.** ADR 0008 describes the site on GitHub Pages; it moved to a
> Cloudflare Worker on 2 October (commit `74defb2`). Nothing records why Cloudflare was
> chosen over GitHub Pages, or whether the GitHub Pages copy is still wanted. The
> workflow still publishes there when Pages is on.

> **Open question Q8.** clarchy.com shows Coming soon at the author's request, and the
> full site runs on the `dev` preview to show people. What needs to be true before the
> full site goes live on clarchy.com?

## Security

- **The site:** security headers on every page (`export.py`, `site_policy`).
  - The content security policy allows scripts only from the site and Pyodide's
    versioned folder, and requests to any HTTPS address or localhost, because the
    visitor chooses the model endpoint.
  - Pages have no inline scripts.
- **Tokens:** a visitor's model token stays in session storage and goes only to the
  endpoint they chose.
- **Supply chain:** outside code in the workflows is pinned and the CI token is
  limited (`tests/test_supply_chain.py`).
- **Threat model:** [threat-model.md](threat-model.md); how to report a vulnerability:
  [SECURITY.md](../SECURITY.md).
- **Every design:** the security baseline (ADR 0017), and policy checks for AI and data
  rules (ADR 0010).

## Licence

Clarchy is under the Apache License 2.0. `NOTICE` lists what stays under its owners'
terms: the cloud icons, the open-source project logos, the fonts and the service lists
(commit `283bfda`).

> **Open question Q9.** Nothing records why Apache-2.0 was chosen over, for example,
> MIT. Its patent grant is the usual reason; is that why?

## Decisions that changed

| Was | Now | Record |
|---|---|---|
| No provider icons bundled | Official AWS and Azure icons, unmodified | [0002](decisions/0002-no-bundled-provider-icons.md) → [0012](decisions/0012-official-aws-icons-in-aws-diagrams.md) |
| The public site only replayed recorded runs | Plans run in the browser | [0005](decisions/0005-static-demo-replays-recorded-runs.md) → [0008](decisions/0008-plans-run-in-the-browser.md) |
| Sign-ups, free-diagram credits and a Pro waitlist on the Worker, in a D1 database | Withdrawn: Clarchy is an open-source side project, so there is nothing to sign up for. No one had signed up. | [0011](decisions/0011-accounts-and-credits-on-the-edge.md) |
| Security parts only when the brief asked | A baseline in every design | [0010](decisions/0010-security-records-and-policies-in-every-design.md) → [0017](decisions/0017-a-security-baseline-in-every-design.md) |
| Prices in one region per cloud, refreshed weekly | Every region, daily | [0007](decisions/0007-cost-estimates-from-price-lists.md) → [0014](decisions/0014-daily-prices-for-every-region.md) |
| Prepaid credits entered on the cost view | Removed, to keep the cost view to list prices | [0010](decisions/0010-security-records-and-policies-in-every-design.md) |
| A copy of the site on a Hugging Face static Space | Removed: the workflow never published, since the repository has no `HF_TOKEN`; the `dev` preview shows the site instead | commit `0a62a1f` |

## Open questions

These are places where the code or history shows what was done but not why. Answers
can go into this page, or into a decision record where the choice deserves one.

| | Question | Where |
|---|---|---|
| Q1 | Why Python for the engine, given the site runs it through Pyodide? | [Principles](#principles) |
| Q2 | How was the 14-turn limit for the design loop chosen? | [Planning](#planning) |
| Q3 | Why Qwen 2.5 72B and Qwen 2.5 7B as the default open models? | [Planning](#planning) |
| Q4 | Why these eight regions? | [Data](#data) |
| Q5 | Where do the sizing defaults come from (10,000 users, 20 GB, 600 requests per user a month, 30% of peak, 1,000 events a second, one search in 50 requests)? | [Cost](#cost) |
| Q6 | Will Google Cloud prices be refreshed from its API? | [Cost](#cost) |
| Q7 | Why Cloudflare rather than GitHub Pages, and is the GitHub Pages copy still wanted? | [Where it runs](#where-it-runs) |
| Q8 | What needs to be true before clarchy.com shows the full site? | [Where it runs](#where-it-runs) |
| Q9 | Why Apache-2.0? | [Licence](#licence) |

The brief-quality suite's cost thresholds (`SPREAD_LIMIT` and `BUDGET_BAND` in
`quality.py`) were also set when the suite was written, without data behind them;
[EVALS.md](EVALS.md) says so.
