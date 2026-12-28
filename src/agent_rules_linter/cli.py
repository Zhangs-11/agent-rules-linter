from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .linter import LintConfig, LintReport, Severity, lint_paths


def _non_negative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid integer value: {value!r}") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("value must be >= 0")
    return parsed


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid integer value: {value!r}") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("value must be >= 1")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-rules-linter",
        description="Static linter for AGENTS.md, CLAUDE.md, and SKILL.md files.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Files or directories to lint (defaults to current directory).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--fail-on",
        choices=("error", "warning"),
        default="error",
        help="Minimum severity that causes exit code 1 (default: error).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Alias for --fail-on warning.",
    )
    parser.add_argument(
        "--max-bytes",
        type=_non_negative_int,
        default=16384,
        help="Max file size in bytes; 0 disables check (default: 16384).",
    )
    parser.add_argument(
        "--max-lines",
        type=_non_negative_int,
        default=300,
        help="Max line count; 0 disables check (default: 300).",
    )
    parser.add_argument(
        "--min-dup-chars",
        type=_positive_int,
        default=40,
        help="Min normalized chars for duplicate paragraph check (default: 40).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def format_text(report: LintReport) -> str:
    if not report.files:
        return "No target files (AGENTS.md, CLAUDE.md, SKILL.md) found."
    lines = [
        f"{item.file}:{item.line} [{item.severity}] {item.rule}: {item.message}"
        for item in report.findings
    ]
    lines.append(
        f"Checked {len(report.files)} file(s): "
        f"{report.error_count} error(s), {report.warning_count} warning(s)"
    )
    return "\n".join(lines)


def format_json(report: LintReport, fail_on: Severity) -> str:
    payload = {
        "version": __version__,
        "passed": report.passed(fail_on),
        "fail_on": fail_on,
        "summary": {
            "files_checked": len(report.files),
            "errors": report.error_count,
            "warnings": report.warning_count,
            "total_findings": len(report.findings),
        },
        "files": report.files,
        "findings": [item.to_dict() for item in report.findings],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    fail_on: Severity = "warning" if args.strict else args.fail_on
    config = LintConfig(
        max_bytes=args.max_bytes,
        max_lines=args.max_lines,
        min_duplicate_chars=args.min_dup_chars,
    )
    try:
        report = lint_paths(args.paths, config=config)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(format_json(report, fail_on))
    else:
        print(format_text(report))

    return 0 if report.passed(fail_on) else 1
