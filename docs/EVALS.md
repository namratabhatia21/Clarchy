# Evaluating Clarchy's designs

Two suites check the designs Clarchy produces. Both run offline with the rule-based
planner, and both can run with any model Clarchy supports.

| Suite | Question | Cases | Command |
|---|---|---|---|
| Reference architectures | Does the design use the services a published reference uses? | 13 AWS references, [evals/aws](../evals/aws/README.md) | `clarchy eval evals/aws` |
| Brief quality | Does the design meet what the brief asks, quote it faithfully, price sensibly and ask about what's missing? | 10 briefs, [evals/briefs](../evals/briefs) | `clarchy quality evals/briefs` |

Every number on this page comes from a run of the commands it shows, on the commit that
added this page. Where a run has not been made, the page says so.

## What the brief-quality suite measures

A case is a YAML file: a brief, written in the case or taken from one of the site's
samples, the needs a reader finds in it, and the facts it leaves out.

```yaml
title: Recipe sharing app (few facts)
brief: |                       # or `sample: clinic-booking` for a site sample
  A mobile app where home cooks post their recipes with photos, ...
needs:                         # what a design must meet
  - need: Recipes can be searched by ingredient
    quote: search other people's recipes by ingredient    # the brief's own words
    capabilities: [search]     # any one of these meets it
missing: [users, traffic, data, region, availability, budget]
```

Loading a case checks that every quote is in the brief, every capability is in the
catalog and every missing fact is one of `users`, `traffic`, `data`, `region`,
`availability` and `budget`.

| Measure | How it is computed |
|---|---|
| **Requirement coverage** | Needs met / needs. A need is met when the design has a component of one of its capabilities. Shown for all briefs, and separately for the site's samples and the other briefs. |
| **Traceability** | (1) Evidence quotes found verbatim in the brief (whitespace and case ignored). (2) Those that also start and end on whole words. (3) Components that need a reason and carry a quote. The client, the build-and-deploy toolchain and the parts added to every design on purpose (`ON_PURPOSE` in `evaluation.py`) need no reason. |
| **Invented parts** | The catalog and the checks make an unknown service impossible in a finished design: a spec with an unknown capability fails validation, and a model's quotes that are not in the document are removed. So the suite counts what the checks caught: design submissions rejected, quotes removed, and runs that fell back to the rule-based planner. A rule-based run is 0 on all three by construction. |
| **Consistency across clouds** | Components (the client left out) that map to an `exact` or `close` service on AWS, Azure, Google Cloud and open source, out of all components. |
| **Cost sanity** | Warnings, not failures: no positive monthly estimate on a cloud; an estimate that drops when users, peak traffic and data grow tenfold; the dearest cloud above 3x the cheapest (`SPREAD_LIMIT`); the cheapest cloud outside 0.25x-2x of a stated budget (`BUDGET_BAND`). The thresholds are choices, set in `quality.py`. |
| **Missing information** | For each fact a case leaves out: **asked** when an open question is about it, **assumed** when an assumption is, **silent** otherwise. Topics are recognised by keywords (`FACTS` in `quality.py`). Separately, assumptions that begin "No ..." about a fact the brief *does* give are counted as contradicting it. |

Run it:

```bash
clarchy quality evals/briefs --rules --report evals/briefs/REPORT.md   # or: make quality
```

`--min-coverage 0.8` makes the command fail below that coverage.

## Results

### Rule-based planner

From `make quality` ([evals/briefs/REPORT.md](../evals/briefs/REPORT.md)) and
`make eval` ([evals/aws/REPORT.md](../evals/aws/REPORT.md)):

| Measure | Rule-based planner |
|---|---|
| Requirement coverage, 10 briefs | 87% |
| ... on the 5 site samples / on the 5 other briefs | 100% / 61% |
| Reference recall / precision, 13 AWS references | 61% / 68% |
| Evidence quotes verbatim / on whole words | 100% / 91% |
| Components that need a reason and carry a quote | 60% |
| Submissions rejected / quotes removed / fallbacks | 0 / 0 / 0 (by construction) |
| Close or exact services: AWS, Azure, Google Cloud, open source | 95%, 100%, 99%, 89% |
| Cost warnings | 6, on 5 of the 10 briefs |
| Missing facts asked about or assumed | 74% (5 of 19 filled in silently) |
| Assumptions that contradict the brief | 4 |

### Rule-based planner and models compared

| Planner | Coverage | Reference recall | Quotes on whole words | Missing facts handled | Contradicting assumptions |
|---|---|---|---|---|---|
| Rule-based | 87% | 61% | 91% | 74% | 4 |
| Claude (Anthropic API) | not run | not run | not run | not run | not run |
| Mistral (`mistral-large-latest`) | not run | not run | not run | not run | not run |
| Qwen 2.5 72B (Hugging Face) | not run | not run | not run | not run | not run |
| Qwen 2.5 7B (Ollama) | not run | not run | not run | not run | not run |

The model rows are empty because no model key was available where this page was
written, and no number here is estimated. To fill a row, run both suites with that
model configured, without `--rules`:

