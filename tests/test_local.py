from pathlib import Path

from agent_rules_linter import discover_files, lint_paths


def test_project_instructions():
    root = Path(__file__).resolve().parents[1]
    files = discover_files([root])
    assert root / "AGENTS.md" in files
    assert not lint_paths(files).findings
