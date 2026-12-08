# Evaluating Clarchy's designs

Two suites check the designs Clarchy produces. Both run offline with the rule-based
planner, and both can run with any model Clarchy supports.

| Suite | Question | Cases | Command |
|---|---|---|---|
| Reference architectures | Does the design use the services a published reference uses? | 13 AWS references, [evals/aws](../evals/aws/README.md) | `clarchy eval evals/aws` |
| Brief quality | Does the design meet what the brief asks, quote it faithfully, price sensibly and ask about what's missing? | 10 briefs, [evals/briefs](../evals/briefs) | `clarchy quality evals/briefs` |

Every number on this page comes from a run of the commands it shows: the "first run"
figures on the commit that added this page, the others on the commit that fixed the
failures it found. Where a run has not been made, the page says so.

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
`make eval` ([evals/aws/REPORT.md](../evals/aws/REPORT.md)). "First run" is the suite's
first run; "now" is after the fixes listed under failure cases.

| Measure | First run | Now |
|---|---|---|
| Requirement coverage, 10 briefs | 87% | 100% |
| ... on the 5 site samples / on the 5 other briefs | 100% / 61% | 100% / 100% |
| Reference recall / precision, 13 AWS references | 61% / 68% | 63% / 68% |
| Evidence quotes verbatim / on whole words | 100% / 91% | 100% / 100% |
| Components that need a reason and carry a quote | 60% | 82% |
| Submissions rejected / quotes removed / fallbacks | 0 / 0 / 0 | 0 / 0 / 0 (by construction) |
| Close or exact services: AWS, Azure, Google Cloud, open source | 95%, 100%, 99%, 89% | 96%, 100%, 99%, 89% |
| Cost warnings | 6, on 5 briefs | 7, on 6 briefs |
| Missing facts asked about or assumed | 74% (5 of 19 silent) | 100% (0 of 23 silent) |
| Assumptions that contradict the brief | 4 | 0 |

**Read the "now" column with care.** The fixes were made while looking at these ten
briefs, so the 100% coverage on them shows the failures are fixed, not that the rules
now understand any wording. The 13 AWS references were not used for the fixes, and
their recall moved from 61% to 63%: one case, the modern serverless mobile/web
application, went from 27% to 40%. Fresh briefs, ideally written by someone else,
are needed to measure the rules on wording they have not seen.

Four cases changed when their first run was checked against their briefs. The claims
agent and invoice processing give monthly volumes ("25,000 new claims arrive each
month") but no peak traffic, and the field service assistant ("2,500 pages") and
invoice processing give no data volume. Their `missing` lists first left those facts
out; they now include them, so the planner's assumption about them is counted as an
assumption rather than as contradicting the brief.

### Rule-based planner and models compared

| Planner | Coverage | Reference recall | Quotes on whole words | Missing facts handled | Contradicting assumptions |
|---|---|---|---|---|---|
| Rule-based | 100% | 63% | 100% | 100% | 0 |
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

Found by the suite's first run, each traced in the code. Cases 1-4 are fixed; 5 and 6
are open.

**1. Needs said in other words were missed (fixed).** The five new briefs scored 61%:

- *Sales analytics warehouse* (25%): the analytics pattern in `planner/rules.py`
  needed "data warehouse" (the brief: "a warehouse they can query with SQL"), the ETL
  pattern needed "nightly" ("Every night"), and access control had no pattern for
  "visible only to analysts who are allowed to see them".
- *Legal research assistant* (50%): retrieval (RAG) needed "RAG", "retrieval" or "our /
  company documents" ("answers drawn from the firm's 30,000 past opinions"), so it got
  no vector search, document store or guardrails.
- *Recipe sharing* (75%): no search. The phrase "search other people's recipes by
  ingredient" also broke across a line, and the rules' patterns of several words did
  not match across line breaks, in any wrapped document.
- *Partner API* (75%): "retrying" was not among the words for background jobs.
- *Concert ticket sales* (80%): "The site must stay up" did not count as a website, so
  there was no CDN.

Fix: the patterns take these wordings (a "warehouse" only counts near SQL, queries,
dashboards or reports, so a warehouse of goods doesn't), and `unwrap` joins lines a
document wrapped mid-sentence before the rules read it. Quotes are still cut from the
original text, line breaks included. Tests in `tests/test_planner_rules.py` pin each one.

**2. Evidence quotes cut mid-word (fixed).** 7 of 77 quotes started or ended inside a
word, for example "ent history, so it must follow HIPAA: ...". `Reading.quote` trims a
sentence longer than 180 characters to 70 characters either side of the match; it now
moves each end to the nearest whole word.

**3. Assumptions that said a stated fact was missing (fixed).** 4 times:

- *Sales analytics* ("analysts in Canada") and *Concert ticket sales* ("concerts in
  Brazil") got "No region was mentioned". Clarchy has no region there; the assumption
  now says "Clarchy has no region in or near Brazil, so the design uses US East", and
  the question asks which region to use and whether data must stay there.
- *Sales analytics* ("Our 40 analysts") and *Legal research assistant* ("About 200
  lawyers") got "No user numbers were given". People counted by role (analysts,
  lawyers, doctors, nurses, clerks, technicians, staff and others) now count as users.

The ticket brief's "up to 50,000 people arrive in the first minute" is now read as
about 833 requests a second at peak.

**4. Data volume and traffic filled in silently (fixed).** No brief that left out its
data volume got a question or an assumption about it, though pricing used 20 GB. And
once the user count was found, nothing said traffic was assumed at 600 requests per
user a month. Both are now stated as assumptions. The numbers live in one place,
`DEFAULT_DATA_GB`, `DEFAULT_USERS` and `REQUESTS_PER_USER_MONTH` in `spec.py`, used by
the rules and by pricing, so the assumption and the estimate cannot disagree.

**5. Cost warnings (open).** 7 warnings on 6 briefs. None is a confirmed error:

- The cheapest cloud is under a quarter of the stated budget for the claims agent
  (0.03x), invoice processing (0.06x), the field service assistant (0.10x) and sales
  analytics (0.24x). The two AI briefs handle tens of thousands of documents or
  questions a month, so their model and token estimates are worth checking.
- The partner API costs 3.28x its budget on the cheapest cloud: at 5,000 requests a
  second, Google Cloud's API Gateway alone is about $11,658 a month.
- The legal assistant's clouds differ 4.58x ($86 to $392) and the claims agent's 3.03x,
  driven by vector search: Amazon OpenSearch Serverless is priced at its always-on
  minimum (about $366 a month here), Vertex AI Vector Search at about $68.

**6. Weaker matches (open).** Source control maps to a `partial` service on AWS in every
design, and the LLM traces component to a `partial` one on Google Cloud. On open source,
the archive, CDN, DNS, event bus and coding assistant components are `partial` or have
no match in at least one design. These are the mappings' own ratings, not errors.

**Also open: components without a quote.** 82% of the components that need a reason
carry a quote (up from 60%: the front-end site, workers, documents store, indexer, data
lake and archive now quote the sentence that called for them). The rest, such as the
API, the app's compute, a key-value store or access governance, are Clarchy's own
design choices with a written rationale and no single sentence behind them.

## Limits of this suite

- **The cases were written for this suite** and have not been reviewed independently.
  The 5 new briefs were written before the planner ran on them, but the rules were then
  fixed against them (see above), so they no longer measure unseen wording.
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
(listed in `src/clarchy/data/capabilities.yaml`). List the facts the brief leaves out
on purpose. Then run `make quality` and commit the new report with the case.
