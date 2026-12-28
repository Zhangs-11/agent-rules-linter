from pathlib import Path

from agent_rules_linter import LintConfig, lint_paths


def test_broken_relative_link_and_duplicate_paragraph(tmp_path: Path):
    doc = tmp_path / "AGENTS.md"
    repeated = "Always run unit tests and verify build invariants before pushing code to main."
    doc.write_text(
        f"# Rules\n\nSee [missing](docs/not-found.md).\n\n{repeated}\n\n{repeated}\n",
        encoding="utf-8",
    )
    report = lint_paths([doc])
    rules = {f.rule for f in report.findings}
    assert "broken-relative-link" in rules
    assert "duplicate-paragraph" in rules
    assert not report.passed("error")


def test_skill_frontmatter_validation(tmp_path: Path):
    bad_skill = tmp_path / "bad" / "SKILL.md"
    bad_skill.parent.mkdir()
    bad_skill.write_text("# No frontmatter here\n", encoding="utf-8")

    good_skill = tmp_path / "good" / "SKILL.md"
    good_skill.parent.mkdir()
    good_skill.write_text(
        "---\nname: sample-skill\ndescription: Validates skill frontmatter cleanly.\n---\n\n# Sample\n",
        encoding="utf-8",
    )

    bad_report = lint_paths([bad_skill])
    assert any(f.rule == "skill-frontmatter-missing" for f in bad_report.findings)

    good_report = lint_paths([good_skill])
    assert good_report.findings == []
    assert good_report.passed("warning")


def test_size_and_line_limits(tmp_path: Path):
    doc = tmp_path / "CLAUDE.md"
    doc.write_text("\n".join(f"line {i}" for i in range(25)), encoding="utf-8")
    report = lint_paths([doc], config=LintConfig(max_bytes=50, max_lines=10))
    rules = {f.rule for f in report.findings}
    assert "file-too-large" in rules
    assert "file-too-many-lines" in rules
    assert report.passed("error")
    assert not report.passed("warning")
