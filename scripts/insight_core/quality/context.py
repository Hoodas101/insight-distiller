"""机检的上下文：目录、正文、frontmatter 与分节。

只负责「读」与解析。判定规则放在各自模块，避免上下文和规则互相牵制；
拿不到文件时返回 None，由调用方决定是阻断还是跳过。
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from insight_core.markdown import sections, split_frontmatter


@dataclass(frozen=True)
class Doc:
    """一个 Skill 目录的可检查视图。"""

    root: Path
    text: str
    frontmatter: dict
    body: str
    sections: list


def load(root: Path) -> Doc:
    """读并解析 SKILL.md；调用方负责先确认文件存在。"""
    root = Path(root)
    text = (root / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    frontmatter, body = split_frontmatter(text)
    return Doc(
        root=root,
        text=text,
        frontmatter=frontmatter,
        body=body,
        sections=sections(body, 2),
    )


def reference(doc: Doc, name: str) -> Path:
    """references/ 下某个文件的路径，不保证存在。"""
    return doc.root / "references" / name


def read_reference(doc: Doc, name: str, *, regular: bool = False) -> str | None:
    """读 references/ 下的文本；不存在返回 None。

    regular=True 时要求是普通文件（不把同名目录当内容读）。
    """
    path = reference(doc, name)
    if not (path.is_file() if regular else path.exists()):
        return None
    return path.read_text(encoding="utf-8", errors="replace")
