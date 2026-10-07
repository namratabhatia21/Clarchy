"""Every design gets the security baseline, whoever drew it (security.py)."""

import yaml

from clarchy import catalog
from clarchy.planner.rules import plan_with_rules
from clarchy.security import add_security
from clarchy.spec import ArchitectureSpec, load_pattern
from clarchy.tools import TOOLS

BRIEFS = [
    *(text for _id, _title, text in catalog.samples()),
    "A marketing website with a contact form, 2,000 visitors a month.",
    "A public REST API for partners to query shipment status, 1,000 requests a second.",
    "A mobile app for runners to log runs and see stats, 20,000 users.",
    "Nightly batch ETL from an SFTP drop into a data warehouse.",
]


def _caps(spec: ArchitectureSpec) -> set[str]:
    return {c.capability for c in spec.components}


def _check_baseline(spec: ArchitectureSpec) -> None:
    by_id = {c.id: c for c in spec.components}
    tiers = {c.tier for c in spec.components}
    caps = _caps(spec)
    assert {"audit-logging", "monitoring"} <= caps
    if "compute" in tiers:
        assert "secrets" in caps
    if "data" in tiers:
        assert "key-management" in caps
    for e in spec.edges:
        if by_id[e.source].capability in ("client", "cdn"):
            assert by_id[e.target].tier not in ("entry", "compute"), (
                f"{e.source} -> {e.target} skips the web firewall"
            )


def test_every_planned_design_has_the_baseline():
    for brief in BRIEFS:
        spec = plan_with_rules(brief)
        _check_baseline(spec)
        ArchitectureSpec.model_validate(spec.model_dump(by_alias=True))


def test_every_example_already_has_it():
    for name in catalog.pattern_names():
        spec = load_pattern(name)
        _check_baseline(spec)
        assert add_security(spec) is spec, name


def test_public_traffic_goes_through_the_firewall_with_its_labels():
    spec = ArchitectureSpec.model_validate(
        {
            "name": "Shop",
            "components": [
                {"id": "users", "capability": "client"},
                {"id": "cdn", "capability": "cdn"},
                {"id": "api", "capability": "api-gateway"},
                {"id": "app", "capability": "serverless-function"},
                {"id": "db", "capability": "key-value-db"},
                {"id": "repo", "capability": "source-control"},
            ],
            "edges": [
                {"from": "users", "to": "cdn", "label": "HTTPS"},
                {"from": "cdn", "to": "api", "label": "/api/*"},
                {"from": "users", "to": "api"},
                {"from": "api", "to": "app"},
                {"from": "app", "to": "db"},
            ],
        }
    )
    secured = add_security(spec)
    edges = [(e.source, e.target, e.label) for e in secured.edges]
    assert ("cdn", "firewall", "/api/*") in edges and ("users", "firewall", "HTTPS") in edges
    assert edges.count(("firewall", "api", None)) == 1
    assert ("app", "secrets", None) in edges, "the app behind the front door reads them"
    ids = [c.id for c in secured.components]
    assert ids.index("audit") < ids.index("repo"), "baseline before the toolchain"
    assert add_security(secured) is secured, "adding it twice changes nothing"


def test_parts_a_design_has_no_use_for_are_left_out():
    spec = ArchitectureSpec.model_validate(
        {
            "name": "Static site",
            "components": [
                {"id": "users", "capability": "client"},
                {"id": "cdn", "capability": "cdn"},
            ],
            "edges": [{"from": "users", "to": "cdn"}],
        }
    )
    caps = _caps(add_security(spec))
    assert caps == {"client", "cdn", "audit-logging", "monitoring"}, "no app, data or entry"


def test_mcp_clients_can_add_it():
    spec = catalog.pattern_text("container-api")
    data = yaml.safe_load(spec)
    data["components"] = [c for c in data["components"] if c["capability"] != "waf"]
    data["edges"] = [e for e in data["edges"] if "firewall" not in (e["from"], e["to"])]
    data["edges"].append({"from": "users", "to": "lb"})
    data.pop("workflows")
    out = TOOLS["add_security_baseline"].func(spec_yaml=yaml.safe_dump(data))
    assert "capability: waf" in out["spec_yaml"]
