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


def _split_frontmatter(text: str) -> tuple[str | None, str, int, bool]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, 0, False
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            return "\n".join(lines[1:idx]), "\n".join(lines[idx + 1 :]), idx + 1, False
    return None, text, 0, True


def _find_yaml_key_line(yaml_text: str, key: str) -> int:
    pattern = re.compile(rf"^{re.escape(key)}\s*:")
    for idx, line in enumerate(yaml_text.splitlines()):
        if pattern.match(line):
            return idx + 2
    return 1


def _validate_skill_frontmatter(
    file_label: str,
    yaml_text: str | None,
    unclosed: bool,
    findings: list[Finding],
) -> None:
    if unclosed:
        findings.append(
            Finding(
                file=file_label,
                line=1,
                rule="skill-frontmatter-invalid",
                severity="error",
                message="Unclosed YAML frontmatter block in SKILL.md.",
            )
        )
        return
    if yaml_text is None:
        findings.append(
            Finding(
                file=file_label,
                line=1,
                rule="skill-frontmatter-missing",
                severity="error",
                message="SKILL.md must start with YAML frontmatter delimited by '---'.",
            )
        )
        return
    try:
        data = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        line_no = (mark.line + 2) if mark is not None else 1
        findings.append(
            Finding(
                file=file_label,
                line=line_no,
                rule="skill-frontmatter-invalid",
                severity="error",
                message=f"Invalid YAML frontmatter: {exc}",
            )
        )
        return
    if not isinstance(data, dict):
        findings.append(
            Finding(
                file=file_label,
                line=1,
                rule="skill-frontmatter-invalid",
                severity="error",
                message="YAML frontmatter must be a mapping.",
            )
        )
        return

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        findings.append(
            Finding(
                file=file_label,
                line=_find_yaml_key_line(yaml_text, "name"),
                rule="skill-metadata-invalid",
                severity="error",
                message="Skill metadata requires a non-empty string 'name'.",
            )
        )
    elif len(name) > 64 or not SKILL_NAME_RE.match(name):
        findings.append(
            Finding(
                file=file_label,
                line=_find_yaml_key_line(yaml_text, "name"),
                rule="skill-metadata-invalid",
                severity="error",
                message=(
                    "Skill 'name' must be 1-64 chars of lowercase letters, "
                    "digits, and single hyphens."
                ),
            )
        )

    description = data.get("description")
    if not isinstance(description, str) or not description.strip():
        findings.append(
            Finding(
                file=file_label,
                line=_find_yaml_key_line(yaml_text, "description"),
                rule="skill-metadata-invalid",
                severity="error",
                message="Skill metadata requires a non-empty string 'description'.",
            )
        )
    elif len(description.strip()) > 1024:
        findings.append(
            Finding(
                file=file_label,
                line=_find_yaml_key_line(yaml_text, "description"),
                rule="skill-metadata-warning",
                severity="warning",
                message="Skill 'description' exceeds 1024 characters.",
            )
        )

    if "license" in data:
        lic = data["license"]
        if not isinstance(lic, str) or not lic.strip():
            findings.append(
                Finding(
                    file=file_label,
                    line=_find_yaml_key_line(yaml_text, "license"),
                    rule="skill-metadata-invalid",
                    severity="error",
                    message="Skill 'license' must be a non-empty string when present.",
                )
            )

    if "compatibility" in data:
        compat = data["compatibility"]
        if not isinstance(compat, str) or not compat.strip():
            findings.append(
                Finding(
                    file=file_label,
                    line=_find_yaml_key_line(yaml_text, "compatibility"),
                    rule="skill-metadata-invalid",
                    severity="error",
                    message="Skill 'compatibility' must be a non-empty string when present.",
                )
            )
        elif len(compat.strip()) > 500:
            findings.append(
                Finding(
                    file=file_label,
                    line=_find_yaml_key_line(yaml_text, "compatibility"),
                    rule="skill-metadata-warning",
                    severity="warning",
                    message="Skill 'compatibility' exceeds 500 characters.",
                )
            )

    if "metadata" in data:
        meta = data["metadata"]
        if not isinstance(meta, dict) or any(not isinstance(k, str) for k in meta):
            findings.append(
                Finding(
                    file=file_label,
                    line=_find_yaml_key_line(yaml_text, "metadata"),
                    rule="skill-metadata-invalid",
                    severity="error",
                    message="Skill 'metadata' must be a mapping with string keys.",
                )
            )

    if "allowed-tools" in data:
        allowed = data["allowed-tools"]
        valid_str = isinstance(allowed, str) and bool(allowed.strip())
        valid_list = isinstance(allowed, list) and all(
            isinstance(item, str) and bool(item.strip()) for item in allowed
        )
        if not (valid_str or valid_list):
            findings.append(
                Finding(
                    file=file_label,
                    line=_find_yaml_key_line(yaml_text, "allowed-tools"),
                    rule="skill-metadata-invalid",
                    severity="error",
                    message="Skill 'allowed-tools' must be a non-empty string or list of strings.",
                )
            )


