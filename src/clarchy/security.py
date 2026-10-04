"""Adds the security baseline every design gets, whoever drew it.

Like the toolchain (delivery.py), this is deterministic on purpose: the same design always
gets the same baseline, from the rule-based planner, an AI agent or an MCP client, and
parts the design already has are kept. The baseline:

- a web firewall in front of the public entry: traffic from users or the CDN to the API,
  load balancer or app passes through it first;
- credentials: the app reads passwords and API keys from a secrets manager, not from code;
- encryption keys the team controls, for the data stores;
- an audit trail of who did what in the cloud account;
- logs, metrics and alarms.

A design with no public entry gets no firewall, one with no app no secrets manager, and one
with no data stores no encryption keys: there would be nothing for them to protect.
"""

from __future__ import annotations

from clarchy.delivery import unique_id
from clarchy.spec import ArchitectureSpec, Component, Edge

PUBLIC_SOURCES = {"client", "cdn"}  # traffic from these into the app is public
BEHIND_FIREWALL = {"entry", "compute"}


def add_security(spec: ArchitectureSpec) -> ArchitectureSpec:
    """Returns a copy of `spec` with the parts of the security baseline it lacks."""
    comps = list(spec.components)
    edges = list(spec.edges)
    by_id = {c.id: c for c in comps}
    caps = {c.capability for c in comps}
    taken = set(by_id)
    added: list[Component] = []
    new_edges: list[Edge] = []

    public = [
        e
        for e in edges
        if by_id[e.source].capability in PUBLIC_SOURCES and by_id[e.target].tier in BEHIND_FIREWALL
    ]
    if public and "waf" not in caps:
        firewall = unique_id("firewall", taken)
        added.append(
            Component(
                id=firewall,
                capability="waf",
                label="Web firewall",
                rationale="Filters bots and common web attacks, such as SQL injection and "
                "cross-site scripting, before they reach the app.",
            )
        )
        behind: list[str] = []
        for i, e in enumerate(edges):
            if e in public:
                source = by_id[e.source]
                label = e.label or ("HTTPS" if source.capability == "client" else None)
                edges[i] = Edge(source=e.source, target=firewall, label=label)
                if e.target not in behind:
                    behind.append(e.target)
        new_edges += [Edge(source=firewall, target=target) for target in behind]

    apps = [c for c in comps if c.tier == "compute" and c.capability != "event-autoscaling"]
    if apps and "secrets" not in caps:
        # The app behind the front door, or else the first one.
        fronted = {e.target for e in spec.edges if by_id[e.source].tier == "entry"}
        app = next((c.id for c in apps if c.id in fronted), apps[0].id)
        secrets = unique_id("secrets", taken)
        added.append(
            Component(
                id=secrets,
                capability="secrets",
                label="Credentials",
                rationale="Keeps database passwords and API keys out of code and rotates them.",
            )
        )
        new_edges.append(Edge(source=app, target=secrets))

    if any(c.tier == "data" for c in comps) and "key-management" not in caps:
        added.append(
            Component(
                id=unique_id("keys", taken),
                capability="key-management",
                label="Encryption keys",
                rationale="Customer-managed keys encrypt the databases, files and backups, with "
                "rotation and a log of every use.",
            )
        )

    if "audit-logging" not in caps:
        years = spec.requirements.retention_years
        added.append(
            Component(
                id=unique_id("audit", taken),
                capability="audit-logging",
                label="Audit trail",
                rationale="Records who did what in the cloud account - every console change "
                "and data access - in a log nobody can edit"
                + (f", kept {years:g} years." if years else "."),
            )
        )

    if "monitoring" not in caps:
        added.append(
            Component(
                id=unique_id("logs", taken),
                capability="monitoring",
                label="Logs, metrics and alarms",
                rationale="Central logs, metrics and alarms so problems show up before users "
                "report them.",
            )
        )

    if not added:
        return spec
    # Before the toolchain, if the design already has one, so the runtime parts stay together.
    delivery = {c.id for c in comps if c.tier == "delivery"}
    at = next((i for i, c in enumerate(comps) if c.id in delivery), len(comps))
    at_edge = next((i for i, e in enumerate(edges) if {e.source, e.target} & delivery), len(edges))
    return spec.model_copy(
        update={
            "components": comps[:at] + added + comps[at:],
            "edges": edges[:at_edge] + new_edges + edges[at_edge:],
        }
    )
