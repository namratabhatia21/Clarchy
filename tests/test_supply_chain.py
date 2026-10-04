"""Code from outside the repository runs at a version someone chose, and workflows hold no
more GitHub permissions than they say."""

import re
from importlib import resources
from pathlib import Path

WORKFLOWS = sorted((Path(__file__).parents[1] / ".github" / "workflows").glob("*.yml"))


def test_the_browser_installs_one_version_of_the_pdf_reader():
    core = resources.files("clarchy").joinpath("static", "core.js").read_text(encoding="utf-8")
    installs = re.findall(r"micropip\.install\('([^']+)'\)", core)
    assert installs and all(re.fullmatch(r"[\w-]+==[\d.]+", pkg) for pkg in installs), installs


def test_actions_outside_github_are_pinned_to_a_commit():
    for workflow in WORKFLOWS:
        for action in re.findall(r"uses:\s*([\w.-]+/[\w.-]+)@(\S+)", workflow.read_text()):
            owner_repo, ref = action
            if not owner_repo.startswith("actions/"):
                assert re.fullmatch(r"[0-9a-f]{40}", ref), f"{workflow.name}: {owner_repo}@{ref}"


def test_every_workflow_declares_its_permissions():
    for workflow in WORKFLOWS:
        assert re.search(r"^permissions:", workflow.read_text(), re.M), workflow.name
