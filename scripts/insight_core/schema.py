"""结构校验原语：日期、字段集合、ID 列表、字符串数组。

三个清单校验器共用同一套语义，避免同名字段在不同脚本里判定不一致。
"""
from __future__ import annotations

import re
from datetime import date

_DATE_FORMATS = {
    "YYYY": (r"\d{4}", "-01-01"),
    "YYYY-MM": (r"\d{4}-\d{2}", "-01"),
    "YYYY-MM-DD": (r"\d{4}-\d{2}-\d{2}", ""),
}


def is_iso_date(value: object, fmt: str = "YYYY-MM-DD") -> bool:
    """是否为该格式的真实日历日期（拒绝 2026-02-30 这类伪日期）。"""
    if not isinstance(value, str):
        return False
    pattern, suffix = _DATE_FORMATS[fmt]
    if not re.fullmatch(pattern, value):
        return False
    try:
        return date.fromisoformat(value + suffix).isoformat() == value + suffix
    except ValueError:
        return False


def is_published_at(value: object) -> bool:
    """出版时间允许 unknown 或 YYYY / YYYY-MM / YYYY-MM-DD。"""
    if value == "unknown":
        return True
    return any(is_iso_date(value, fmt) for fmt in _DATE_FORMATS)


def require_fields(value: object, required: set[str], prefix: str, errors: list[str]) -> bool:
    """校验必填字段是否存在（不拒绝额外字段）；字段齐全返回 True。"""
    if not isinstance(value, dict):
        errors.append(prefix + " must be an object")
        return False
    missing = sorted(required - value.keys())
    if missing:
        errors.append(prefix + " missing: " + ", ".join(missing))
        return False
    return True


def check_fields(value: object, required: set[str], allowed: set[str],
                 prefix: str, errors: list[str]) -> None:
    """校验对象必填字段与未知字段；字段命名漂移在这里统一拦住。"""
    if not isinstance(value, dict):
        errors.append(prefix + " must be an object")
        return
    require_fields(value, required, prefix, errors)
    extra = sorted(value.keys() - allowed)
    if extra:
        errors.append(prefix + " has unsupported fields: " + ", ".join(extra))


def string_array(value: object, prefix: str, errors: list[str], *, nonempty: bool = False) -> bool:
    """校验非空字符串数组；返回是否合法。"""
    if not isinstance(value, list) or (nonempty and not value) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        errors.append(prefix + (" must be a non-empty" if nonempty else " must be a")
                      + " array of non-empty strings")
        return False
    return True


def unique_ids(value: object, pattern: re.Pattern[str], prefix: str,
               errors: list[str]) -> list[str]:
    """校验 ID 数组：格式正确且不重复；返回合法且去重后的 ID。"""
    if not isinstance(value, list):
        errors.append(prefix + " must be an array")
        return []
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str) or not pattern.fullmatch(item):
            errors.append(prefix + " contains an invalid ID")
        elif item in seen:
            errors.append(prefix + f" contains duplicate ID {item}")
        else:
            seen.add(item)
            result.append(item)
    return result
