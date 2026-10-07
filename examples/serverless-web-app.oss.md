# Serverless web app on Open source

Single-page app with a serverless API, for spiky or low traffic where paying per request beats paying for idle servers.

> Open source mappings have not yet been reviewed by a specialist. Check the service choices before relying on them.

## Requirements

- **Region:** US East
- **Monthly active users:** 20000
- **Peak requests/second:** 30
- **Data stored (GB):** 20
- **Data growth (GB/month):** 2
- **Availability target:** 99.9%
- **Compliance:** none stated

## Services

| Stage | Component | Capability | Service | Fidelity | Why |
|---|---|---|---|---|---|
| Users | Users (browser) | `client` | (outside the cloud) | - | _Generic: People or systems outside the cloud that use the application._ |
| Code | App and infrastructure code | `source-control` | GitLab Community Edition | exact | Every change starts as a reviewed commit; the same repository holds the application and its infrastructure code. |
| Code | Infrastructure as code | `iac` | OpenTofu | exact | Creates and updates the cloud resources from versioned templates, so every environment is reproducible. |
| Build | Build and test | `ci-build` | Jenkins | exact | Builds and tests each commit, then packages the functions. |
| Ship | Release pipeline | `cd-deploy` | Argo CD | exact | Promotes each build through test and production with approvals and rollback. |
| Serve | Domain | `dns` | PowerDNS | partial | Managed DNS with health checks; also issues the custom domain for the CDN. |
| Serve | Static site + API edge | `cdn` | Varnish Cache | partial | Serves the static front end from edge locations and keeps egress cheaper than serving from origin. |
| Serve | REST API | `api-gateway` | Kong Gateway (OSS) | close | Auth, throttling and routing without running a server; pay per request. |
| Serve | Web firewall | `waf` | Coraza WAF + OWASP Core Rule Set | close | Filters bots and common web attacks, such as SQL injection and cross-site scripting, before they reach the app. |
| Run | Business logic | `serverless-function` | Knative Serving | close | Spiky traffic and scale-to-zero make per-invocation billing cheaper than always-on containers. |
| Store | Front-end assets | `object-storage` | Ceph Object Gateway | close | Static files need no servers; the CDN reads them privately. |
| Store | App data | `key-value-db` | Apache Cassandra | close | Access patterns are simple key lookups; on-demand capacity scales with traffic and has no idle cost. |
| Operate | Sign-up and sign-in | `identity` | Keycloak | exact | Managed user pool avoids building password storage and token handling yourself. |
| Operate | Logs, metrics, alarms | `monitoring` | Prometheus + Grafana | close | _Generic: Metrics, logs, dashboards and alarms._ |
| Operate | Credentials | `secrets` | OpenBao | exact | Keeps database passwords and API keys out of code and rotates them. |
| Operate | Encryption keys | `key-management` | OpenBao Transit | close | Customer-managed keys encrypt the databases, files and backups, with rotation and a log of every use. |
| Operate | Audit trail | `audit-logging` | Wazuh | close | Records who did what in the cloud account - every console change and data access - in a log nobody can edit. |

## Workflows

### Serving a request

1. Users (browser) → Domain: look up the app's address
2. Users (browser) → Static site + API edge: load the app through the CDN (HTTPS)
3. Static site + API edge → Front-end assets: serve the site's files
4. Static site + API edge → Web firewall: forward API calls
5. Web firewall → REST API: authenticate, throttle and route the call
6. REST API → Business logic: run the function
7. REST API → Sign-up and sign-in: verify the user's sign-in token
8. Business logic → App data: read and write items
9. Business logic → Credentials: fetch credentials
10. Every component → Logs, metrics, alarms: send logs and metrics

### Shipping a change

1. A developer → App and infrastructure code: push a reviewed change
2. App and infrastructure code → Build and test: start a build on every push
3. Build and test → Release pipeline: hand over the tested package
4. Release pipeline → Infrastructure as code: apply infrastructure changes
5. Release pipeline → Business logic: roll out the new version

## Shared services used

- REST API → Keycloak: verify token
- Business logic → OpenBao

## Trade-offs and alternatives

- **PowerDNS** (Domain): alternatives: BIND, CoreDNS (internal DNS), Cloudflare DNS; You run and protect authoritative DNS servers yourself; most teams keep a managed DNS provider.
- **Varnish Cache** (Static site + API edge): alternatives: NGINX caching, Cloudflare; Caches at your own servers, not at a global edge network; a worldwide CDN is not practical to self-host.
- **Ceph Object Gateway** (Front-end assets): alternatives: SeaweedFS, Garage, MinIO; S3-compatible API, but you operate durability, replication, capacity and upgrades.
- **Kong Gateway (OSS)** (REST API): alternatives: Apache APISIX; Feature-rich, but you operate, scale and upgrade it.
- **Knative Serving** (Business logic): alternatives: OpenFaaS; Scale-to-zero on your Kubernetes cluster; the cluster itself keeps running and costing money.
- **Apache Cassandra** (App data): alternatives: FerretDB; Scales well but needs careful data modelling and cluster operations.
- **Prometheus + Grafana** (Logs, metrics, alarms): alternatives: OpenTelemetry Collector, Grafana Loki; You store and retain metrics and logs yourself.
- **Coraza WAF + OWASP Core Rule Set** (Web firewall): alternatives: ModSecurity, Cloudflare WAF; You own rule updates, tuning and false positives.
- **OpenBao** (Credentials): alternatives: HashiCorp Vault
- **OpenBao Transit** (Encryption keys): alternatives: HashiCorp Vault Transit; Keys live in a cluster you run, unseal and back up yourself.
- **Wazuh** (Audit trail): alternatives: Falco, OpenSearch audit logs; You decide what to collect and protect the log store from tampering yourself.
- **GitLab Community Edition** (App and infrastructure code): alternatives: Forgejo, Gitea; You run, back up and upgrade the Git server yourself.
- **Jenkins** (Build and test): alternatives: Tekton, GitLab CI/CD, Woodpecker CI; Build agents and plugins are yours to operate.
- **Argo CD** (Release pipeline): alternatives: Flux; GitOps deployment to Kubernetes from the Git repository.
- **OpenTofu** (Infrastructure as code): alternatives: Pulumi, Crossplane

## Sizing assumptions

- **Static site + API edge:** egress_gb_per_month=100, requests_per_month=5000000
- **Front-end assets:** storage_gb=1
- **REST API:** requests_per_month=3000000
- **Business logic:** invocations_per_month=3000000, avg_duration_ms=120, memory_mb=512
- **App data:** storage_gb=20, reads_per_month=6000000, writes_per_month=1000000
- **Sign-up and sign-in:** monthly_active_users=20000
- **Logs, metrics, alarms:** log_ingest_gb_per_month=5

## Estimated cost

Open-source software has no licence fee: you pay for the machines it runs on and the people who operate it, which depends on where you host it. Open a cloud tab to see a managed-service estimate.

---
Estimates use list prices and the usage stated above; check them with the provider's calculator. Service names belong to their owners; Clarchy is not affiliated with any cloud provider.
