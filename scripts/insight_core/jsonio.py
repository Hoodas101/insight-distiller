"""JSON / JSONL 读取的唯一实现。

错误信息只描述读取与解析失败，不代表内容真实或已核验。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_json(path: str | Path, label: str, errors: list[str]) -> Any | None:
    """读 UTF-8 JSON；失败时记录一条错误并返回 None。"""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: cannot read valid UTF-8 JSON ({type(exc).__name__})")
        return None


def read_jsonl(path: str | Path, label: str,
               errors: list[str]) -> list[tuple[int, dict]] | None:
    """逐行读 JSONL，返回 [(行号, 对象)]；坏行记错误后跳过。

    文件整体不可读时返回 None，由调用方决定是否终止。
    """
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        errors.append(f"{label}: cannot read UTF-8 file ({type(exc).__name__})")
        return None
    rows: list[tuple[int, dict]] = []
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{label} {lineno}: invalid JSON: {exc.msg}")
            continue
        if not isinstance(row, dict):
            errors.append(f"{label} {lineno}: row must be an object")
            continue
        rows.append((lineno, row))
    return rows
