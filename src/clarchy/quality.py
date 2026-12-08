"""Quality checks on Clarchy's designs, brief by brief (docs/EVALS.md explains each one).

A case is a YAML file in evals/briefs: a brief (inline, or one of the samples by id),
the needs a reader finds in it, each with the brief's own words and the capabilities
that would meet it, and the facts the brief leaves out. Clarchy plans the brief, by the
rule-based planner or by a model, and six things are measured:

- coverage: the share of the case's needs that the design meets;
- traceability: whether the design's evidence quotes are the brief's words, whole
  words included, and how many components that need a reason carry one;
- invented parts: submissions the checks rejected, quotes they removed, and whether
  the model run fell back to the rule-based planner;
- consistency across clouds: components that map to a close or exact service on
  AWS, Azure, Google Cloud and open source;
- cost sanity: a positive estimate on every cloud, an estimate that does not drop when
  the load grows tenfold, the spread between clouds and the distance from the stated
  budget;
- missing facts: for each fact the brief leaves out, whether the design asks about it,
  states an assumption, or fills it in silently; and, for the facts the brief does give,
  any assumption that says they were missing.

The thresholds are choices, written as constants below; the report shows the numbers.
"""

from __future__ import annotations

import asyncio
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from clarchy import catalog
from clarchy.evaluation import ON_PURPOSE
from clarchy.mapping import map_to_provider
from clarchy.pricing import estimate
from clarchy.spec import ArchitectureSpec

CLOUDS = ("aws", "azure", "gcp")
# A design whose priciest cloud costs more than this many times its cheapest is flagged.
SPREAD_LIMIT = 3.0
# A design costing outside this share of the stated budget is flagged.
BUDGET_BAND = (0.25, 2.0)
# The load the scale check multiplies users, peak traffic and data by.
SCALE = 10

# The facts a case can leave out: the requirement they fill, and words that show a
# question or an assumption is about them.
FACTS: dict[str, tuple[str, re.Pattern[str]]] = {
    "users": ("users", re.compile(r"\b(users?|people|customers|visitors|how many)\b", re.I)),
    "traffic": (
        "peak_rps",
        re.compile(r"\b(traffic|peak|requests? (a|per) second|load|concurren\w*)\b", re.I),
    ),
    "data": (
        "data_gb",
        re.compile(r"\b(data volume|how much data|storage|stored|[GT]B|gigabytes?)\b", re.I),
    ),
    "region": (
        "region",
        re.compile(r"\b(region|countr(y|ies)|located|location|residency|hosted)\b", re.I),
    ),
    "availability": (
        "availability_target",
        re.compile(r"\b(availability|uptime|downtime|SLA|recovery)\b", re.I),
    ),
    "budget": ("monthly_budget_usd", re.compile(r"\b(budget|spend|costs?)\b", re.I)),
}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


@dataclass(frozen=True)
class Need:
    need: str
    quote: str
    capabilities: tuple[str, ...]


@dataclass(frozen=True)
class BriefCase:
    id: str
    title: str
    brief: str
    needs: tuple[Need, ...]
    missing: tuple[str, ...]
    sample: bool  # one of the site's samples, which the rules were written against

    @classmethod
    def load(cls, path: Path) -> BriefCase:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        brief = data.get("brief")
        if data.get("sample"):
            texts = {sid: text for sid, _title, text in catalog.samples()}
            if data["sample"] not in texts:
                raise ValueError(f"{path.name}: unknown sample {data['sample']!r}")
            brief = texts[data["sample"]]
        if not str(brief or "").strip():
            raise ValueError(f"{path.name}: a case needs a brief or a sample")
        known = catalog.capabilities()
        needs = []
        for item in data.get("needs") or []:
            caps = tuple(item["capabilities"])
            unknown = [c for c in caps if c not in known]
            if unknown:
                raise ValueError(f"{path.name}: unknown capabilities {unknown}")
            if _normalise(item["quote"]) not in _normalise(brief):
                raise ValueError(f"{path.name}: {item['quote']!r} is not in the brief")
            needs.append(Need(item["need"], item["quote"], caps))
        missing = tuple(data.get("missing") or ())
        if unknown := [m for m in missing if m not in FACTS]:
            raise ValueError(f"{path.name}: unknown facts {unknown}; use {', '.join(FACTS)}")
        return cls(path.stem, data["title"], brief, tuple(needs), missing, bool(data.get("sample")))


