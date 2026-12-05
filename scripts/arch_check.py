#!/usr/bin/env python3
"""检查架构约束是否被破坏；只做结构检查，不判断业务正确性。

约束来源：docs/architecture.md。CI 与单元测试都调用本脚本，避免两套规则。
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
from functools import lru_cache
import re
import sys
from pathlib import Path

from insight_core.checks import ensure_utf8_console

ensure_utf8_console()

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CORE = SCRIPTS / "insight_core"
LEGACY_MODULES = {"path_safety", "source_utils"}
CORE_MIN_IMPORTERS = 2


def _core_paths() -> list[Path]:
    """内核全部 Python 文件，含子包。"""
    return sorted(CORE.rglob("*.py"))


def _module_name(path: Path) -> str:
    """文件对应的完整模块名；`__init__.py` 归到包名。"""
    parts = list(path.relative_to(SCRIPTS).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _package_of(path: Path) -> str:
    return _module_name(path) if path.name == "__init__.py" else _module_name(path).rsplit(".", 1)[0]


@lru_cache(maxsize=None)
def _imports(path: Path) -> tuple[str, ...]:
    """文件导入的模块全名，相对导入解析成绝对名。

    结果缓存：`_check_imports` 与 `_check_core_reuse` 会对同一批文件各扫一遍，
    不缓存就要把 42 个文件解析两次（实测占整体耗时的一半以上）。
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    package = _package_of(path).split(".")
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)]
                suffix = f".{node.module}" if node.module else ""
                names.append(".".join(base) + suffix)
            elif node.module:
                names.append(node.module)
    return tuple(names)


@lru_cache(maxsize=None)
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
    for path in _core_paths():
        for full in _imports(path):
            name = full.split(".")[0]
            if name and name != "insight_core" and (name in cli_names or name in LEGACY_MODULES):
                errors.append(f"{_short(path)}: 内核不得反向依赖 CLI（发现 {name}）")
            if name != "insight_core" and _is_third_party(name):
                errors.append(f"{_short(path)}: 引入第三方依赖 {name}（技能只允许标准库）")


def _short(path: Path) -> str:
    return path.relative_to(SCRIPTS).as_posix()


def _check_core_reuse(errors: list[str]) -> None:
    """顶层内核模块要 ≥2 个调用方；子包内部模块至少有一个同包调用方且不对外暴露。"""
    core_paths = _core_paths()
    top_level = {p.stem for p in core_paths if p.parent == CORE and p.name != "__init__.py"}
    importers: dict[str, set[Path]] = {}
    for path in list(SCRIPTS.glob("*.py")) + core_paths:
        for full in set(_imports(path)):
            if full.startswith("insight_core."):
                target = full
            elif path.parent == CORE and full in top_level:
                target = full
            else:
                continue
            if target == _module_name(path):
                continue
            importers.setdefault(target, set()).add(path)

    for path in core_paths:
        if path.name == "__init__.py":
            continue
        callers = importers.get(_module_name(path), set())
        if path.parent == CORE:
            if len(callers) < CORE_MIN_IMPORTERS:
                errors.append(
                    f"{_short(path)}: 只有 {len(callers)} 个调用方，"
                    f"少于 {CORE_MIN_IMPORTERS} 个就应内联而不是抽成模块"
                )
            continue
        package_dir = path.parent
        inside = {p for p in callers if package_dir in p.parents}
        outside = callers - inside
        if outside:
            errors.append(
                f"{_short(path)}: 子包内部模块只能被同包导入，对外只暴露包入口"
                f"（发现 {', '.join(sorted(_short(p) for p in outside))}）"
            )
        if not inside:
            errors.append(f"{_short(path)}: 没有同包调用方，疑似死实体")


def _check_cli_contract(errors: list[str]) -> None:
    for path in sorted(SCRIPTS.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "def main(" not in text or not re.search(r"if __name__\s*==\s*['\"]__main__['\"]", text):
            errors.append(f"{path.name}: CLI 必须提供 main() 与 __main__ 入口")
        if re.search(r"^class\s+(CheckReport|Report)\b", text, re.M):
            errors.append(f"{path.name}: 检查结果模型只能在 insight_core/checks.py 定义")
        if "ensure_utf8_console()" not in text:
            errors.append(f"{path.name}: CLI 必须调用 ensure_utf8_console()，否则 Windows 控制台打不出 ✓ 与中文")


def _local_links(text: str) -> list[str]:
    links = []
    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
        target = target.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        links.append(target)
    return links


def _declared_versions(text: str) -> dict[str, str]:
    """frontmatter 里所有 `version` 声明，键为缩进层级。

    技能库台账只读顶层那个（`fm.get("version")`），平台卡片读 `metadata.version`。
    少写顶层那处，台账里版本就是空字符串——看着装了 0.1.3，盘点却查不到版本。
    """
    if not text.startswith("---"):
        return {}
    head = text.split("\n---", 1)[0].splitlines()[1:]
    found = {}
    for line in head:
        m = re.match(r"^(\s*)version:\s*[\"']?([0-9][0-9.]*)", line)
        if m:
            found[f"indent{len(m.group(1))}"] = m.group(2)
    return found


def _check_docs(errors: list[str]) -> None:
    for name in ("README.md", "SKILL.md"):
        path = ROOT / name
        for target in _local_links(path.read_text(encoding="utf-8")):
            if not (ROOT / target).exists():
                errors.append(f"{name}: 链接指向不存在的文件 {target}")
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    versions = _declared_versions(skill)
    if len(versions) != 2 or len(set(versions.values())) != 1:
        errors.append(
            f"SKILL.md: 版本号要在 frontmatter 顶层与 metadata 各写一处且相同，实际 {versions or '缺失'}"
        )
    else:
        current = next(iter(versions.values()))
        for name in ("README.md", "README.en.md"):
            if f"v{current}" not in (ROOT / name).read_text(encoding="utf-8"):
                errors.append(f"{name}: 未标注当前版本 v{current}")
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
        modules = [p for p in _core_paths() if p.name != "__init__.py"]
        packages = {p.parent for p in modules if p.parent != CORE}
        print(f"✓ 架构约束全部通过（{len(list(SCRIPTS.glob('*.py')))} 个 CLI、"
              f"{len(modules)} 个内核模块、其中 {len(packages)} 个子包）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
