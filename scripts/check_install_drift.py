#!/usr/bin/env python3
"""比对仓库与已安装目录，找出「改了没装」的漂移。

用法:
    python3 check_install_drift.py [--repo <仓库根>] [--target <安装目录>]
    python3 check_install_drift.py --print-excludes

- 退出码 0：一致；1：有漂移；2：目标目录不存在或无法读取。
- `--print-excludes` 输出的模式就是 `make install` 用的排除表，两边共用一份，
  避免「装了什么」与「查了什么」各写一套。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

from insight_core.checks import ensure_utf8_console

ensure_utf8_console()

# 单一来源：make install 通过 --print-excludes 读取，不另写一份
SHIPPED_EXCLUDE = (
    ".git/",
    "tests/",
    "docs/",
    ".github/",
    "__pycache__/",
    "*.pyc",
    ".DS_Store",
)

DEFAULT_TARGET = Path.home() / ".cc-switch" / "skills" / "insight-distiller"


def _excluded(rel: str, *, is_dir: bool = False) -> bool:
    """按目录前缀与文件名后缀判定；模式少且固定，不引入 fnmatch 的复杂度。"""
    parts = rel.strip("/").split("/")
    if "__pycache__" in parts:
        return True
    prefixes = [p for p in SHIPPED_EXCLUDE if p.endswith("/")]
    if is_dir:
        return any((rel.strip("/") + "/").startswith(p) for p in prefixes)
    return (parts[-1].endswith(".pyc") or parts[-1] == ".DS_Store"
            or any(rel.startswith(p) for p in prefixes))


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree(root: Path) -> dict[str, str]:
    """相对路径 → 内容哈希；跳过不随包分发的文件。"""
    files: dict[str, str] = {}
    for current, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not _excluded(
            (Path(current) / d).relative_to(root).as_posix(), is_dir=True)]
        for name in names:
            path = Path(current) / name
            rel = path.relative_to(root).as_posix()
            if _excluded(rel) or path.is_symlink():
                continue
            try:
                files[rel] = _digest(path)
            except OSError:
                files[rel] = "unreadable"
    return files


def compare(repo: Path, target: Path) -> list[str]:
    """返回漂移描述；空列表表示一致。"""
    source = _tree(repo)
    installed = _tree(target)
    drift = [f"未安装：{rel}" for rel in sorted(set(source) - set(installed))]
    drift += [f"多余：{rel}" for rel in sorted(set(installed) - set(source))]
    drift += [f"内容不同：{rel}" for rel in sorted(set(source) & set(installed))
              if source[rel] != installed[rel]]
    return drift


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="比对仓库与已安装目录，找出「改了没装」的漂移。")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1], help="仓库根目录")
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET, help="已安装的 Skill 目录")
    parser.add_argument("--print-excludes", action="store_true", help="只输出安装排除模式（供 make install 使用）")
    args = parser.parse_args(argv)

    if args.print_excludes:
        print("\n".join(SHIPPED_EXCLUDE))
        return 0

    repo, target = args.repo.expanduser(), args.target.expanduser()
    if not (repo / "SKILL.md").is_file():
        print(f"✗ {repo} 不像知微仓库根目录（缺 SKILL.md）")
        return 2
    if not target.is_dir():
        print(f"✗ 没有安装目录 {target}；先运行 make install")
        return 2

    drift = compare(repo, target)
    if drift:
        print(f"✗ 仓库与安装目录不一致（{len(drift)} 处）：")
        for item in drift[:20]:
            print("  - " + item)
        if len(drift) > 20:
            print(f"  …另有 {len(drift) - 20} 处")
        print("修复：make install")
        return 1
    print(f"✓ 仓库与 {target} 一致（{len(_tree(repo))} 个文件）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