```bash
# Claude
export ANTHROPIC_API_KEY=...
clarchy quality evals/briefs --report evals/briefs/REPORT-claude.md
clarchy eval evals/aws --report evals/aws/REPORT-claude.md

# Mistral (needs the Mistral support from pull request #24)
export CLARCHY_LLM=mistral MISTRAL_API_KEY=...
clarchy quality evals/briefs --report evals/briefs/REPORT-mistral.md
clarchy eval evals/aws --report evals/aws/REPORT-mistral.md

# An open model on Hugging Face (default Qwen/Qwen2.5-72B-Instruct)
export CLARCHY_LLM=huggingface HF_TOKEN=hf_...
clarchy quality evals/briefs --report evals/briefs/REPORT-qwen72b.md
clarchy eval evals/aws --report evals/aws/REPORT-qwen72b.md

# A small open model on your machine
ollama pull qwen2.5:7b
export CLARCHY_LLM=ollama CLARCHY_MODEL=qwen2.5:7b
clarchy quality evals/briefs --report evals/briefs/REPORT-qwen7b.md
clarchy eval evals/aws --report evals/aws/REPORT-qwen7b.md
```

Each report names the model it ran on. A model run calls the model several times per
brief (23 briefs in all), so it costs money on paid APIs. A run whose model fails
part-way falls back to the rule-based draft, and the report counts it under
"fell back"; those runs are not the model's work.

## Failure cases

From the rule-based run above. Each cause was traced in the code.

**1. Coverage drops on briefs the rules weren't written against.** The five site samples
score 100%; the five new briefs score 61%. Misses:

- *Sales analytics warehouse* (25%): no warehouse, no ETL. The analytics pattern in
  `planner/rules.py` needs "data warehouse" and the brief says "a warehouse they can
  query with SQL". The ETL pattern needs "nightly" and the brief says "Every night".
- *Legal research assistant* (50%): no retrieval (RAG), so no vector search, no
  document store and no guardrails. The pattern looks for "RAG", "retrieval" or "our /
  company documents"; the brief says "answers drawn from the firm's 30,000 past opinions
  and contracts".
- *Recipe sharing* (75%): no search. The pattern needs a person right before "search"
  ("users search"); the brief says "post their recipes with photos, search other
  people's recipes".
- *Partner API* (75%): webhook retries for a day get no queue or workflow.
- *Concert ticket sales* (80%): no CDN for a 50,000-person spike in the first minute.

**2. Evidence quotes cut mid-word.** 7 of 77 quotes start or end inside a word, for
example the clinic booking's audit component: "ent history, so it must follow HIPAA:
every access to patient data is audited, ...". `Reading.quote` in `planner/rules.py`
trims a sentence longer than 180 characters to 70 characters either side of the match,
without moving to a word boundary. The quotes are still verbatim, so the agent's quote
check would keep them.

**3. Assumptions that say a stated fact is missing.** 4 times:

- *Sales analytics* ("analysts in Canada") and *Concert ticket sales* ("concerts in
  Brazil") both get "No region was mentioned, so the design uses US East." Clarchy has
  no Canadian or South American region, and the rules write the same sentence whether
  the brief names no place or names one Clarchy doesn't offer.
- *Sales analytics* ("Our 40 analysts") and *Legal research assistant* ("About 200
  lawyers") get "No user numbers were given": the user count is not recognised when
  the people are named by role.

**4. Data volume is filled in silently.** In all 5 briefs that leave it out, the design
neither asks nor states an assumption; pricing then uses 20 GB
(`pricing.py`, `req.data_gb or 20`). The rules have open questions for users, traffic,
region and budget, and an assumption for availability, but nothing for data.

**5. Cost warnings.** The cheapest cloud is under a quarter of the stated budget for the
claims agent (0.03x), invoice processing (0.06x), the field service assistant (0.10x)
and sales analytics (0.13x). That is not wrong in itself, but the two AI briefs (claims
and field service) handle tens of thousands of documents or questions a month, so it is
worth checking the model and token estimates. The partner API costs 2.55x its budget at
5,000 requests a second. The claims agent's clouds differ 3.03x ($169 on Google Cloud to
$512 on AWS).

**6. Weaker matches.** Every design's source control maps to a `partial` service on AWS,
and the LLM traces component to a `partial` one on Google Cloud. On open source, the
archive, CDN, DNS, event bus and coding assistant components are `partial` or have no
match in at least one design, which is why open source scores 89%.

## Limits of this suite

- **The cases were written for this suite.** The needs, quotes and missing facts of the
  10 briefs were written while building it and have not been reviewed independently. The 5 new briefs were written before the rule-based planner was run on
  them, but they still reflect one view of what each brief asks. Treat the numbers as
  a regression check more than a benchmark.
- **Coverage is generous.** A need is met by any component of the right capability,
  whatever its quote or configuration.
- **Missing facts are matched by keywords.** A question about "storage" counts as
  asking about data volume. The report shows which assumption or question matched.
- **Cost checks are relative.** There are no true prices to compare with, so the suite
  only flags estimates that are inconsistent with themselves, with the load or with
  the budget.
- **10 briefs is small.** One brief moves coverage by several points.

## Adding a case

Put a YAML file in `evals/briefs`. Write the brief in your own words, or name a sample
with `sample:`. List each need a reader would expect the design to meet, with the
brief's words that ask for it and every capability that would meet it
(listed in `src/clarchy/data/capabilities.yaml`). List the facts the brief leaves out on purpose.
Then run `make quality` and commit the new report with the case.
