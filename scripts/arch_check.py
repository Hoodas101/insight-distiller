#!/usr/bin/env python3
"""检查架构约束是否被破坏；只做结构检查，不判断业务正确性。

约束来源：docs/architecture.md。CI 与单元测试都调用本脚本，避免两套规则。
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CORE = SCRIPTS / "insight_core"
LEGACY_MODULES = {"path_safety", "source_utils"}
CORE_MIN_IMPORTERS = 2


def _imports(path: Path) -> list[str]:
    """脚本导入的模块全名（相对导入只保留模块名）。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.append(node.module)
    return names


def _is_third_party(name: str) -> bool:
    """通过安装路径判断是否依赖第三方包；技能必须保持纯标准库。"""
    if name in sys.builtin_module_names:
        return False
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, ValueError):
        return False
    origin = getattr(spec, "origin", None) or ""
    return "site-packages" in origin or "dist-packages" in origin


def _cli_names() -> set[str]:
    return {path.stem for path in SCRIPTS.glob("*.py")}


def _check_imports(errors: list[str]) -> None:
    cli_names = _cli_names()
    for path in sorted(SCRIPTS.glob("*.py")):
        for full in _imports(path):
            name = full.split(".")[0]
            if name in cli_names and name != path.stem:
                errors.append(f"{path.name}: 禁止 CLI 互相 import（发现 {name}）")
            if name in LEGACY_MODULES:
                errors.append(f"{path.name}: 引用了已删除的旧模块 {name}")
            if name != "insight_core" and name not in cli_names and _is_third_party(name):
                errors.append(f"{path.name}: 引入第三方依赖 {name}（技能只允许标准库）")
    for path in sorted(CORE.glob("*.py")):
        for full in _imports(path):
            name = full.split(".")[0]
            if name and name != "insight_core" and (name in cli_names or name in LEGACY_MODULES):
                errors.append(f"insight_core/{path.name}: 内核不得反向依赖 CLI（发现 {name}）")


def _check_core_reuse(errors: list[str]) -> None:
    importers: dict[str, int] = {}
    core_modules = {p.stem for p in CORE.glob("*.py") if p.name != "__init__.py"}
    files = list(SCRIPTS.glob("*.py")) + [p for p in CORE.glob("*.py") if p.name != "__init__.py"]
    for path in files:
        for full in set(_imports(path)):
            if full.startswith("insight_core."):
                target = full.split(".")[1]
            elif path.parent == CORE and full in core_modules:
                target = full
            else:
                continue
            if target == path.stem:
                continue
            importers[target] = importers.get(target, 0) + 1
    for path in sorted(CORE.glob("*.py")):
        module = path.stem
        if module == "__init__":
            continue
        if importers.get(module, 0) < CORE_MIN_IMPORTERS:
            errors.append(
                f"insight_core/{path.name}: 只有 {importers.get(module, 0)} 个调用方，"
                f"少于 {CORE_MIN_IMPORTERS} 个就应内联而不是抽成模块"
            )


def _check_cli_contract(errors: list[str]) -> None:
    for path in sorted(SCRIPTS.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "def main(" not in text or not re.search(r"if __name__\s*==\s*['\"]__main__['\"]", text):
            errors.append(f"{path.name}: CLI 必须提供 main() 与 __main__ 入口")
        if re.search(r"^class\s+(CheckReport|Report)\b", text, re.M):
            errors.append(f"{path.name}: 检查结果模型只能在 insight_core/checks.py 定义")


def _local_links(text: str) -> list[str]:
    links = []
    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
        target = target.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        links.append(target)
    return links


def _check_docs(errors: list[str]) -> None:
    for name in ("README.md", "SKILL.md"):
        path = ROOT / name
        for target in _local_links(path.read_text(encoding="utf-8")):
            if not (ROOT / target).exists():
                errors.append(f"{name}: 链接指向不存在的文件 {target}")
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for ref in sorted((ROOT / "references").glob("*.md")):
        if ref.name not in skill:
            others = [
                p for p in (ROOT / "references").glob("*.md")
                if p != ref and ref.name in p.read_text(encoding="utf-8")
            ]
            if not others:
                errors.append(f"references/{ref.name}: 未被 SKILL.md 或其它文档引用（疑似死实体）")
    for cli in sorted(SCRIPTS.glob("*.py")):
        if cli.name not in skill:
            errors.append(f"{cli.name}: 未在 SKILL.md 中登记，调用方会找不到它")


def check() -> list[str]:
    errors: list[str] = []
    _check_imports(errors)
    _check_core_reuse(errors)
    _check_cli_contract(errors)
    _check_docs(errors)
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true", help="只返回退出码")
    args = parser.parse_args(argv)
    errors = check()
    if errors:
        print(f"✗ 架构约束未通过（{len(errors)} 项）：")
        for error in errors:
            print("  - " + error)
        return 1
    if not args.quiet:
        print(f"✓ 架构约束全部通过（{len(list(SCRIPTS.glob('*.py')))} 个 CLI、"
              f"{len(list(CORE.glob('*.py'))) - 1} 个内核模块）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
