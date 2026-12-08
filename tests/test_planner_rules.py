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


def test_wrapped_lines_still_match_and_quotes_stay_verbatim():
    text = (
        "A mobile app where home cooks post recipes with photos and search other\n"
        "people's recipes by ingredient, then save favourites.\n"
        "- Short list item\n"
        "- Another"
    )
    spec = plan_with_rules(text)
    search = next(c for c in spec.components if c.capability == "search")
    assert search.evidence and search.evidence[0] in text
    assert "\n" in search.evidence[0], "the quote keeps the document's own line break"
    from clarchy.planner.rules import unwrap

    assert unwrap(text).count("\n") == 2, "list items keep their lines"
    assert unwrap("# Title\nBody text.") == "# Title\nBody text."


def test_long_sentences_are_quoted_on_whole_words():
    sentence = (
        "The system stores patient contact details and appointment history, so it must "
        "follow HIPAA: every access to patient data is audited, data is encrypted, and "
        "appointment and consent records are kept for 6 years."
    )
    for comp in plan_with_rules(f"A booking app for clinics. {sentence}").components:
        for quote in comp.evidence:
            start = sentence.find(quote)
            if start == -1:
                continue
            end = start + len(quote)
            assert start == 0 or not sentence[start - 1].isalnum(), quote
            assert end == len(sentence) or not sentence[end].isalnum(), quote


def test_a_place_without_a_region_is_named_not_called_missing():
    plan = analyse("We sell concert tickets in Brazil through a website with 20,000 buyers.")
    assert plan.requirements.region == "us-east"
    assert any("no region in or near Brazil" in a for a in plan.assumptions)
    assert not any("No region was mentioned" in a for a in plan.assumptions)
    assert any("stay in Brazil" in q for q in plan.open_questions)


@pytest.mark.parametrize(("phrase", "users"), [("Our 40 analysts", 40), ("About 200 lawyers", 200)])
def test_users_named_by_role_are_counted(phrase, users):
    plan = analyse(f"{phrase} query sales data in a web dashboard.")
    assert plan.requirements.users == users
    assert not any("No user numbers" in a for a in plan.assumptions)
    assert any("No peak traffic was given" in a for a in plan.assumptions)


def test_defaults_for_data_and_traffic_are_stated():
    plan = analyse("A web app where staff book meeting rooms and see their bookings.")
    assert any("No data volume was given" in a and "20 GB" in a for a in plan.assumptions)
    plan = analyse("A web app for 2 TB of records that staff search by name.")
    assert not any("No data volume" in a for a in plan.assumptions)


def test_people_arriving_in_a_minute_set_the_peak():
    plan = analyse("Tickets go on sale and up to 50,000 people arrive in the first minute.")
    assert plan.requirements.peak_rps == pytest.approx(833.33, abs=0.01)


@pytest.mark.parametrize(
    ("sentence", "need"),
    [
        ("Analysts load the data into a warehouse they can query with SQL.", "analytics"),
        ("Every night we copy the day's changes from our databases.", "etl"),
        ("Lawyers get answers drawn from the firm's past opinions.", "vector"),
        ("We call the partner's webhook, retrying for up to 24 hours.", "jobs"),
        ("Emails must be visible only to analysts who are allowed to see them.", "access"),
        ("Orders are stored for 5 years.", "archive"),
        ("The site must stay up during a sale.", "web"),
    ],
)
def test_needs_said_in_other_words(sentence, need):
    before = analyse("An app for 500 staff.").needs
    assert need not in before and need in analyse(f"An app for 500 staff. {sentence}").needs


def test_a_warehouse_of_goods_is_not_a_data_warehouse():
    assert "analytics" not in analyse("Pickers in our warehouse scan parcels all day.").needs
