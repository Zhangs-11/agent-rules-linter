# agent-rules-linter

[简体中文](README.md) | [English](README.en.md)

[![CI](https://github.com/Zhangs-11/agent-rules-linter/actions/workflows/ci.yml/badge.svg)](https://github.com/Zhangs-11/agent-rules-linter/actions/workflows/ci.yml)

Static analysis CLI for `AGENTS.md`, `CLAUDE.md`, and `SKILL.md` files, built on `markdown-it-py` (CommonMark AST) and `PyYAML` for local preflight checks and CI gates.

## Features

- **Relative link verification**: Parses Markdown AST links & images (ignoring fenced/inline code) to verify target files exist.
- **Duplicate paragraph detection**: Catches intra-file and cross-file normalized duplicates to prevent prompt bloat and conflicting rules.
- **Byte & line budget checks**: Flags oversized instruction files before they waste context budget.
- **`SKILL.md` YAML frontmatter validation**: Validates `name`, `description`, and optional metadata fields with safe YAML parsing.
- **CI-friendly output**: Text & structured JSON output with deterministic exit codes (`0` pass, `1` findings, `2` usage error).

## Installation & Usage

Requires Python 3.10+:

```bash
pip install .

# Recursively check AGENTS.md / CLAUDE.md / SKILL.md
agent-rules-linter .

# Strict CI mode with JSON output
agent-rules-linter --format json --strict --max-bytes 12288 --max-lines 250 .
```

## Development & Tests

```bash
pip install -e ".[dev]"
pytest -v
```

## Limitations

- Checks relative file paths only; external URLs, root-relative `/paths`, raw HTML tags, and intra-file `#anchors` are not validated.
- Duplicate detection uses normalized exact text matching rather than semantic embeddings.
- Directory discovery skips standard VCS, virtual environment, and build folders (`.git`, `.venv`, `node_modules`, `dist`, `build`).
