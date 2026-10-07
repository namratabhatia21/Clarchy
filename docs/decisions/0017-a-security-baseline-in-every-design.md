# 0017: A security baseline in every design

**Status:** accepted · 2026-10-04 · updates [0010](0010-security-records-and-policies-in-every-design.md)

## Context

[ADR 0010](0010-security-records-and-policies-in-every-design.md) added security
components when the brief named a compliance regime, used language models or asked for
them. A brief that said none of that got a design with no web firewall, encryption keys
or audit trail: 19 of 22 designs checked (the examples, the samples and ten more briefs)
lacked at least one of them; five of the seven examples had no web firewall and six had
no encryption keys. Designs from an AI planner or an MCP client depended on the model
remembering them. The author asked that every architecture Clarchy draws be secure by
default.

## Decision

- **Every design gets a security baseline**, added by `security.py` after the design and
  before the toolchain, the same way whoever drew it (rule-based planner, AI planner, or
  an MCP client through the `add_security_baseline` tool):
  - a **web firewall** in front of the public entry: traffic from users or the CDN to the
    API, load balancer or app passes through it;
  - a **secrets manager** the app reads passwords and API keys from;
  - **customer-managed encryption keys** for the data stores;
  - an **audit trail** of who did what in the cloud account;
  - **logs, metrics and alarms**.
- Parts a design already has are kept, so adding the baseline twice changes nothing.
- A part with nothing to protect is left out: no firewall without a public entry, no
  secrets manager without an app, no keys without data stores.
- The pipeline shows it as its own stage, *Add the security baseline*, listing what it
  added.
- The examples include the baseline in their files; a test keeps it that way.

## Consequences

- Designs are a little larger and cost more. On AWS in us-east the 22 designs checked
  cost from $0 to $1,160 a month more; the largest increases are high-traffic designs,
  where the firewall, key requests and audit events are priced per request.
- A person editing a spec can still remove a baseline part; re-planning adds it back.
- The baseline is a floor, not a review: identity, backups, access governance and AI
  guardrails still follow the brief (ADR 0010), and the policy checks still list gaps.
