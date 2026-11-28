"""Evaluation: how close Clarchy's designs come to published reference architectures.

A case is a YAML file: a brief written in our own words from a published reference
architecture (for example one from the AWS Architecture Center), the address of that
source, and the services its diagram shows. Clarchy plans the brief, maps the design to
the case's provider and compares the services:

- recall: how many of the reference's services the design has (the main score);
- precision: how many of the design's services the reference has. The build-and-deploy
  toolchain is left out, because reference diagrams rarely draw it.

An expected service may list equivalents ("Amazon Aurora | Amazon RDS"): any one counts.
Names are compared by their words, without "Amazon", "AWS", case, words such as
"service" and anything in brackets. A reference service matches when all its words are
in one of the design's services: "Amazon RDS" matches "Amazon RDS for PostgreSQL" and
"Amazon ECS" matches "Amazon ECS on AWS Fargate", but "Elastic Load Balancing" does not
match "Application Load Balancer"; list such names as equivalents.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from clarchy import catalog
from clarchy.mapping import map_to_provider

_PREFIX = re.compile(r"^(amazon|aws|azure|google cloud|microsoft)\s+", re.I)


_FILLER = {
    "amazon",
    "aws",
    "azure",
    "google",
    "cloud",
    "microsoft",
    "service",
    "for",
    "on",
    "the",
    "and",
    "via",
}


def normalise(service: str) -> str:
    """'Amazon CloudFront (CDN)' -> 'cloudfront'."""
    name = re.sub(r"\s*\([^)]*\)", "", service).strip().lower()
    return _PREFIX.sub("", name).strip()


def _words(service: str) -> frozenset[str]:
    return frozenset(w for w in re.findall(r"[a-z0-9]+", normalise(service)) if w not in _FILLER)


def matches(reference: str, design: str) -> bool:
    """Whether a reference diagram's service is this design service (see the module notes)."""
    ref = _words(reference)
    return bool(ref) and ref <= _words(design)


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    source: str
    provider: str
    brief: str
    expected: tuple[tuple[str, ...], ...]  # each item: acceptable names for one service

    @classmethod
    def load(cls, path: Path) -> Case:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        provider = data.get("provider", "aws")
        if provider not in catalog.providers():
            raise ValueError(f"{path.name}: unknown provider {provider!r}")
        expected = tuple(
            tuple(name.strip() for name in str(item).split("|") if name.strip())
            for item in data["expected_services"]
        )
        if not expected or not data.get("source") or not str(data.get("brief", "")).strip():
            raise ValueError(f"{path.name}: a case needs a source, a brief and expected_services")
        return cls(path.stem, data["title"], data["source"], provider, data["brief"], expected)


@dataclass
class Result:
    case: Case
    services: list[str]  # what the design uses, toolchain left out
    found: list[str] = field(default_factory=list)  # expected services the design has
    missing: list[str] = field(default_factory=list)  # expected services it lacks
    extra: list[str] = field(default_factory=list)  # services the reference doesn't show

    @property
    def recall(self) -> float:
        return len(self.found) / (len(self.found) + len(self.missing))

    @property
    def precision(self) -> float:
        used = len(self.services)
        return (used - len(self.extra)) / used if used else 0.0


def score(case: Case, services: list[str]) -> Result:
    """Compare a design's services with the case's reference services."""
    result = Result(case, services)
    used: set[str] = set()
    for options in case.expected:
        # The closest unused match: "Amazon S3" is S3 before S3 Glacier Deep Archive.
        hits = [
            (len(_words(s) - _words(o)), s)
            for o in options
            for s in services
            if s not in used and matches(o, s)
        ]
        hit = min(hits)[1] if hits else None
        if hit:
            result.found.append(hit)
            used.add(hit)
        else:
            result.missing.append(" | ".join(options))
    result.extra = [s for s in services if s not in used]
    return result


def design_services(spec, provider: str) -> list[str]:
    """The services a design uses on one provider, toolchain and clients left out."""
    arch = map_to_provider(spec, provider)
    seen: dict[str, None] = {}
    for m in arch.components:
        if m.choice and m.component.tier != "delivery":
            seen.setdefault(m.choice.service)
    return list(seen)


def plan(brief: str, llm=None):
    """Plan a brief the way `clarchy plan` does: with the model if one is given."""
    from clarchy.ingest import from_text
    from clarchy.planner import PlanOptions, run_plan

    options = PlanOptions(mode="auto" if llm else "rules", toolbox="local")
    return asyncio.run(run_plan(from_text(brief), options, llm=llm)).spec


def load_cases(folder: str | Path) -> list[Case]:
    return [Case.load(p) for p in sorted(Path(folder).glob("*.yaml"))]


def run(cases: list[Case], llm=None) -> list[Result]:
    return [score(c, design_services(plan(c.brief, llm), c.provider)) for c in cases]


def totals(results: list[Result]) -> tuple[float, float]:
    """(recall, precision) over every case together."""
    found = sum(len(r.found) for r in results)
    expected = found + sum(len(r.missing) for r in results)
    used = sum(len(r.services) for r in results)
    extra = sum(len(r.extra) for r in results)
    return (found / expected if expected else 0.0, (used - extra) / used if used else 0.0)


def report(results: list[Result], how: str) -> str:
    """A Markdown report: the totals, then each case with what it missed and added."""
    recall, precision = totals(results)
    lines = [
        "# Evaluation against reference architectures",
        "",
        f"{len(results)} cases, planned by the {how}. "
        f"**Recall {recall:.0%}** (reference services the design has), "
        f"**precision {precision:.0%}** (design services the reference shows; "
        "build-and-deploy tools left out).",
        "",
        "| Case | Recall | Precision | Missing | Not in the reference |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        title = f"[{r.case.title}]({r.case.source})"
        # Equivalents are written "A | B"; a bare "|" would split the table's cells.
        missing = ", ".join(m.replace("|", "or") for m in r.missing) or "-"
        extra = ", ".join(r.extra) or "-"
        lines.append(f"| {title} | {r.recall:.0%} | {r.precision:.0%} | {missing} | {extra} |")
    return "\n".join(lines) + "\n"
