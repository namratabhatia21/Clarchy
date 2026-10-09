# Event-driven processing on Azure

Uploads and events trigger asynchronous processing through a queue and a workflow, so slow jobs never block users.

> Azure mappings have not yet been reviewed by a specialist. Check the service choices before relying on them.

## Requirements

- **Region:** Pune (centralindia)
- **Monthly active users:** 5000
- **Peak requests/second:** 20
- **Data stored (GB):** 500
- **Data growth (GB/month):** 60
- **Availability target:** 99.9%
- **Compliance:** none stated

## Services

| Stage | Component | Capability | Service | Fidelity | Why |
|---|---|---|---|---|---|
| Users | Apps and partners | `client` | (outside the cloud) | - | _Generic: People or systems outside the cloud that use the application._ |
| Code | App and infrastructure code | `source-control` | Azure Repos | exact | Every change starts as a reviewed commit; the same repository holds the application and its infrastructure code. |
| Code | Infrastructure as code | `iac` | Bicep | exact | Creates and updates the cloud resources from versioned templates, so every environment is reproducible. |
| Build | Build and test | `ci-build` | Azure Pipelines | exact | Builds and tests each commit, then packages the functions. |
| Ship | Release pipeline | `cd-deploy` | Azure Pipelines (release stages) | exact | Promotes each build through test and production with approvals and rollback. |
| Serve | Ingest API | `api-gateway` | Azure API Management | exact | _Generic: Managed HTTP API front door with auth, throttling and routing._ |
| Serve | Web firewall | `waf` | Azure Web Application Firewall | exact | Filters bots and common web attacks, such as SQL injection and cross-site scripting, before they reach the app. |
| Run | Validate + enqueue | `serverless-function` | Azure Functions | exact | Short validation work per request; returns immediately and lets the queue absorb bursts. |
| Run | Workers | `serverless-function` | Azure Functions | exact | _Generic: Event-driven functions billed per invocation and duration._ |
| Integrate | Job queue | `message-queue` | Azure Service Bus (queues) | exact | Buffers bursts, retries failures and sends poison messages to a dead-letter queue. |
| Integrate | Domain events | `event-bus` | Azure Event Grid | exact | Lets new consumers subscribe later without changing producers. |
| Integrate | Processing steps | `workflow` | Azure Logic Apps | close | Multi-step jobs with retries and visible state instead of hand-written orchestration. |
| Store | Raw + processed files | `object-storage` | Azure Blob Storage | exact | _Generic: Durable storage for files and blobs._ |
| Store | Job status | `key-value-db` | Azure Cosmos DB | exact | _Generic: Serverless key-value / document database with single-digit ms reads._ |
| Operate | Logs, metrics, alarms | `monitoring` | Azure Monitor + Application Insights | exact | _Generic: Metrics, logs, dashboards and alarms._ |
| Operate | Credentials | `secrets` | Azure Key Vault | exact | Keeps database passwords and API keys out of code and rotates them. |
| Operate | Encryption keys | `key-management` | Azure Key Vault (keys) | exact | Customer-managed keys encrypt the databases, files and backups, with rotation and a log of every use. |
| Operate | Audit trail | `audit-logging` | Azure Monitor activity log + Log Analytics | exact | Records who did what in the cloud account - every console change and data access - in a log nobody can edit. |

## Workflows

### Serving a request

1. Apps and partners → Web firewall: filter malicious traffic (HTTPS)
2. Web firewall → Ingest API: authenticate, throttle and route the call
3. Ingest API → Validate + enqueue: run the function
4. Validate + enqueue → Raw + processed files: store the upload
5. Validate + enqueue → Job queue: queue the job
6. Validate + enqueue → Credentials: fetch credentials
7. Every component → Logs, metrics, alarms: send logs and metrics

### Background processing

1. Job queue → Processing steps: process the queued jobs
2. Processing steps → Workers: run the function
3. Workers → Raw + processed files: store or read files
4. Workers → Job status: read and write items
5. Workers → Domain events: announce that the job is done

