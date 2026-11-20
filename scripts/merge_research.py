#!/usr/bin/env python3
"""Summarize existing research notes; structural counts do not verify facts."""
import argparse
import re
import sys
from pathlib import Path

from source_utils import is_public_http_url

ROUTE_LABELS = {
    "01-writings": "著作与长文",
    "02-conversations": "对话与访谈",
    "03-expression-context": "表达材料语境",
    "03-expression-dna": "表达材料语境（旧文件名）",
    "03-表达风格": "表达材料语境（旧文件名）",
    "04-external-views": "他者评价与批评",
    "05-decisions": "决策与行动",
    "06-timeline": "时间线与近况",
}
PLACEHOLDERS = re.compile(r"\[待填|【待填|\bTODO\b", re.I)
PROTECTED_PREFIXES = ("holdout", "sealed", "封存题", "封存件", "评分键", "题目-")


def safe_url(raw):
    return is_public_http_url(raw.rstrip(".,;。；)）]"))


def has_locator(line):
    if PLACEHOLDERS.search(line):
        return False
    urls = re.findall(r"https?://[^\s<>\])}]+", line)
    if any(safe_url(url) for url in urls):
        return True
    return bool(re.search(
        r"(?:第\s*\d+\s*页|页码\s*[:：]?\s*\d+|\bp{1,2}\.\s*\d+|"
        r"ISBN\s*[:：]?\s*[\dX-]+|DOI\s*[:：]?\s*10\.\d{4,9}/\S+|"
        r"\b\d{2}:\d{2}(?::\d{2})?\b|第\s*\d+\s*章)", line, re.I
    ))


def count_sources(content):
    primary = secondary = unknown = 0
    mode = None
    unique_urls = set()
    for raw in content.splitlines():
        line = raw.strip()
        if re.match(r"^#{2,4}\s", line):
            if re.search(r"一手|primary", line, re.I):
                mode = "p"
            elif re.search(r"二手|secondary", line, re.I):
                mode = "s"
            elif re.match(r"^#{2,3}\s", line):
                mode = None
            continue
        if not re.match(r"^(?:[-*+]|\d+[.、)]|\|)", line) or not has_locator(line):
            continue
        urls = [u.rstrip(".,;。；)）]") for u in re.findall(r"https?://[^\s<>\])}]+", line) if safe_url(u)]
        unique_urls.update(urls)
        if re.search(r"一手|primary|本人(?:著作|访谈|演讲|所写)|原始材料", line, re.I):
            primary += 1
        elif re.search(r"二手|secondary|转述|据.{0,8}报道|书评|评论文章", line, re.I):
            secondary += 1
        elif mode == "p":
            primary += 1
        elif mode == "s":
            secondary += 1
        else:
            unknown += 1
    return {
        "primary": primary,
        "secondary": secondary,
        "unknown": unknown,
        "source_lines": primary + secondary + unknown,
        "urls": len(unique_urls),
        "url_set": unique_urls,
    }


def findings(content):
    records = []
    for raw in content.splitlines():
        line = raw.strip()
        if PLACEHOLDERS.search(line) or not has_locator(line):
            continue
        if re.match(r"^(?:[-*+] |\d+[.、)] |\|)", line):
            records.append(line)
    return "; ".join(records[:2]) if records else "未记录可定位发现"


def protected(path):
    prefixes = tuple(prefix.casefold() for prefix in PROTECTED_PREFIXES)
    return any(part.casefold().startswith(prefixes) for part in path.parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("skill_dir", help="人物/主题 Skill 目录或 references/research 目录")
    # Legacy compatibility: accepted but no longer changes the summary.
    ap.add_argument("--tier", choices=("quick", "standard", "deep"), default=None,
                    help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    root = Path(args.skill_dir).expanduser()
    research = root if root.name == "research" else root / "references" / "research"
    if not research.is_dir() or research.is_symlink():
        print(f"✗ 研究目录不存在或是符号链接：{research}", file=sys.stderr)
        return 2

    candidates = []
    protected_found = []
    for path in sorted(research.rglob("*.md")):
        if path.is_symlink():
            continue
        rel = path.relative_to(research)
        if protected(rel):
            protected_found.append(rel.as_posix())
            continue
        if rel.as_posix() == "00-prior.md":
            continue
        candidates.append((rel, path))

    rows = []
    totals = {"primary": 0, "secondary": 0, "unknown": 0, "source_lines": 0, "urls": set()}
    for rel, path in candidates:
        text = path.read_text(encoding="utf-8", errors="replace")
        stat = count_sources(text)
        totals["primary"] += stat["primary"]
        totals["secondary"] += stat["secondary"]
        totals["unknown"] += stat["unknown"]
        totals["source_lines"] += stat["source_lines"]
        totals["urls"].update(stat["url_set"])
        label = ROUTE_LABELS.get(path.stem, f"自定义：{rel.as_posix()}")
        status = (f"可定位记录 {stat['source_lines']} / 链接 {stat['urls']} / "
                  f"一手 {stat['primary']} / 二手 {stat['secondary']} / 未分类 {stat['unknown']}")
        rows.append((label, status, findings(text)))

    print("研究摘要（只统计可定位线索；不代表事实已核验）")
    print("| 实际记录 | 结构统计 | 关键发现 |\n|---|---:|---|")
    if not rows:
        print("| 暂无研究记录 | 未验证 | 请按任务需要添加记录；无需覆盖固定路线 |")
    for row in rows:
        print("| " + " | ".join(value.replace("|", r"\|") for value in row) + " |")
    print(f"\n合计：可定位记录 {totals['source_lines']}；去重链接 {len(totals['urls'])}；"
          f"一手 {totals['primary']} / 二手 {totals['secondary']} / 未分类 {totals['unknown']}")
    print("封存件：" + ("发现疑似封存材料，请立即移出运行时目录" if protected_found
                       else "题目与评分键应存放在 Skill 目录之外；本脚本不核实外部存储"))
    if totals["source_lines"] == 0:
        print("\n⚠ 未找到可定位来源记录。摘要已生成并标记未验证；不得据此作事实结论。")
    else:
        print("\n✓ 找到可定位来源记录。来源真实性、独立性和主张支持关系仍需人工核验。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
