# agent-rules-linter

[简体中文](README.md) | [English](README.en.md)

[![CI](https://github.com/Zhangs-11/agent-rules-linter/actions/workflows/ci.yml/badge.svg)](https://github.com/Zhangs-11/agent-rules-linter/actions/workflows/ci.yml)

面向 `AGENTS.md`、`CLAUDE.md` 与 `SKILL.md` 的 Python 静态检查命令行工具，基于 `markdown-it-py`（CommonMark AST）与 `PyYAML` 构建，适用于本地预检与 CI 门禁。

## 功能特性

- **相对链接校验**：通过 Markdown AST 解析链接与图片（忽略代码块与行内代码），校验相对路径目标是否存在。
- **重复段落检测**：对段落文本归一化后进行文件内与跨文件去重检查，避免指令膨胀与冲突。
- **文件大小与行数检查**：检查字节数与行数上限，防止提示词文件过大占用上下文。
- **SKILL.md YAML 元数据校验**：使用 `PyYAML` 安全解析 frontmatter，校验 `name`、`description` 等字段格式与类型。
- **CI 友好输出**：支持纯文本与结构化 JSON 输出，并提供标准化退出码与严格模式。

## 安装

需要 Python 3.10+：

```bash
pip install .
```

开发与测试安装：

```bash
pip install -e ".[dev]"
pytest
```

## 命令行用法

```bash
# 检查当前目录（递归查找 AGENTS.md / CLAUDE.md / SKILL.md）
agent-rules-linter

# 指定文件或目录
agent-rules-linter AGENTS.md skills/

# 输出 JSON（适合 CI 与脚本解析）
agent-rules-linter --format json .

# 严格模式：任何 warning 也视为失败（等价于 --fail-on warning）
agent-rules-linter --strict --max-bytes 12288 --max-lines 250 .
```

### 常用参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `paths` | `.` | 待检查的文件或目录列表 |
| `--format` | `text` | 输出格式：`text` 或 `json` |
| `--fail-on` | `error` | 触发非零退出码的最低级别：`error` 或 `warning` |
| `--strict` | 关闭 | 等价于 `--fail-on warning` |
| `--max-bytes` | `16384` | 最大字节数，`0` 表示关闭 |
| `--max-lines` | `300` | 最大行数，`0` 表示关闭 |
| `--min-dup-chars` | `40` | 参与重复段落检测的最小归一化字符数 |
| `--version` | - | 输出版本号 |

## 检查规则

| 规则 ID | 级别 | 说明 |
| --- | --- | --- |
| `file-read-error` | `error` | 文件无法读取或不是合法 UTF-8 |
| `broken-relative-link` | `error` | 相对链接或图片目标不存在 |
| `skill-frontmatter-missing` | `error` | `SKILL.md` 缺少 `---` 包裹的 YAML frontmatter |
| `skill-frontmatter-invalid` | `error` | `SKILL.md` frontmatter 未闭合、YAML 语法错误或非映射对象 |
| `skill-metadata-invalid` | `error` | `name` / `description` 缺失或非法，或可选字段类型错误 |
| `skill-metadata-warning` | `warning` | `description` 超 1024 字符或 `compatibility` 超 500 字符 |
| `duplicate-paragraph` | `warning` | 文件内或跨文件出现重复段落 |
| `file-too-large` | `warning` | 文件字节数超出 `--max-bytes` |
| `file-too-many-lines` | `warning` | 文件行数超出 `--max-lines` |

## 退出码

- `0`：检查通过（未命中达到 `--fail-on` 级别的告警）
- `1`：检查未通过（存在达到或高于 `--fail-on` 级别的问题）
- `2`：参数错误或指定路径不存在

## JSON 输出结构

```json
{
  "version": "0.1.0",
  "passed": false,
  "fail_on": "error",
  "summary": {
    "files_checked": 1,
    "errors": 1,
    "warnings": 0,
    "total_findings": 1
  },
  "files": ["AGENTS.md"],
  "findings": [
    {
      "file": "AGENTS.md",
      "line": 4,
      "rule": "broken-relative-link",
      "severity": "error",
      "message": "Broken relative link target: docs/missing.md"
    }
  ]
}
```

## 限制说明

- 仅校验相对文件路径，不发起网络请求校验外部 URL，也不校验页内 `#anchor` 锚点。
- 不解析原生 HTML 标签（如 `<a href="...">`）或以 `/` 开头的根相对路径。
- 重复段落基于文本归一化精确匹配，不做语义相似度计算。
- 目录扫描自动跳过常见构建与依赖目录（如 `.git`、`.venv`、`node_modules`、`dist`、`build`）。

## English Summary

### Overview

`agent-rules-linter` is a lightweight Python static analysis CLI for `AGENTS.md`, `CLAUDE.md`, and `SKILL.md` files. Powered by `markdown-it-py` and `PyYAML`, it validates relative links, detects intra-file and cross-file duplicate paragraphs, enforces file size and line-count limits, validates `SKILL.md` YAML frontmatter metadata, and provides CI-friendly exit codes (`0`, `1`, `2`) and JSON output.

### Usage

```bash
pip install .
agent-rules-linter .
agent-rules-linter --format json --strict AGENTS.md skills/
```

Exit codes: `0` on pass, `1` when findings meet `--fail-on` (`error` by default, or `warning` with `--strict`), and `2` on invalid CLI arguments or missing paths.

### Limitations

- Validates relative file paths only; external URLs, root-relative `/paths`, raw HTML links, and intra-file `#anchors` are not checked.
- Duplicate paragraph detection uses exact normalized text matching rather than semantic similarity.
- Directory discovery skips standard VCS, virtual environment, and build directories (`.git`, `.venv`, `node_modules`, `dist`, `build`, etc.).
