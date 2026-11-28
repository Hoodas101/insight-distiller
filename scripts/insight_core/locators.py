"""定位符判定的唯一实现：报告机检与研究摘要共用。

只判断「有没有可定位线索」，不判断来源真实、独立或是否支撑主张。
"""
from __future__ import annotations

import re

from .urls import is_public_http_url

PLACEHOLDER = re.compile(r"\[待填|【待填|\bTODO\b", re.IGNORECASE)
_URL = re.compile(r"https?://[^\s<>\])}]+")
_TRAILING = ".,;。；)）]"
_STRUCTURED_LOCATOR = re.compile(
    r"(?:第\s*\d+\s*页|页码\s*[:：]?\s*\d+|\bp{1,2}\.\s*\d+|"
    r"ISBN\s*[:：]?\s*[\dX-]+|DOI\s*[:：]?\s*10\.\d{4,9}/\S+|"
    r"\b\d{2}:\d{2}(?::\d{2})?\b|第\s*\d+\s*章)",
    re.IGNORECASE,
)


def find_urls(text: str) -> list[str]:
    """提取文本中的 http(s) 链接，去掉句末标点。"""
    return [raw.rstrip(_TRAILING) for raw in _URL.findall(text)]


def has_public_url(text: str) -> bool:
    return any(is_public_http_url(url) for url in find_urls(text))


def has_locator(text: str) -> bool:
    """文本是否带可定位线索：公开链接、页码、ISBN、DOI、时间码或章节。

    待填占位符一律不算；链接外形不是核实结果。
    """
    if PLACEHOLDER.search(text):
        return False
    if has_public_url(text):
        return True
    return bool(_STRUCTURED_LOCATOR.search(text))
