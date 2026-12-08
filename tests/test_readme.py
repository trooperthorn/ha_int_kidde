"""Tests that keep the README status badges pointed at real workflow files.

A badge that names a workflow file the repository does not have renders as
"workflow not found" on shields.io and its link lands on a GitHub 404, so a
reader cannot tell whether the suite passes. Renaming or retiring a workflow
does not touch the README, so this check is what catches the drift.
"""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).parents[1]
_README = _ROOT / "README.md"
_WORKFLOWS = _ROOT / ".github" / "workflows"

# The shields.io status image names the file after owner/repo, and the
# GitHub link names it after actions/workflows/.
_SHIELDS_WORKFLOW = re.compile(
    r"img\.shields\.io/github/actions/workflow/status/[^/]+/[^/]+/([^?\s)]+)"
)
_GITHUB_WORKFLOW = re.compile(r"github\.com/[^/]+/[^/]+/actions/workflows/([^/?\s)#]+)")


def _referenced_workflows() -> list[str]:
    """Return every workflow file name the README badges reference."""
    text = _README.read_text(encoding="utf-8")
    return _SHIELDS_WORKFLOW.findall(text) + _GITHUB_WORKFLOW.findall(text)


def test_readme_references_at_least_one_workflow() -> None:
    """The badge check below would pass vacuously if the pattern stopped matching."""
    assert _referenced_workflows()


def test_readme_workflow_badges_name_existing_files() -> None:
    """Every badge image and badge link names a file in .github/workflows."""
    existing = {path.name for path in _WORKFLOWS.iterdir() if path.suffix in {".yml", ".yaml"}}
    missing = sorted(set(_referenced_workflows()) - existing)
    assert not missing, f"README names workflow files that do not exist: {missing}"
