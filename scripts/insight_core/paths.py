"""路径安全的唯一实现：符号链接检查、原子写入、相对路径校验。

所有产物写入都经过这里，避免各脚本重复实现并被符号链接绕过。
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath


def find_symlink_component(path: str | Path) -> Path | None:
    """返回词法路径中第一个符号链接/junction；没有则返回 None。"""
    candidate = Path(path).expanduser().absolute()
    current = Path(candidate.anchor)
    for part in candidate.parts[1:]:
        current = current / part
        # macOS exposes system temp/var paths through these conventional aliases.
        if sys.platform == "darwin" and str(current) in {"/tmp", "/var"}:
            continue
        is_junction = getattr(current, "is_junction", lambda: False)()
        if current.is_symlink() or is_junction:
            return current
    return None


def assert_no_symlink(path: str | Path) -> None:
    """路径任一层是符号链接就拒绝写入。"""
    linked = find_symlink_component(path)
    if linked:
        raise RuntimeError(f"拒绝沿符号链接目录写入：{linked}")


def write_text_new(path: str | Path, text: str) -> Path:
    """原子创建 UTF-8 文本文件：不跟随链接、不覆盖已有文件。"""
    target = Path(path).expanduser().absolute()
    linked = find_symlink_component(target)
    if linked:
        raise ValueError(f"output path contains a symlink component: {linked}")
    target.parent.mkdir(parents=True, exist_ok=True)
    linked = find_symlink_component(target)
    if linked:
        raise ValueError(f"output path contains a symlink component: {linked}")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=target.parent,
            prefix=".report-", suffix=".tmp", delete=False
        ) as stream:
            temp_path = Path(stream.name)
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        linked = find_symlink_component(target)
        if linked:
            raise ValueError(f"output path contains a symlink component: {linked}")
        # Atomic hard-link creation fails if another file already occupies target.
        os.link(temp_path, target)
        temp_path.unlink()
        temp_path = None
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()
    return target


def is_safe_relative(value: object) -> bool:
    """是否为不含盘符、不以 / 开头、不含 .. 的相对路径。"""
    if not isinstance(value, str) or not value or value.startswith(("/", "\\")):
        return False
    if re.match(r"^[A-Za-z]:", value):
        return False
    path = PurePosixPath(value.replace("\\", "/"))
    return not path.is_absolute() and ".." not in path.parts
