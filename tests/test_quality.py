"""The brief-by-brief quality checks (clarchy.quality)."""

from pathlib import Path

import pytest

from clarchy import quality
from clarchy.cli import main
from clarchy.spec import load_spec

BRIEF = (
    "A booking app for clinics in the UK. Patients sign in with their email address and "
    "book appointments. Every access to patient records is audited."
)


def write_case(folder: Path, name: str, body: str) -> Path:
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.yaml"
    path.write_text(body, encoding="utf-8")
    return path


CASE = """
title: Clinic booking
brief: |
  A booking app for clinics in the UK. Patients sign in with their email address and
  book appointments. Every access to patient records is audited.
needs:
  - need: Patients sign in
    quote: Patients sign in with their email address
    capabilities: [identity]
  - need: Bookings are kept
    quote: book appointments
    capabilities: [relational-db, key-value-db]
  - need: Access is audited
    quote: Every access to patient records is audited
    capabilities: [audit-logging]
missing: [budget, data]
"""


def spec(**extra):
    data = {
        "name": "Clinic booking",
        "requirements": {"region": "uk", "users": 5000},
        "components": [
            {"id": "users", "capability": "client"},
            {
                "id": "auth",
                "capability": "identity",
                "evidence": ["Patients sign in with their email address"],
            },
            # Cut mid-word: "ook appointments".
            {"id": "app", "capability": "container-service", "evidence": ["ook appointments"]},
            {"id": "db", "capability": "relational-db"},
            {"id": "audit", "capability": "audit-logging"},
        ],
        "edges": [{"from": "users", "to": "app"}, {"from": "app", "to": "db"}],
    }
    data.update(extra)
    return load_spec(data)


def test_cases_check_their_quotes_capabilities_and_facts(tmp_path):
    case = quality.BriefCase.load(write_case(tmp_path, "ok", CASE))
    assert [n.capabilities for n in case.needs][1] == ("relational-db", "key-value-db")
    assert case.missing == ("budget", "data") and not case.sample
    bad = {
        "quote": CASE.replace("quote: book appointments", "quote: cancel appointments"),
        "capability": CASE.replace("[audit-logging]", "[audit-trail]"),
        "fact": CASE.replace("[budget, data]", "[budget, colour]"),
        "brief": "title: Empty\nbrief: ''\nneeds: []\n",
    }
    for name, body in bad.items():
        with pytest.raises(ValueError):
            quality.BriefCase.load(write_case(tmp_path, name, body))


def test_the_committed_cases_load():
    cases = quality.load_cases(Path(__file__).parent.parent / "evals" / "briefs")
    assert len(cases) >= 10
    assert {c.sample for c in cases} == {True, False}, "samples and new briefs both"


def test_scores_coverage_quotes_and_reasons(tmp_path):
    case = quality.BriefCase.load(write_case(tmp_path, "c", CASE))
    s = quality.score(case, spec(), [], "rules", None)
    assert s.coverage == 1.0
    assert (s.quotes, s.verbatim, s.whole_words) == (2, 2, 1)
    assert s.bad_quotes == ["app: “ook appointments”"]
    # The client and the audit log (added to every design) need no quote.
    assert s.need_reason == 3 and s.with_reason == 2 and s.no_reason == ["db (relational-db)"]
    fewer = spec(
        components=spec().model_dump(by_alias=True)["components"][:3],
        edges=[{"from": "users", "to": "app"}],
    )
    s = quality.score(case, fewer, [], "rules", None)
    assert s.unmet == ["Bookings are kept", "Access is audited"]


def test_missing_facts_asked_assumed_silent_and_contradicted(tmp_path):
    case = quality.BriefCase.load(write_case(tmp_path, "c", CASE))
    s = quality.score(
        case,
        spec(
            open_questions=["Is there a monthly budget the design must fit?"],
            assumptions=["No region was mentioned, so the design uses US East."],
        ),
        [],
        "rules",
        None,
    )
    assert s.facts == {"budget": "asked", "data": "silent"}
    assert s.contradicted == ["region: “No region was mentioned, so the design uses US East.”"]
    s = quality.score(
        case,
        spec(assumptions=["No budget was given; the design keeps costs low."]),
        [],
        "rules",
        None,
    )
    assert s.facts["budget"] == "assumed" and not s.contradicted


def test_what_the_checks_caught_in_a_model_run(tmp_path):
    case = quality.BriefCase.load(write_case(tmp_path, "c", CASE))
    events = [
        {"type": "tool_result", "name": "submit_design", "ok": False, "summary": "x"},
        {"type": "tool_result", "name": "submit_design", "ok": True, "summary": "accepted"},
        {"type": "note", "text": "Removed 2 evidence quotes that did not appear in the document."},
        {
            "type": "notice",
            "text": "The AI planner stopped: x Showing the rule-based draft instead.",
        },
    ]
    s = quality.score(case, spec(), events, "rules", None)
    assert (s.rejected, s.removed_quotes, s.fell_back) == (1, 2, True)


def test_cost_and_cloud_checks(tmp_path):
    case = quality.BriefCase.load(write_case(tmp_path, "c", CASE))
    s = quality.score(case, spec(), [], "rules", None)
    assert set(s.mapped) == {"aws", "azure", "gcp", "oss"} and s.components == 4
    assert all(v and v > 0 for v in s.monthly.values())
    assert all(s.scaled[p] >= s.monthly[p] for p in quality.CLOUDS)
    tight = spec(requirements={"region": "uk", "users": 5000, "monthly_budget_usd": 1})
    flags = quality.score(case, tight, [], "rules", None).cost_flags
    assert any("budget" in f for f in flags)


def test_report_and_command(tmp_path):
    folder = tmp_path / "cases"
    write_case(folder, "c", CASE)
    out = tmp_path / "REPORT.md"
    assert main(["quality", str(folder), "--rules", "--report", str(out)]) == 0
    text = out.read_text()
    assert "planned by the rule-based planner" in text and "## Failures" in text
    row = next(line for line in text.splitlines() if line.startswith("| Clinic booking"))
    assert row.count("|") == 9
    assert main(["quality", str(folder), "--rules", "--min-coverage", "1.01"]) == 1
    assert main(["quality", str(tmp_path / "none"), "--rules"]) == 2


def test_a_model_run_is_scored_as_one(tmp_path):
    from helpers import POLICY_DOC
    from test_openai_compat import ChatServer

    from clarchy.planner.openai_compat import OpenAICompatLLM

    brief = "\n".join(f"  {line}" for line in POLICY_DOC.splitlines())
    write_case(tmp_path, "p", f"title: Policy\nbrief: |\n{brief}\nneeds: []\nmissing: []\n")
    llm = OpenAICompatLLM("scripted", "https://example.test/v1", "x", transport=ChatServer())
    [s] = quality.run(quality.load_cases(tmp_path), llm)
    assert (s.mode, s.model, s.fell_back, s.rejected) == ("ai", "scripted", False, 0)
    assert s.coverage is None, "a case without needs has no coverage"