### Shipping a change

1. A developer → App and infrastructure code: push a reviewed change
2. App and infrastructure code → Build and test: start a build on every push
3. Build and test → Release pipeline: hand over the tested package
4. Release pipeline → Infrastructure as code: apply infrastructure changes
5. Release pipeline → Validate + enqueue, Workers: roll out the new version

## Shared services used

- Validate + enqueue → Azure Key Vault

## Trade-offs and alternatives

- **Azure Service Bus (queues)** (Job queue): alternatives: Azure Queue Storage
- **Azure Logic Apps** (Processing steps): alternatives: Durable Functions; Logic Apps is low-code; Durable Functions is the code-first option closer to writing Step Functions logic in code.
- **Azure Cosmos DB** (Job status): alternatives: Azure Table Storage
- **Azure Web Application Firewall** (Web firewall): alternatives: Cloudflare WAF; Runs on Azure Front Door or Application Gateway rather than as a separate service.
- **Azure Key Vault (keys)** (Encryption keys): alternatives: Azure Managed HSM
- **Azure Monitor activity log + Log Analytics** (Audit trail): alternatives: Microsoft Sentinel; The activity log is kept 90 days for free; longer retention goes to a Log Analytics workspace or storage.
- **Azure Repos** (App and infrastructure code): alternatives: GitHub
- **Azure Pipelines** (Build and test): alternatives: GitHub Actions
- **Azure Pipelines (release stages)** (Release pipeline): alternatives: GitHub Actions environments; The same Azure Pipelines definition usually builds and deploys.
- **Bicep** (Infrastructure as code): alternatives: ARM templates, Terraform or OpenTofu

## Sizing assumptions

- **Ingest API:** requests_per_month=2000000
- **Validate + enqueue:** invocations_per_month=2000000, avg_duration_ms=80, memory_mb=256
- **Job queue:** requests_per_month=6000000
- **Domain events:** events_per_month=2000000
- **Processing steps:** state_transitions_per_month=10000000
- **Workers:** invocations_per_month=8000000, avg_duration_ms=900, memory_mb=1024
- **Raw + processed files:** storage_gb=500, put_requests_per_month=2000000
- **Job status:** storage_gb=5, reads_per_month=10000000, writes_per_month=6000000
- **Logs, metrics, alarms:** log_ingest_gb_per_month=20

## Estimated cost

About **$743 a month** on demand (Central India list prices as of 2026-10-09; Azure Retail Prices API).

| Period | On demand | With commitments |
|---|---:|---:|
| 1 month | $743 | – |
| 6 months | $4,474 | – |
| 1 year | $8,991 | – |
| 3 years | $27,490 | – |

| Service | Per month |
|---|---:|
| Azure Logic Apps (Processing steps) | $492 |
| Azure Functions (Workers) | $110 |
| Azure Monitor + Application Insights (Logs, metrics, alarms) | $49.30 |
| Azure Web Application Firewall (Web firewall) | $19.46 |
| Azure Monitor activity log + Log Analytics (Audit trail) | $15.23 |
| Azure Key Vault (keys) (Encryption keys) | $14.46 |
| Azure Service Bus (queues) (Job queue) | $14.00 |
| Azure Cosmos DB (Job status) | $12.82 |
| Azure Blob Storage (Raw + processed files) | $10.59 |
| Azure API Management (Ingest API) | $3.50 |
| Azure Key Vault (Credentials) | $0.47 |
| Azure Event Grid (Domain events) | $0.41 |
| Azure Functions (Validate + enqueue) | $0.20 |
| Azure Pipelines (Build and test) | $0.00 |

- Usage comes from each component's sizing and the requirements; edit it in the Spec tab.
- 730 hours a month. Always-free allowances are deducted where shown; trials are not.
- Excludes tax, support plans, and data transfer not listed.

---
Estimates use list prices and the usage stated above; check them with the provider's calculator. Service names belong to their owners; Clarchy is not affiliated with any cloud provider.
