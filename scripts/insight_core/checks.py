"""检查结果的唯一实现：标记、汇总、退出码、错误清单。

所有 CLI 都通过 CheckReport 汇报结果，避免各脚本各写一套 ✓/!/✗ 逻辑。
"""
from __future__ import annotations

import json
import sys

OK, WARN, BAD = "✓", "!", "✗"
_LEVEL = {OK: "ok", WARN: "warn", BAD: "bad"}


def ensure_utf8_console() -> None:
    """把 stdout/stderr 切到 UTF-8；Windows 的 GBK 控制台打不出 ✓ 和中文。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


class CheckReport:
    """收集检查项并按统一格式输出；退出码由汇总规则唯一决定。"""

    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str, str]] = []

    def add(self, mark: str, name: str, message: str, fix: str = "") -> None:
        self.rows.append((mark, name, message, fix))

    def exit_code(self, *, strict: bool = False) -> int:
        bad = sum(1 for row in self.rows if row[0] == BAD)
        warn = sum(1 for row in self.rows if row[0] == WARN)
        return 1 if bad or (strict and warn) else 0

    def to_dict(self, *, target: str = "", strict: bool = False) -> dict:
        bad = sum(1 for row in self.rows if row[0] == BAD)
        warn = sum(1 for row in self.rows if row[0] == WARN)
        ok = sum(1 for row in self.rows if row[0] == OK)
        rc = 1 if bad or (strict and warn) else 0
        return {
            "target": target,
            "strict": strict,
            "passed": rc == 0,
            "exit_code": rc,
            "counts": {"ok": ok, "warn": warn, "bad": bad},
            "checks": [
                {
                    "mark": mark,
                    "level": _LEVEL.get(mark, "unknown"),
                    "name": name,
                    "message": message,
                    "fix": fix,
                }
                for mark, name, message, fix in self.rows
            ],
        }

    def dump_json(self, *, target: str = "", strict: bool = False) -> int:
        payload = self.to_dict(target=target, strict=strict)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return payload["exit_code"]

    def dump(self, *, strict: bool = False, bad_msg: str | None = None,
             warn_msg: str | None = None, ok_msg: str | None = None) -> int:
        for mark, name, message, fix in self.rows:
            print(f"  {mark} {name}：{message}")
            if fix and mark != OK:
                print(f"      → {fix}")
        bad = sum(1 for row in self.rows if row[0] == BAD)
        warn = sum(1 for row in self.rows if row[0] == WARN)
        print("-" * 56)
        if bad:
            print(bad_msg or f"{bad} 项必须修（✗），{warn} 项提醒（!）。纪律未过；修完再跑。")
        elif warn:
            print(warn_msg or f"纪律通过，{warn} 项提醒。静态检查不证明事实真实或洞见有效。")
        else:
            print(ok_msg or "纪律全过。静态检查不证明事实真实、洞见有效或真人质量，需另行验证。")
        return 1 if bad or (strict and warn) else 0


def print_failures(title: str, errors: list[str], note: str = "") -> int:
    """结构校验器的统一失败输出；返回码固定为 1。"""
    print(title)
    for error in errors:
        print("  - " + error)
    if note:
        print(note)
    return 1