def load_cases(folder: str | Path) -> list[BriefCase]:
    return [BriefCase.load(p) for p in sorted(Path(folder).glob("*.yaml"))]


@dataclass
class Scores:
    case: BriefCase
    mode: str
    model: str | None
    met: list[str] = field(default_factory=list)
    unmet: list[str] = field(default_factory=list)
    quotes: int = 0
    verbatim: int = 0
    whole_words: int = 0
    bad_quotes: list[str] = field(default_factory=list)  # not verbatim, or cut mid-word
    need_reason: int = 0
    with_reason: int = 0
    no_reason: list[str] = field(default_factory=list)
    rejected: int = 0  # submissions the checks turned down (model runs)
    removed_quotes: int = 0  # quotes the checks removed (model runs)
    fell_back: bool = False
    mapped: dict[str, int] = field(default_factory=dict)  # provider -> close or exact
    partial: dict[str, list[str]] = field(default_factory=dict)
    components: int = 0
    monthly: dict[str, float | None] = field(default_factory=dict)
    scaled: dict[str, float | None] = field(default_factory=dict)
    budget: float | None = None
    cost_flags: list[str] = field(default_factory=list)
    facts: dict[str, str] = field(default_factory=dict)  # fact -> asked | assumed | silent
    contradicted: list[str] = field(default_factory=list)  # "No ..." about a stated fact

    @property
    def coverage(self) -> float | None:
        total = len(self.met) + len(self.unmet)
        return len(self.met) / total if total else None

    @property
    def consistency(self) -> float:
        cells = self.components * len(self.mapped)
        return sum(self.mapped.values()) / cells if cells else 0.0


def plan(brief: str, llm=None) -> tuple[ArchitectureSpec, list[dict[str, Any]], str, str | None]:
    """Plan a brief the way `clarchy plan` does, keeping the run's events."""
    from clarchy.ingest import from_text
    from clarchy.planner import PlanOptions, run_plan

    events: list[dict[str, Any]] = []

    async def emit(event: dict[str, Any]) -> None:
        events.append(event)

    options = PlanOptions(mode="auto" if llm else "rules", toolbox="local")
    result = asyncio.run(run_plan(from_text(brief), options, llm=llm, emit=emit))
    return result.spec, events, result.mode, result.model


def _whole_words(quote: str, document: str) -> bool:
    doc, q = _normalise(document), _normalise(quote)
    start = doc.find(q)
    end = start + len(q)
    before = doc[start - 1] if start > 0 else " "
    after = doc[end] if end < len(doc) else " "
    starts = not (before.isalnum() and q[:1].isalnum())
    ends = not (after.isalnum() and q[-1:].isalnum())
    return starts and ends


def _monthly(spec: ArchitectureSpec, provider: str) -> float | None:
    cost = estimate(map_to_provider(spec, provider))
    return cost["monthly"] if cost.get("available") else None


def _scaled(spec: ArchitectureSpec) -> ArchitectureSpec:
    req = spec.requirements
    bigger = {
        "users": (req.users or 10_000) * SCALE,
        "peak_rps": req.peak_rps * SCALE if req.peak_rps else None,
        "data_gb": (req.data_gb or 20) * SCALE,
    }
    return spec.model_copy(update={"requirements": req.model_copy(update=bigger)})


