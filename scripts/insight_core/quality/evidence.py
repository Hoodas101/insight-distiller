"""证据在场：来源定位、主张台账结构、事实字段。

这一层只回答「有没有可追溯的记录」。来源说的是不是真的、证据是否独立，
仍然要人打开原文核对——静态检查不下这个判断。
"""
from __future__ import annotations

import re

from insight_core.checks import BAD, OK, WARN
from insight_core.claim_ledger import validate_ledger
from insight_core.locators import PLACEHOLDER, has_locator
from insight_core.markdown import find_section, sections
from insight_core.quality.context import Doc, read_reference, reference


def check_sources(rep, doc: Doc) -> None:
    """来源一节：每条列表项都要有可定位线索，并统计一手/二手。"""
    title, text = find_section(doc.sections, r"来源|source|reference")
    if text is None:
        rep.add(BAD, "来源", "没有来源一节", "列出可定位来源；来源类别和比例按材料实际情况报告")
        return
    primary = secondary = unclassified = 0
    mode = None
    unlocatable = []
    for line in text.splitlines():
        st = line.strip()
        if re.match(r"^(#{3,}|\*\*)", st):
            if re.search(r"一手|primary", st, re.I):
                mode = "p"
            elif re.search(r"二手|secondary", st, re.I):
                mode = "s"
            else:
                mode = None
            continue
        if not re.match(r"^\s*(?:[-*+]|\d+[.、)])\s+\S", line):
            continue
        if not has_locator(line):
            unlocatable.append(st[:50])
            continue
        if mode == "p":
            primary += 1
        elif mode == "s":
            secondary += 1
        else:
            unclassified += 1
    located = primary + secondary + unclassified
    if located == 0:
        rep.add(BAD, "来源", "未找到可定位来源记录；年份、编号、站点名或 URL 外形不够", "为主张补真实 URL 或页码/时间码/章节等定位；人工打开来源核验是否支持主张")
    else:
        rep.add(OK, "来源定位", f"可定位 {located} 条（标注一手 {primary}、二手 {secondary}、未分类 {unclassified}）；不设比例门槛，格式检查不验证真实性")
    if unlocatable:
        rep.add(WARN, "来源定位缺失", f"有 {len(unlocatable)} 条列表项缺少有效定位", "补充可访问 URL 或页码/时间码/章节；不要仅写年份或「出处」")


def check_claim_ledger(rep, doc: Doc) -> None:
    """claims.jsonl 必须存在且结构有效。"""
    path = reference(doc, "claims.jsonl")
    if not path.is_file():
        rep.add(BAD, "证据台账", "缺少 references/claims.jsonl", "为每项重要事实、表述、行动、评价或推断建立结构化证据记录")
        return
    errors = validate_ledger(path)
    if errors:
        rep.add(BAD, "证据台账", f"结构错误 {len(errors)} 项：" + "; ".join(errors[:3]), "按 claim-ledger-schema.md 修正；结构通过仍不等于事实核验")
    else:
        rep.add(OK, "证据台账", "结构有效；来源可访问性、独立性和主张支持关系仍需人工核验")


def fact_entries(text: str) -> list[tuple[str, str]]:
    """解析事实台账里的 F 编号条目：[(编号, 正文)]。"""
    out = []
    for s, b in sections(text, 2):
        m = re.match(r"(F\d+)", s)
        if m:
            out.append((m.group(1), s + "\n" + b))
    return out


def check_facts(rep, doc: Doc) -> None:
    """检查事实字段与来源台账；建议数量不足只告警，不诱导补造。"""
    fm_text = read_reference(doc, "facts.md")
    title, t = find_section(doc.sections, r"硬事实|事实速查|facts?")
    inline = len(re.findall(r"(?m)^\|\s*F\d+\s*\|", t or ""))
    if fm_text is None:
        if inline:
            rep.add(BAD, "事实台账", "SKILL.md 里有硬事实速查表，却没有 references/facts.md",
                    "为每条硬事实提供可追溯台账；若无来源则标明无法核实")
        return

    ents = fact_entries(fm_text)
    if not ents:
        if inline:
            rep.add(BAD, "事实台账", "速查表有事实，但 references/facts.md 没有可核条目",
                    "为每条硬事实提供可追溯台账，或删除无证据的速查行")
        return
    need = {"时间": r"时间", "口径": r"口径", "来源": r"来源", "置信度": r"置信度"}
    lack = []
    for fid, body in ents:
        if PLACEHOLDER.search(body):
            continue
        miss = [key for key, rx in need.items() if not re.search(rx, body)]
        if miss:
            lack.append(fid + "缺" + "/".join(miss))
    unclear = sum(1 for _, body in ents if "口径不明" in body and not PLACEHOLDER.search(body))
    if lack:
        rep.add(BAD, "事实台账", "字段不全：" + "、".join(lack[:4]),
                "保留主张、时间、口径、来源、置信度和失效条件；缺项时降低结论强度")
    elif unclear and unclear * 2 > len(ents):
        rep.add(WARN, "事实台账", f"{len(ents)} 条里 {unclear} 条口径不明",
                "口径不明较多；尝试回溯原始来源，或明确限制")
    else:
        rep.add(OK, "事实台账", f"{len(ents)} 条，关键字段齐" + (f"（{unclear} 条口径不明）" if unclear else ""))
    if inline:
        rep.add(OK, "事实速查", f"{inline} 条；不设数量门槛")


def check_research_notes(rep, doc: Doc) -> None:
    """调研底稿：有就统计，只数定位线索，不核实真实性。"""
    rdir = reference(doc, "research")
    if not (rdir.is_dir() and not rdir.is_symlink()):
        return
    files = [f for f in rdir.rglob("*.md") if f.is_file() and not f.is_symlink()
             and f.name != "00-prior.md"
             and any(has_locator(line) for line in f.read_text(encoding="utf-8", errors="replace").splitlines())]
    if files:
        rep.add(OK, "调研底稿", f"发现 {len(files)} 份记录；仅统计定位线索，不核实真实性")
