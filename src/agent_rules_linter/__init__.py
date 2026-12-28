# 公开接口与版本信息

from .linter import (
    Finding,
    LintConfig,
    LintReport,
    TARGET_FILENAMES,
    discover_files,
    lint_paths,
)

__version__ = "0.1.0"

__all__ = [
    "Finding",
    "LintConfig",
    "LintReport",
    "TARGET_FILENAMES",
    "__version__",
    "discover_files",
    "lint_paths",
]