def score(case: BriefCase, spec: ArchitectureSpec, events, mode, model) -> Scores:
    s = Scores(case, mode, model)
    caps = {c.capability for c in spec.components}

    # Coverage
    for need in case.needs:
        (s.met if caps & set(need.capabilities) else s.unmet).append(need.need)

    # Traceability
    doc = _normalise(case.brief)
    for comp in spec.components:
        for quote in comp.evidence:
            s.quotes += 1
            if _normalise(quote) in doc:
                s.verbatim += 1
                if _whole_words(quote, case.brief):
                    s.whole_words += 1
                    continue
            s.bad_quotes.append(f"{comp.id}: “{quote}”")
        if comp.tier != "delivery" and comp.capability not in ON_PURPOSE | {"client"}:
            s.need_reason += 1
            if comp.evidence:
                s.with_reason += 1
            else:
                s.no_reason.append(f"{comp.id} ({comp.capability})")

    # Invented parts: what the checks caught in a model run
    for e in events:
        if e.get("type") == "tool_result" and e.get("name") == "submit_design" and not e["ok"]:
            s.rejected += 1
        if e.get("type") == "note" and (m := re.search(r"Removed (\d+) evidence", e["text"])):
            s.removed_quotes += int(m.group(1))
        if e.get("type") == "notice" and "rule-based draft instead" in e.get("text", ""):
            s.fell_back = True

    # Consistency across clouds
    drawn = [c for c in spec.components if c.capability != "client"]
    s.components = len(drawn)
    ids = {c.id for c in drawn}
    for provider in catalog.providers():
        arch = map_to_provider(spec, provider)
        good = [
            m.component.id
            for m in arch.components
            if m.component.id in ids and m.choice and m.choice.fidelity in ("exact", "close")
        ]
        s.mapped[provider] = len(good)
        s.partial[provider] = sorted(ids - set(good))

    # Cost sanity
    bigger = _scaled(spec)
    for provider in CLOUDS:
        s.monthly[provider] = _monthly(spec, provider)
        s.scaled[provider] = _monthly(bigger, provider)
        now, later = s.monthly[provider], s.scaled[provider]
        if now is None or not math.isfinite(now) or now <= 0:
            s.cost_flags.append(f"{provider}: no positive estimate")
        elif later is not None and later < now:
            s.cost_flags.append(
                f"{provider}: ${later:,.0f} at {SCALE}x the load, below ${now:,.0f}"
            )
    prices = [v for v in s.monthly.values() if v]
    if len(prices) > 1 and max(prices) > SPREAD_LIMIT * min(prices):
        s.cost_flags.append(
            f"clouds differ {max(prices) / min(prices):.2f}x (${min(prices):,.0f} to "
            f"${max(prices):,.0f})"
        )
    s.budget = spec.requirements.monthly_budget_usd
    if s.budget and prices:
        low, high = BUDGET_BAND
        cheapest = min(prices)
        if not low * s.budget <= cheapest <= high * s.budget:
            s.cost_flags.append(
                f"cheapest cloud ${cheapest:,.0f} against a ${s.budget:,.0f} budget "
                f"({cheapest / s.budget:.2f}x)"
            )

    # Missing facts
    for fact in case.missing:
        _field, words = FACTS[fact]
        if any(words.search(q) for q in spec.open_questions):
            s.facts[fact] = "asked"
        elif any(words.search(a) for a in spec.assumptions):
            s.facts[fact] = "assumed"
        else:
            s.facts[fact] = "silent"
    for assumption in spec.assumptions:
        if not assumption.startswith("No "):
            continue
        claimed = assumption.split(",")[0].split(";")[0]
        for fact, (_field, words) in FACTS.items():
            if fact not in case.missing and words.search(claimed):
                s.contradicted.append(f"{fact}: “{assumption}”")
    return s


def run(cases: list[BriefCase], llm=None) -> list[Scores]:
    return [score(c, *plan(c.brief, llm)) for c in cases]


def _coverage(scores: list[Scores]) -> float:
    met = sum(len(s.met) for s in scores)
    needs = met + sum(len(s.unmet) for s in scores)
    return met / needs if needs else 0.0


@dataclass(frozen=True)
class Totals:
    coverage: float
    coverage_samples: float
    coverage_new: float
    verbatim: float
    whole_words: float
    with_reason: float
    rejected: int
    removed_quotes: int
    fell_back: int
    consistency: dict[str, float]
    cost_flags: int
    facts_handled: float
    facts_silent: int
    contradicted: int


