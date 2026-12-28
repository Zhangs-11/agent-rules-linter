from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Sequence
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token

Severity = Literal["error", "warning"]

TARGET_FILENAMES: frozenset[str] = frozenset({"AGENTS.md", "CLAUDE.md", "SKILL.md"})
IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        "dist",
        "build",
        ".tox",
        ".eggs",
    }
)
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class LintConfig:
    max_bytes: int = 16384
    max_lines: int = 300
    min_duplicate_chars: int = 40


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    rule: str
    severity: Severity
    message: str

    def to_dict(self) -> dict[str, str | int]:
        return {
            "file": self.file,
            "line": self.line,
            "rule": self.rule,
            "severity": self.severity,
            "message": self.message,
        }


@dataclass
class LintReport:
    files: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == "warning")

    def passed(self, fail_on: Severity = "error") -> bool:
        if fail_on == "warning":
            return len(self.findings) == 0
        return self.error_count == 0


def discover_files(paths: Sequence[Path]) -> list[Path]:
    targets = list(paths) if paths else [Path(".")]
    found: list[Path] = []
    seen: set[Path] = set()
    for raw_path in targets:
        if not raw_path.exists():
            raise FileNotFoundError(f"Path not found: {raw_path}")
        if raw_path.is_file():
            resolved = raw_path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                found.append(raw_path)
            continue
        if raw_path.is_dir():
            for dirpath, dirnames, filenames in os.walk(raw_path):
                dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
                for name in sorted(filenames):
                    if name in TARGET_FILENAMES:
                        candidate = Path(dirpath) / name
                        resolved = candidate.resolve()
                        if resolved not in seen:
                            seen.add(resolved)
                            found.append(candidate)
    return found
