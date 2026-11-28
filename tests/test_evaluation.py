"""The evaluation harness (evaluation.py) and, once it has cases, the AWS suite."""

from pathlib import Path

import pytest

from clarchy import evaluation
from clarchy.cli import main
from clarchy.evaluation import Case, matches, score

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "aws"


def _case(*expected: str) -> Case:
    names = tuple(tuple(n.strip() for n in e.split("|")) for e in expected)
    return Case("c", "A case", "https://example.org/ref", "aws", "A brief.", names)


def test_names_match_by_their_words():
    assert matches("Amazon RDS", "Amazon RDS for PostgreSQL")
    assert matches("Amazon ECS", "Amazon ECS on AWS Fargate")
    assert matches("AWS Fargate", "Amazon ECS on AWS Fargate")
    assert matches("Amazon ElastiCache", "Amazon ElastiCache (Redis OSS / Valkey)")
    assert not matches("Elastic Load Balancing", "Application Load Balancer")
    assert not matches("Amazon Aurora", "Amazon RDS for PostgreSQL")
    assert not matches("Amazon", "Amazon S3"), "a name with no words of its own matches nothing"


def test_recall_precision_and_equivalents():
    services = ["Amazon CloudFront", "Amazon S3", "Amazon S3 Glacier Deep Archive", "AWS KMS"]
    result = score(_case("Amazon CloudFront", "Amazon S3", "Amazon Aurora | Amazon RDS"), services)
    assert result.found == ["Amazon CloudFront", "Amazon S3"], "S3 is S3, not Glacier"
    assert result.missing == ["Amazon Aurora | Amazon RDS"]
    assert result.extra == ["Amazon S3 Glacier Deep Archive", "AWS KMS"]
    assert result.recall == pytest.approx(2 / 3)
    assert result.precision == pytest.approx(2 / 4)
    either = score(_case("Amazon Aurora | Amazon RDS"), ["Amazon RDS for PostgreSQL"])
    assert either.recall == 1.0


def test_the_report_keeps_equivalents_inside_their_cell():
    result = score(_case("Amazon Aurora | Amazon RDS"), ["AWS Lambda"])
    row = evaluation.report([result], "test").splitlines()[-1]
    assert "Amazon Aurora or Amazon RDS" in row
    assert row.count("|") == 7, "six cells, so seven bars"


def test_parts_added_on_purpose_do_not_count_against_precision():
    services = ["Amazon CloudFront", "Amazon S3", "AWS WAF", "AWS KMS", "Amazon SQS"]
    on_purpose = frozenset({"AWS WAF", "AWS KMS"})
    result = score(_case("Amazon CloudFront", "Amazon S3", "AWS WAF"), services, on_purpose)
    assert result.found == ["Amazon CloudFront", "Amazon S3", "AWS WAF"], "shown, so it counts"
    assert result.on_purpose == ["AWS KMS"] and result.extra == ["Amazon SQS"]
    assert result.precision == pytest.approx(3 / 4), "KMS is left out, SQS is not"


def test_a_case_file_needs_a_source_brief_and_services(tmp_path):
    (tmp_path / "x.yaml").write_text("title: X\nbrief: A brief.\nexpected_services: [Amazon S3]\n")
    with pytest.raises(ValueError, match="source"):
        Case.load(tmp_path / "x.yaml")


def test_eval_command_plans_scores_and_reports(tmp_path):
    folder = tmp_path / "cases"
    folder.mkdir()
    (folder / "web.yaml").write_text(
        "title: Web app\n"
        "source: https://example.org/web-app\n"
        "brief: >\n"
        "  A web app for 20,000 users who sign in and keep their orders in a PostgreSQL\n"
        "  database. Pages are served worldwide.\n"
        "expected_services:\n"
        "  - Amazon CloudFront\n  - Amazon RDS\n  - Amazon Cognito\n"
    )
    report = tmp_path / "report.md"
    assert main(["eval", str(folder), "--rules", "--report", str(report)]) == 0
    text = report.read_text()
    assert "[Web app](https://example.org/web-app) | 100%" in text
    assert main(["eval", str(folder), "--rules", "--min-recall", "1.01"]) == 1, "below the bar"
    assert main(["eval", str(tmp_path / "none"), "--rules"]) == 2


def test_the_toolchain_is_not_counted():
    from clarchy.spec import load_pattern

    services = evaluation.design_services(load_pattern("serverless-web-app"), "aws")
    assert "AWS CodeBuild" not in services and "AWS Lambda" in services


@pytest.mark.skipif(not list(CASES.glob("*.yaml")), reason="no AWS cases yet")
def test_aws_suite_does_not_fall_below_its_baseline():
    """The recall the rule-based planner reached when the cases were last scored
    (evals/aws/baseline.txt). A change that lowers it fails; one that raises it should
    raise the baseline too."""
    results = evaluation.run(evaluation.load_cases(CASES))
    recall, _ = evaluation.totals(results)
    baseline = float((CASES / "baseline.txt").read_text().split()[0])
    assert recall >= baseline - 1e-9, evaluation.report(results, "rule-based planner")
