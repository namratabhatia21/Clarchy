import re

import pytest

from clarchy import catalog
from clarchy.mapping import map_to_provider
from clarchy.planner.rules import analyse, plan_with_rules

SAMPLES = {sample_id: text for sample_id, _title, text in catalog.samples()}


def compute(spec):
    return next(c.capability for c in spec.components if c.id == "app")


@pytest.mark.parametrize("sample_id", sorted(SAMPLES))
def test_samples_produce_complete_valid_designs(sample_id):
    text = SAMPLES[sample_id]
    spec = plan_with_rules(text, source="sample")
    assert spec.provenance.mode == "rules"
    tiers = {c.tier for c in spec.components}
    assert {"external", "delivery", "compute", "platform"} <= tiers
    assert spec.workflows
    for provider in catalog.providers():
        map_to_provider(spec, provider)
    for comp in spec.components:
        if comp.tier not in ("external", "delivery"):
            assert comp.rationale, comp.id
        for quote in comp.evidence:
            assert quote in text, f"{comp.id}: evidence must be quoted verbatim"


def test_each_sample_picks_the_right_compute():
    designs = {sid: plan_with_rules(text) for sid, text in SAMPLES.items()}
    assert compute(designs["clinic-booking"]) == "container-service"  # "already in Docker"
    assert compute(designs["fleet-telemetry"]) == "kubernetes"
    assert compute(designs["invoice-processing"]) == "serverless-function"  # bursty volumes
    assert compute(designs["field-service-assistant"]) == "container-service"  # streams answers


def test_enterprise_ai_sample_gets_agents_security_and_records():
    spec = plan_with_rules(SAMPLES["field-service-assistant"])
    req = spec.requirements
    assert (req.users, req.region, req.developers, req.retention_years) == (
        6_000,
        "eu-central",
        8,
        7,
    )
    assert {"GDPR", "ISO 27001"} <= set(req.compliance)
    caps = {c.capability for c in spec.components}
    assert {
        "agent-orchestration",
        "llm-gateway",
        "llm-observability",
        "ai-guardrails",
        "vector-search",
        "access-governance",
        "audit-logging",
        "key-management",
        "backup",
        "archive-storage",
        "dev-environment",
        "ai-coding-assistant",
    } <= caps
    edges = {(e.source, e.target) for e in spec.edges}
    assert {("app", "agent"), ("agent", "gateway"), ("gateway", "llm"), ("devenv", "repo")} <= edges
    assert not spec.open_questions


def test_retention_takes_the_longest_period_in_a_sentence():
    spec = plan_with_rules(
        "An internal tool for 200 employees. Chat logs are kept for 6 months and audit "
        "logs for 7 years."
    )
    assert spec.requirements.retention_years == 7
    assert "archive-storage" in {c.capability for c in spec.components}


def test_fleet_reads_numbers_region_and_scales_workers_with_keda():
    spec = plan_with_rules(SAMPLES["fleet-telemetry"])
    req = spec.requirements
    assert req.region == "eu-central"
    assert req.peak_rps == 800
    assert str(req.availability_target) == "99.9"
    caps = {c.capability for c in spec.components}
    assert {"stream", "data-warehouse", "event-autoscaling", "container-registry"} <= caps


def test_unknowns_become_assumptions_and_questions():
    spec = plan_with_rules("A small internal tool where staff upload receipts for approval.")
    assert any("10,000 monthly users" in a for a in spec.assumptions)
    assert any("budget" in q for q in spec.open_questions)
    assert spec.requirements.region == "us-east"


def test_untitled_text_is_named_from_its_first_sentence():
    plan = analyse("We want a simple photo sharing app where friends upload pictures.")
    assert plan.name == "Photo sharing app"
    assert analyse("Orders and payments for our bakery.").name == "Your application"
    assert analyse("# Clinic portal\n\nPatients book visits.").name == "Clinic portal"


def test_rationales_read_naturally():
    spec = plan_with_rules(
        "A photo sharing app. Traffic is spiky. Users upload photos and videos; thumbnails "
        "and notifications are made in the background. Orders, payments and invoices are "
        "stored, with shopping carts kept per session."
    )
    reasons = {c.id: c.rationale for c in spec.components}
    assert reasons["app"].endswith("which suits spiky traffic.")
    assert reasons["files"] == "Durable, low-cost storage for photos and videos."
    assert "while thumbnails and notifications run" in reasons["queue"]
    assert reasons["db"].startswith("Records such as orders, payments and invoices need")
    assert "shopping carts" in reasons["kv"] and "sessions" in reasons["kv"]
    # No raw matched words leaking into sentences ("storage for photo and upload").
    for text in reasons.values():
        assert not re.search(r"\b(upload|queue and|background run)\b", text or "")


def test_region_and_compliance_from_text():
    spec = plan_with_rules(
        "A clinic booking site for patients in Mumbai. HIPAA and GDPR apply. Budget is "
        "$24,000 per year."
    )
    assert spec.requirements.region == "india-mumbai"
    assert spec.requirements.compliance == ["HIPAA", "GDPR"]
    assert spec.requirements.monthly_budget_usd == 2000


@pytest.mark.parametrize(
    "phrase",
    [
        "Each conversation's history is kept for follow-up questions.",
        "We keep the history of each chat.",
        "Orders are simple key-based records.",
        "Profiles are looked up by ID.",
    ],
)
def test_key_value_data_is_recognised_in_other_words(phrase):
    spec = plan_with_rules("An internal tool for 80,000 staff, packaged as containers. " + phrase)
    assert "key-value-db" in {c.capability for c in spec.components}


@pytest.mark.parametrize(
    ("brief", "streamed"),
    [
        ("Devices send 5,000 events per second at peak.", True),
        ("We ingest about 3,000 social media posts a second.", True),
        ("Shops send 200 million click events a day.", True),
        ("The service gets 40 messages a minute.", False),
        ("The API serves 5,000 requests per second.", False),
    ],
)
def test_a_high_event_rate_means_a_stream(brief, streamed):
    spec = plan_with_rules("A data service. " + brief)
    assert ("stream" in {c.capability for c in spec.components}) is streamed
    if streamed:
        stream = next(c for c in spec.components if c.capability == "stream")
        assert stream.evidence and stream.evidence[0] in "A data service. " + brief


@pytest.mark.parametrize(
    "sentence",
    [
        "Users search recipes by keyword with typo tolerance.",
        "Engineers can search the logs and build dashboards.",
        "Every order must be searchable.",
    ],
)
def test_full_text_search_gets_a_search_index(sentence):
    text = "A web app for 20,000 users. " + sentence
    spec = plan_with_rules(text)
    search = next(c for c in spec.components if c.capability == "search")
    assert search.evidence == [sentence.rstrip(".") + "."] or search.evidence[0] in text
    for provider in catalog.providers():
        map_to_provider(spec, provider)


def test_semantic_search_alone_is_not_full_text_search():
    spec = plan_with_rules("A chatbot that answers from our policy documents with semantic search.")
    caps = {c.capability for c in spec.components}
    assert "vector-search" in caps and "search" not in caps
