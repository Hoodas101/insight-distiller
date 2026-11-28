"""Markdown 结构解析的唯一实现：frontmatter、分节、表格、附录。

报告机检、Skill 机检、报告升维三处都依赖同一套解析，避免各自写正则。
"""
from __future__ import annotations

import re


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """拆出 YAML frontmatter 的顶层标量字段；无 frontmatter 时返回 ({}, 原文)。"""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not match:
        return {}, text
    data: dict[str, str] = {}
    key = None
    for line in match.group(1).split("\n"):
        key_match = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if key_match and not line.startswith(" "):
            key = key_match.group(1)
            value = key_match.group(2).strip()
            data[key] = "" if value in ("|", ">", "|-", ">-") else value.strip("\"'")
        elif key and line.startswith(" "):
            data[key] = (data[key] + " " + line.strip()).strip()
    return data, text[match.end():]


def sections(body: str, level: int = 2) -> list[tuple[str, str]]:
    """按指定级别标题切段，返回 [(标题, 正文)]；代码块里的 # 不算标题。"""
    out: list[tuple[str, str]] = []
    title = None
    buf: list[str] = []
    fence = False
    mark = "#" * level + " "
    for line in body.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith(mark):
            if title is not None:
                out.append((title, "\n".join(buf)))
            title, buf = line[len(mark):].strip(), []
        else:
            buf.append(line)
    if title is not None:
        out.append((title, "\n".join(buf)))
    return out


def find_section(secs: list[tuple[str, str]], pattern: str) -> tuple[str | None, str | None]:
    """按标题正则找第一个匹配的节。"""
    rx = re.compile(pattern, re.IGNORECASE)
    for title, text in secs:
        if rx.search(title):
            return title, text
    return None, None


def table_rows(text: str) -> list[list[str]]:
    """取所有表格数据行（跳过表头分隔行）；单元格已去空白。"""
    rows: list[list[str]] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not "".join(cells).strip(" -:|"):
            continue
        rows.append(cells)
    return rows


def split_appendix(text: str, pattern: str = r"^##\s*附录\s*A") -> tuple[str, str]:
    """把正文与附录 A 分开；无附录时附录为空串。"""
    match = re.search(pattern, text, re.M)
    if not match:
        return text, ""
    return text[:match.start()], text[match.start():]


def numbered_section(text: str, name_pattern: str) -> str:
    """取「## 一、<名称>」这类中文数字节的正文；找不到返回空串。"""
    match = re.search(
        r"^##\s*[一二三四五六七八九十]+、\s*(?:" + name_pattern + r")[^\n]*\n", text, re.M
    )
    if not match:
        return ""
    rest = text[match.end():]
    nxt = re.search(r"^##\s+", rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def has_numbered_section(text: str, name_pattern: str) -> bool:
    return bool(re.search(
        r"^##\s*[一二三四五六七八九十]+、\s*(?:" + name_pattern + r")", text, re.M
    ))
