# Quality of the designs, brief by brief

10 briefs, planned by the rule-based planner.

| Measure | Result |
|---|---|
| Requirement coverage (needs the design meets) | 100% |
| ... on the site's sample briefs / on the other briefs | 100% / 100% |
| Evidence quotes found verbatim in the brief | 100% |
| Evidence quotes that also start and end on whole words | 100% |
| Components that need a reason and carry a quote | 82% |
| Submissions rejected by the checks / quotes removed | 0 / 0 |
| Runs that fell back to the rule-based planner | 0 |
| Components on a close or exact service | aws 96%, azure 100%, gcp 99%, oss 89% |
| Cost warnings | 7 |
| Missing facts asked about or assumed | 100% (0 filled in silently) |
| Assumptions that call a stated fact missing | 0 |

| Brief | Coverage | Quotes whole / all | With a reason | AWS | Azure | Google Cloud | Missing facts |
|---|---|---|---|---|---|---|---|
| Claims triage agent | 100% | 16 / 16 | 16 / 19 | $512 | $412 | $169 | traffic: assumed, data: assumed |
| CareSlot clinic booking | 100% | 13 / 13 | 9 / 11 | $1,316 | $1,381 | $1,119 | data: assumed |
| Field service assistant for wind turbines | 100% | 21 / 21 | 15 / 15 | $1,379 | $1,423 | $899 | data: assumed |
| Fleet telemetry platform | 100% | 13 / 13 | 12 / 14 | $2,092 | $3,008 | $1,703 | users: asked, budget: asked |
| Supplier invoice processing | 100% | 14 / 14 | 12 / 13 | $143 | $264 | $187 | traffic: assumed, availability: assumed, data: assumed |
| Legal research assistant | 100% | 6 / 6 | 6 / 10 | $392 | $167 | $86 | traffic: assumed, availability: assumed, budget: asked, data: assumed |
| Partner API with webhooks | 100% | 5 / 5 | 4 / 6 | $37,087 | $40,818 | $32,823 | users: asked |
| Recipe sharing app (few facts) | 100% | 3 / 3 | 3 / 6 | $406 | $148 | $208 | users: asked, traffic: asked, data: assumed, region: asked, availability: assumed, budget: asked |
| Sales analytics warehouse | 100% | 9 / 9 | 8 / 10 | $730 | $897 | $986 | traffic: assumed |
| Concert ticket sales with sale-day spikes | 100% | 10 / 10 | 7 / 8 | $2,061 | $3,171 | $2,277 | budget: asked, data: assumed |

## Failures

### Claims triage agent

- **Components without a quote:** app (serverless-function); kv (key-value-db); access (access-governance)
- **Cost warnings:** clouds differ 3.03x ($169 to $512); cheapest cloud $169 against a $6,000 budget (0.03x)
- **Partial or no match:** aws: repo; gcp: llm-traces; oss: archive, cdn, dns

### CareSlot clinic booking

- **Components without a quote:** cache (cache); access (access-governance)
- **Partial or no match:** aws: repo; oss: archive, cdn, dns

### Field service assistant for wind turbines

- **Cost warnings:** cheapest cloud $899 against a $9,000 budget (0.10x)
- **Partial or no match:** aws: repo; gcp: llm-traces; oss: archive, assistant, dns

### Fleet telemetry platform

- **Components without a quote:** api (load-balancer); autoscaler (event-autoscaling)
- **Partial or no match:** aws: repo; oss: archive, cdn, dns, events

### Supplier invoice processing

- **Components without a quote:** access (access-governance)
- **Cost warnings:** cheapest cloud $143 against a $2,500 budget (0.06x)
- **Partial or no match:** aws: repo; oss: archive, cdn, dns

### Legal research assistant

- **Components without a quote:** api (api-gateway); app (serverless-function); kv (key-value-db); access (access-governance)
- **Cost warnings:** clouds differ 4.58x ($86 to $392)
- **Partial or no match:** aws: repo; oss: dns

### Partner API with webhooks

- **Components without a quote:** app (serverless-function); kv (key-value-db)
- **Cost warnings:** cheapest cloud $32,823 against a $10,000 budget (3.28x)
- **Partial or no match:** aws: repo; oss: dns, events

### Recipe sharing app (few facts)

- **Components without a quote:** api (api-gateway); app (serverless-function); kv (key-value-db)
- **Partial or no match:** aws: repo; oss: dns

### Sales analytics warehouse

- **Components without a quote:** api (api-gateway); app (serverless-function)
- **Cost warnings:** cheapest cloud $730 against a $3,000 budget (0.24x)
- **Partial or no match:** aws: repo; oss: cdn, dns

### Concert ticket sales with sale-day spikes

- **Components without a quote:** app (container-service)
- **Partial or no match:** aws: repo; oss: archive, cdn, dns