def _check_links(
    file_path: Path,
    file_label: str,
    tokens: list[Token],
    body_start_line: int,
    findings: list[Finding],
) -> None:
    base_dir = file_path.parent
    for token in tokens:
        if token.type != "inline" or not token.children:
            continue
        base_line = token.map[0] if token.map else 0
        max_line = (
            token.map[1] - 1
            if token.map and token.map[1] > token.map[0]
            else base_line
        )
        rel_line = 0
        for child in token.children:
            if child.type in ("softbreak", "hardbreak"):
                rel_line += 1
                continue
            raw_target: str | int | float | None = None
            if child.type == "link_open":
                raw_target = child.attrGet("href")
            elif child.type == "image":
                raw_target = child.attrGet("src")
            if not isinstance(raw_target, str) or not raw_target.strip():
                continue
            parsed = urlsplit(raw_target.strip())
            if parsed.scheme or parsed.netloc:
                continue
            rel_path = unquote(parsed.path)
            if not rel_path or rel_path.startswith("/"):
                continue
            if not (base_dir / rel_path).exists():
                line_no = body_start_line + min(base_line + rel_line, max_line) + 1
                findings.append(
                    Finding(
                        file=file_label,
                        line=line_no,
                        rule="broken-relative-link",
                        severity="error",
                        message=f"Broken relative link target: {rel_path}",
                    )
                )


def _extract_inline_text(inline_token: Token) -> str:
    if not inline_token.children:
        return inline_token.content
    parts: list[str] = []
    for child in inline_token.children:
        if child.type in ("text", "code_inline"):
            parts.append(child.content)
        elif child.type in ("softbreak", "hardbreak"):
            parts.append(" ")
        elif child.type == "image" and child.content:
            parts.append(child.content)
    return "".join(parts)


def _check_duplicate_paragraphs(
    file_label: str,
    tokens: list[Token],
    body_start_line: int,
    min_chars: int,
    seen_paragraphs: dict[str, tuple[str, int]],
    findings: list[Finding],
) -> None:
    for idx, token in enumerate(tokens):
        if token.type != "paragraph_open":
            continue
        if idx + 1 >= len(tokens) or tokens[idx + 1].type != "inline":
            continue
        raw_text = _extract_inline_text(tokens[idx + 1])
        normalized = WHITESPACE_RE.sub(" ", raw_text).strip().casefold()
        if len(normalized) < min_chars:
            continue
        line_no = body_start_line + (token.map[0] if token.map else 0) + 1
        previous = seen_paragraphs.get(normalized)
        if previous is None:
            seen_paragraphs[normalized] = (file_label, line_no)
            continue
        prev_file, prev_line = previous
        location = f"line {prev_line}" if prev_file == file_label else f"{prev_file}:{prev_line}"
        findings.append(
            Finding(
                file=file_label,
                line=line_no,
                rule="duplicate-paragraph",
                severity="warning",
                message=f"Duplicate paragraph (first seen at {location}).",
            )
        )


def lint_paths(
    paths: Sequence[Path],
    config: LintConfig | None = None,
) -> LintReport:
    cfg = config or LintConfig()
    files = discover_files(paths)
    report = LintReport()
    md = MarkdownIt("commonmark")
    seen_paragraphs: dict[str, tuple[str, int]] = {}

    for file_path in files:
        file_label = file_path.as_posix()
        report.files.append(file_label)
        file_findings: list[Finding] = []

        try:
            raw_bytes = file_path.read_bytes()
        except OSError as exc:
            report.findings.append(
                Finding(
                    file=file_label,
                    line=1,
                    rule="file-read-error",
                    severity="error",
                    message=f"Unable to read file: {exc}",
                )
            )
            continue

        byte_size = len(raw_bytes)
        if cfg.max_bytes > 0 and byte_size > cfg.max_bytes:
            file_findings.append(
                Finding(
                    file=file_label,
                    line=1,
                    rule="file-too-large",
                    severity="warning",
                    message=(
                        f"File size {byte_size} bytes exceeds limit of "
                        f"{cfg.max_bytes} bytes."
                    ),
                )
            )

        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            file_findings.append(
                Finding(
                    file=file_label,
                    line=1,
                    rule="file-read-error",
                    severity="error",
                    message=f"File is not valid UTF-8: {exc}",
                )
            )
            report.findings.extend(file_findings)
            continue

        line_count = len(text.splitlines())
        if cfg.max_lines > 0 and line_count > cfg.max_lines:
            file_findings.append(
                Finding(
                    file=file_label,
                    line=1,
                    rule="file-too-many-lines",
                    severity="warning",
                    message=(
                        f"File has {line_count} lines, exceeding limit of "
                        f"{cfg.max_lines} lines."
                    ),
                )
            )

        yaml_text, body, body_start_line, unclosed = _split_frontmatter(text)
        if file_path.name == "SKILL.md":
            _validate_skill_frontmatter(file_label, yaml_text, unclosed, file_findings)
            if unclosed:
                body = ""
                body_start_line = 0
        elif yaml_text is not None:
            try:
                parsed_meta = yaml.safe_load(yaml_text)
            except yaml.YAMLError:
                parsed_meta = None
            if not isinstance(parsed_meta, dict):
                body = text
                body_start_line = 0

        tokens = md.parse(body)
        _check_links(file_path, file_label, tokens, body_start_line, file_findings)
        _check_duplicate_paragraphs(
            file_label,
            tokens,
            body_start_line,
            cfg.min_duplicate_chars,
            seen_paragraphs,
            file_findings,
        )

        file_findings.sort(key=lambda item: (item.line, item.rule, item.message))
        report.findings.extend(file_findings)

    return report
