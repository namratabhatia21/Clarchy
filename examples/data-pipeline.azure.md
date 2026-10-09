# Analytics data pipeline on Azure

Streams application events into a data lake, transforms them on a schedule and serves dashboards from a warehouse.

> Azure mappings have not yet been reviewed by a specialist. Check the service choices before relying on them.

## Requirements

- **Region:** Frankfurt (germanywestcentral)
- **Monthly active users:** 200
- **Peak requests/second:** 500
- **Data stored (GB):** 2000
- **Data growth (GB/month):** 300
- **Availability target:** 99.5%
- **Compliance:** none stated

## Services

| Stage | Component | Capability | Service | Fidelity | Why |
|---|---|---|---|---|---|
| Users | Product apps | `client` | (outside the cloud) | - | _Generic: People or systems outside the cloud that use the application._ |
| Code | App and infrastructure code | `source-control` | Azure Repos | exact | Every change starts as a reviewed commit; the same repository holds the application and its infrastructure code. |
| Code | Infrastructure as code | `iac` | Bicep | exact | Creates and updates the cloud resources from versioned templates, so every environment is reproducible. |
| Build | Build and test | `ci-build` | Azure Pipelines | exact | Builds and tests each commit, then packages the release. |
| Ship | Release pipeline | `cd-deploy` | Azure Pipelines (release stages) | exact | Promotes each build through test and production with approvals and rollback. |
| Serve | Event collector | `api-gateway` | Azure API Management | exact | _Generic: Managed HTTP API front door with auth, throttling and routing._ |
| Serve | Web firewall | `waf` | Azure Web Application Firewall | exact | Filters bots and common web attacks, such as SQL injection and cross-site scripting, before they reach the app. |
| Integrate | Event stream | `stream` | Azure Event Hubs | exact | Ordered, replayable ingestion that absorbs peaks and lets several consumers read the same data. |
| Integrate | Nightly transforms | `batch-etl` | Azure Data Factory | close | Managed Spark jobs to clean and partition data without running a cluster. |
| Store | Data lake (raw + curated) | `object-storage` | Azure Blob Storage | exact | Cheapest durable storage for large, growing data; lifecycle rules move old data to colder tiers. |
| Store | Reporting warehouse | `data-warehouse` | Microsoft Fabric Data Warehouse | close | Fast SQL for dashboards; serverless billing suits a few analysts working office hours. |
| Operate | Pipeline monitoring | `monitoring` | Azure Monitor + Application Insights | exact | _Generic: Metrics, logs, dashboards and alarms._ |
| Operate | Encryption keys | `key-management` | Azure Key Vault (keys) | exact | Customer-managed keys encrypt the databases, files and backups, with rotation and a log of every use. |
| Operate | Audit trail | `audit-logging` | Azure Monitor activity log + Log Analytics | exact | Records who did what in the cloud account - every console change and data access - in a log nobody can edit. |

## Workflows

### Serving a request

1. Product apps → Web firewall: send events
2. Web firewall → Event collector: authenticate, throttle and route the call
3. Event collector → Event stream: append to the event stream
4. Every component → Pipeline monitoring: send logs and metrics

### Data pipeline

1. Event stream → Data lake (raw + curated): land the raw events
2. Data lake (raw + curated) → Reporting warehouse: load curated data
3. Nightly transforms → Data lake (raw + curated): read and write curated data

### Shipping a change

1. A developer → App and infrastructure code: push a reviewed change
2. App and infrastructure code → Build and test: start a build on every push
3. Build and test → Release pipeline: hand over the tested package
4. Release pipeline → Infrastructure as code: apply infrastructure changes
5. Release pipeline → Nightly transforms: roll out the new version

## Trade-offs and alternatives

- **Azure Data Factory** (Nightly transforms): alternatives: Azure Databricks, Microsoft Fabric; Data Factory orchestrates and moves data; heavy transformations usually run in Databricks or Fabric Spark.
- **Microsoft Fabric Data Warehouse** (Reporting warehouse): alternatives: Azure Synapse Analytics; Fabric is an analytics platform billed by reserved capacity, not per query or per compute-second.
- **Azure Web Application Firewall** (Web firewall): alternatives: Cloudflare WAF; Runs on Azure Front Door or Application Gateway rather than as a separate service.
- **Azure Key Vault (keys)** (Encryption keys): alternatives: Azure Managed HSM
- **Azure Monitor activity log + Log Analytics** (Audit trail): alternatives: Microsoft Sentinel; The activity log is kept 90 days for free; longer retention goes to a Log Analytics workspace or storage.
- **Azure Repos** (App and infrastructure code): alternatives: GitHub
- **Azure Pipelines** (Build and test): alternatives: GitHub Actions
- **Azure Pipelines (release stages)** (Release pipeline): alternatives: GitHub Actions environments; The same Azure Pipelines definition usually builds and deploys.
- **Bicep** (Infrastructure as code): alternatives: ARM templates, Terraform or OpenTofu

## Sizing assumptions

- **Event collector:** requests_per_month=300000000
- **Event stream:** shards=4, ingest_gb_per_month=300
- **Nightly transforms:** dpu_hours_per_month=200
- **Data lake (raw + curated):** storage_gb=2000
- **Reporting warehouse:** rpu_hours_per_month=300, storage_gb=500
- **Pipeline monitoring:** log_ingest_gb_per_month=10

## Estimated cost

About **$2,376 a month** on demand (Germany West Central list prices as of 2026-10-09; Azure Retail Prices API).

| Period | On demand | With commitments |
|---|---:|---:|
| 1 month | $2,376 | – |
| 6 months | $14,346 | – |
| 1 year | $28,904 | – |
| 3 years | $89,252 | – |

| Service | Per month |
|---|---:|
| Azure API Management (Event collector) | $1,046 |
| Azure Monitor activity log + Log Analytics (Audit trail) | $354 |
| Microsoft Fabric Data Warehouse (Reporting warehouse) | $333 |
| Azure Web Application Firewall (Web firewall) | $247 |
| Azure Key Vault (keys) (Encryption keys) | $242 |
| Azure Data Factory (Nightly transforms) | $63.99 |
| Azure Blob Storage (Data lake (raw + curated)) | $42.11 |
| Azure Event Hubs (Event stream) | $32.94 |
| Azure Monitor + Application Insights (Pipeline monitoring) | $15.95 |
| Azure Pipelines (Build and test) | $0.00 |

- Usage comes from each component's sizing and the requirements; edit it in the Spec tab.
- 730 hours a month. Always-free allowances are deducted where shown; trials are not.
- Excludes tax, support plans, and data transfer not listed.
- Azure Monitor + Application Insights has no list price in Germany West Central, so it is priced at East US rates.

---
Estimates use list prices and the usage stated above; check them with the provider's calculator. Service names belong to their owners; Clarchy is not affiliated with any cloud provider.