def totals(scores: list[Scores]) -> Totals:
    quotes = sum(s.quotes for s in scores)
    reasons = sum(s.need_reason for s in scores)
    facts = [v for s in scores for v in s.facts.values()]
    providers = scores[0].mapped if scores else {}
    cells = sum(s.components for s in scores)
    return Totals(
        coverage=_coverage(scores),
        coverage_samples=_coverage([s for s in scores if s.case.sample]),
        coverage_new=_coverage([s for s in scores if not s.case.sample]),
        verbatim=sum(s.verbatim for s in scores) / quotes if quotes else 0.0,
        whole_words=sum(s.whole_words for s in scores) / quotes if quotes else 0.0,
        with_reason=sum(s.with_reason for s in scores) / reasons if reasons else 0.0,
        rejected=sum(s.rejected for s in scores),
        removed_quotes=sum(s.removed_quotes for s in scores),
        fell_back=sum(s.fell_back for s in scores),
        consistency={
            p: sum(s.mapped[p] for s in scores) / cells if cells else 0.0 for p in providers
        },
        cost_flags=sum(len(s.cost_flags) for s in scores),
        facts_handled=sum(v != "silent" for v in facts) / len(facts) if facts else 0.0,
        facts_silent=sum(v == "silent" for v in facts),
        contradicted=sum(len(s.contradicted) for s in scores),
    )


def _cell(items: list[str]) -> str:
    return "<br>".join(i.replace("|", "/") for i in items) or "-"


def report(scores: list[Scores], how: str) -> str:
    """A Markdown report: the totals, a row per case, then every failure."""
    t = totals(scores)
    pct = lambda v: f"{v:.0%}"  # noqa: E731
    money = lambda v: "-" if v is None else f"${v:,.0f}"  # noqa: E731
    lines = [
        "# Quality of the designs, brief by brief",
        "",
        f"{len(scores)} briefs, planned by the {how}.",
        "",
        "| Measure | Result |",
        "|---|---|",
        f"| Requirement coverage (needs the design meets) | {pct(t.coverage)} |",
        f"| ... on the site's sample briefs / on the other briefs | "
        f"{pct(t.coverage_samples)} / {pct(t.coverage_new)} |",
        f"| Evidence quotes found verbatim in the brief | {pct(t.verbatim)} |",
        f"| Evidence quotes that also start and end on whole words | {pct(t.whole_words)} |",
        f"| Components that need a reason and carry a quote | {pct(t.with_reason)} |",
        f"| Submissions rejected by the checks / quotes removed | {t.rejected} / "
        f"{t.removed_quotes} |",
        f"| Runs that fell back to the rule-based planner | {t.fell_back} |",
        "| Components on a close or exact service | "
        + ", ".join(f"{p} {pct(v)}" for p, v in t.consistency.items())
        + " |",
        f"| Cost warnings | {t.cost_flags} |",
        f"| Missing facts asked about or assumed | {pct(t.facts_handled)} "
        f"({t.facts_silent} filled in silently) |",
        f"| Assumptions that call a stated fact missing | {t.contradicted} |",
        "",
        "| Brief | Coverage | Quotes whole / all | With a reason | AWS | Azure | Google Cloud "
        "| Missing facts |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in scores:
        cov = "-" if s.coverage is None else pct(s.coverage)
        facts = ", ".join(f"{k}: {v}" for k, v in s.facts.items()) or "-"
        lines.append(
            f"| {s.case.title} | {cov} | {s.whole_words} / {s.quotes} | "
            f"{s.with_reason} / {s.need_reason} | {money(s.monthly.get('aws'))} | "
            f"{money(s.monthly.get('azure'))} | {money(s.monthly.get('gcp'))} | {facts} |"
        )
    lines += ["", "## Failures", ""]
    for s in scores:
        found = [
            ("Needs not met", s.unmet),
            ("Quotes not verbatim or cut mid-word", s.bad_quotes),
            ("Components without a quote", s.no_reason),
            ("Cost warnings", s.cost_flags),
            ("Missing facts filled in silently", [k for k, v in s.facts.items() if v == "silent"]),
            ("Assumptions that call a stated fact missing", s.contradicted),
            (
                "Partial or no match",
                [f"{p}: {', '.join(v)}" for p, v in s.partial.items() if v],
            ),
        ]
        found = [(name, items) for name, items in found if items]
        if s.fell_back:
            found.insert(0, ("Fell back to the rule-based planner", ["yes"]))
        if not found:
            continue
        lines += [f"### {s.case.title}", ""]
        lines += [f"- **{name}:** {'; '.join(items)}" for name, items in found]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
