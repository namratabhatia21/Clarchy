# Quality of the designs, brief by brief

10 briefs, planned by the rule-based planner.

| Measure | Result |
|---|---|
| Requirement coverage (needs the design meets) | 87% |
| ... on the site's sample briefs / on the other briefs | 100% / 61% |
| Evidence quotes found verbatim in the brief | 100% |
| Evidence quotes that also start and end on whole words | 91% |
| Components that need a reason and carry a quote | 60% |
| Submissions rejected by the checks / quotes removed | 0 / 0 |
| Runs that fell back to the rule-based planner | 0 |
| Components on a close or exact service | aws 95%, azure 100%, gcp 99%, oss 89% |
| Cost warnings | 6 |
| Missing facts asked about or assumed | 74% (5 filled in silently) |
| Assumptions that call a stated fact missing | 4 |

| Brief | Coverage | Quotes whole / all | With a reason | AWS | Azure | Google Cloud | Missing facts |
|---|---|---|---|---|---|---|---|
| Claims triage agent | 100% | 9 / 11 | 11 / 19 | $512 | $412 | $169 | data: silent |
| CareSlot clinic booking | 100% | 8 / 10 | 6 / 11 | $1,316 | $1,381 | $1,119 | data: silent |
| Field service assistant for wind turbines | 100% | 16 / 18 | 12 / 15 | $1,379 | $1,423 | $899 | - |
| Fleet telemetry platform | 100% | 10 / 10 | 9 / 14 | $2,092 | $3,008 | $1,703 | users: asked, budget: asked |
| Supplier invoice processing | 100% | 10 / 11 | 9 / 13 | $143 | $264 | $187 | availability: assumed |
| Legal research assistant | 50% | 2 / 2 | 2 / 6 | $97 | $212 | $103 | traffic: asked, availability: assumed, budget: asked, data: silent |
| Partner API with webhooks | 75% | 3 / 3 | 2 / 4 | $29,268 | $32,796 | $25,508 | users: asked |
| Recipe sharing app (few facts) | 75% | 2 / 2 | 2 / 5 | $56 | $75 | $43 | users: asked, traffic: asked, data: silent, region: asked, availability: assumed, budget: asked |
| Sales analytics warehouse | 25% | 4 / 4 | 3 / 6 | $390 | $419 | $514 | traffic: asked |
| Concert ticket sales with sale-day spikes | 80% | 6 / 6 | 3 / 5 | $489 | $844 | $523 | budget: asked, data: silent |

## Failures

### Claims triage agent

- **Quotes not verbatim or cut mid-word:** files: “with LangGraph reads the first notification of loss and the uploaded photos and documents, looks up the policy and the customer's claim history t”; queue: “For each new claim, an agent built with LangGraph reads the first notification of loss and the uploaded photos and documents, looks up the policy an”
- **Components without a quote:** site (object-storage); app (serverless-function); kv (key-value-db); docs (object-storage); indexer (serverless-function); workers (serverless-function); access (access-governance); archive (archive-storage)
- **Cost warnings:** clouds differ 3.03x ($169 to $512); cheapest cloud $169 against a $6,000 budget (0.03x)
- **Missing facts filled in silently:** data
- **Partial or no match:** aws: repo; gcp: llm-traces; oss: archive, cdn, dns

### CareSlot clinic booking

- **Quotes not verbatim or cut mid-word:** audit: “ent history, so it must follow HIPAA: every access to patient data is audited, data is encrypted, and appointment and consent records are kept for”; keys: “t must follow HIPAA: every access to patient data is audited, data is encrypted, and appointment and consent records are kept for 6 years.”
- **Components without a quote:** site (object-storage); cache (cache); workers (container-service); access (access-governance); archive (archive-storage)
- **Missing facts filled in silently:** data
- **Partial or no match:** aws: repo; oss: archive, cdn, dns

### Field service assistant for wind turbines

- **Quotes not verbatim or cut mid-word:** db: “nd planners stop searching three systems for a turbine's open service orders, its fault history and the right procedure.”; llm: “An internal AI assistant for a company that maintains wind turbines, so technicians and planne”
- **Components without a quote:** docs (object-storage); indexer (serverless-function); archive (archive-storage)
- **Cost warnings:** cheapest cloud $899 against a $9,000 budget (0.10x)
- **Partial or no match:** aws: repo; gcp: llm-traces; oss: archive, assistant, dns

### Fleet telemetry platform

- **Components without a quote:** site (object-storage); api (load-balancer); workers (kubernetes); lake (object-storage); autoscaler (event-autoscaling)
- **Partial or no match:** aws: repo; oss: archive, cdn, dns, events

### Supplier invoice processing

- **Quotes not verbatim or cut mid-word:** llm: “An extraction job reads each PDF with OCR and a large language model, matches it to the purchase order and goods receipt in SAP S/4HANA th”
- **Components without a quote:** site (object-storage); workers (serverless-function); access (access-governance); archive (archive-storage)
- **Cost warnings:** cheapest cloud $143 against a $2,500 budget (0.06x)
- **Partial or no match:** aws: repo; oss: archive, cdn, dns

### Legal research assistant

- **Needs not met:** Answers drawn from the firm's documents with citations (RAG); The documents are stored; Unsupported answers are refused
- **Components without a quote:** api (api-gateway); app (serverless-function); kv (key-value-db); access (access-governance)
- **Missing facts filled in silently:** data
- **Assumptions that call a stated fact missing:** users: “No user numbers were given, so the design is sized for about 10,000 monthly users.”
- **Partial or no match:** aws: repo; oss: dns

### Partner API with webhooks

- **Needs not met:** Webhooks are retried for a day
- **Components without a quote:** app (serverless-function); kv (key-value-db)
- **Cost warnings:** cheapest cloud $25,508 against a $10,000 budget (2.55x)
- **Partial or no match:** aws: repo; oss: dns, events

### Recipe sharing app (few facts)

- **Needs not met:** Recipes can be searched by ingredient
- **Components without a quote:** api (api-gateway); app (serverless-function); kv (key-value-db)
- **Missing facts filled in silently:** data
- **Partial or no match:** aws: repo; oss: dns

### Sales analytics warehouse

- **Needs not met:** A warehouse analysts query with SQL; Nightly copy, clean and load; Only allowed analysts see personal fields
- **Components without a quote:** site (object-storage); api (api-gateway); app (serverless-function)
- **Cost warnings:** cheapest cloud $390 against a $3,000 budget (0.13x)
- **Assumptions that call a stated fact missing:** region: “No region was mentioned, so the design uses US East.”; users: “No user numbers were given, so the design is sized for about 10,000 monthly users.”
- **Partial or no match:** aws: repo; oss: cdn, dns

### Concert ticket sales with sale-day spikes

- **Needs not met:** Static pages absorb the spike
- **Components without a quote:** app (container-service); workers (container-service)
- **Missing facts filled in silently:** data
- **Assumptions that call a stated fact missing:** region: “No region was mentioned, so the design uses US East.”
- **Partial or no match:** aws: repo; oss: dns
