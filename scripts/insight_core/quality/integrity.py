"""证据自洽：编号映射、数值一致、时效锚点、置信度档次。

两处记录都在产物里，用户看到哪个都以为是准的；编号对得上不代表内容对得上，
所以这里逐个比编号、比数字、比日期，把会悄悄分叉的地方挑出来。
"""
from __future__ import annotations

import re
from datetime import date

from insight_core.checks import BAD, OK, WARN
from insight_core.locators import PLACEHOLDER
from insight_core.markdown import find_section
from insight_core.quality.context import Doc, read_reference
from insight_core.quality.evidence import fact_entries

CONF_LABEL = re.compile(r"^(?:A(?:\s*[-—:：]?\s*一手确证)?|B(?:\s*[-—:：]?\s*多源交叉)?|C(?:\s*[-—:：]?\s*单一来源)?|D(?:\s*[-—:：]?\s*(?:存疑|口径不明))?)(?:\s*[（(][^）)]*[）)])?$", re.I)
TTL_MONTHS = {"3m": 3, "12m": 12}
STALE_GRACE = 2      # 超过复核周期两倍，就不再当有效数据用


def check_xref(rep, doc: Doc) -> None:
    """编号不能悬空、不能重号。

    事实和方法靠编号相互引用（方法的「依据」指向 C 与 F，速查表指向台账）。
    断链不会报错，只会在运行时悄悄降级成模糊表述——同一件事问两次得到不同答案，
    多半就是某条依据指了个不存在的编号。所以这里逐个对。
    """
    facts_text = read_reference(doc, "facts.md")
    case_text = read_reference(doc, "casebook.md")
    fx = set(re.findall(r"(?m)^##\s*(F\d+)", facts_text)) if facts_text else set()
    cx = set(re.findall(r"(?m)^##\s*(C\d+)", case_text)) if case_text else set()

    # 重号：同一个人在同一份文件里编了两个同号条目，引用就指不准
    for fname, text, label in (("facts.md", facts_text, "F"), ("casebook.md", case_text, "C")):
        if text is None:
            continue
        heads = re.findall(r"(?m)^##\s*(" + label + r"\d+)", text)
        dup = {h for h in heads if heads.count(h) > 1}
        if dup:
            rep.add(BAD, "编号重复", f"{fname} 里重号：" + "、".join(sorted(dup)),
                    "编号是引用锚点，重号会让两处引用指向不同条目；新增往后接，不改旧号")

    # 速查表里的编号必须在台账里有条目
    title, tab = find_section(doc.sections, r"硬事实|事实速查|facts?")
    inline = set(re.findall(r"(?m)^\|\s*(F\d+)\s*\|", tab or ""))
    orphan = inline - fx
    if orphan:
        rep.add(BAD, "速查表断链", "速查表引用了台账里没有的：" + "、".join(sorted(orphan)),
                "速查表是台账的摘要，每一条都要在 facts.md 里有完整条目")

    # 正文、方法、案例里提到的编号，必须真的存在
    # Scan only profile content, not reusable schema/playbooks/templates which contain example IDs.
    scan = [doc.root / name for name in ("SKILL.md", "references/facts.md", "references/casebook.md",
            "references/methods.md", "references/core.md", "references/judgment.md")]
    bad = []
    for f in scan:
        if not f.exists():
            continue
        body = f.read_text(encoding="utf-8", errors="replace")
        body = re.sub(r"(?m)^##\s*[FC]\d+[^\n]*", "", body)   # 定义行自己不算引用
        f_ref = set(re.findall(r"\bF\d{1,2}\b", body))
        c_ref = set(re.findall(r"\bC\d{1,2}\b", body))
        for i in sorted(f_ref - fx - inline):
            bad.append(f"{f.name}:{i}")
        for i in sorted(c_ref - cx):
            bad.append(f"{f.name}:{i}")
    if bad:
        rep.add(BAD, "交叉引用", "指向不存在的编号：" + "、".join(bad[:6]),
                "改引用或补条目；悬空的依据会让运行时退回模糊表述")
    elif inline and cx:
        rep.add(OK, "交叉引用", f"F {len(fx)} 条、C {len(cx)} 张，引用的编号都在")


def _nums(s: str) -> set[str]:
    """抽文本里的数字串，去掉 F01/C02/M03 这类编号，避免它们被当成事实数字。"""
    s = re.sub(r"\b[FCM]\s?\d{1,2}\b", " ", s)
    # 日期整段不算：速查表写「1972-01」、台账写「1972 年 1 月」是同一个时间，不该判成数字不一致
    s = re.sub(r"\d{4}\s*[-–—年./]\s*\d{1,2}(?:\s*[-–—月./]\s*\d{1,2})?", " ", s)
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def check_number_consistency(rep, doc: Doc) -> None:
    """速查表与台账：同一个 F 编号，数字必须一致。

    这是最容易漏、后果最直接的一类错：改台账时忘了改速查表，或者反过来。
    两处都在产物里，用户看到哪个都以为是准的；运行时读到速查表先答，答的是旧数。
    """
    fm_text = read_reference(doc, "facts.md")
    if fm_text is None:
        return
    title, tab = find_section(doc.sections, r"硬事实|事实速查|facts?")
    if not tab:
        return

    # 速查表：| F01 | 事实 | 时间 | 口径 |
    rows = {}
    for line in tab.split("\n"):
        m = re.match(r"^\|\s*(F\d{1,2})\s*\|(.*)$", line.strip())
        if m:
            rows[m.group(1)] = m.group(2)

    ents = {fid: b for fid, b in fact_entries(fm_text)}
    bad, soft = [], []
    for fid, cells in rows.items():
        body = ents.get(fid)
        if not body:
            continue                      # 断链由 check_xref 报，这里不重复
        flat = body.replace(",", "")
        miss = [n for n in _nums(cells) if n not in flat]
        if len(miss) >= 2:
            bad.append(f"{fid}（{('、'.join(sorted(miss)[:3]))} 台账里没有）")
        elif miss:
            soft.append(f"{fid}（{miss[0]}）")

    if bad or soft:
        suspects = (bad + soft)[:4]
        rep.add(WARN, "数值一致性复核", "启发式发现需复核的数字：" + "、".join(suspects),
                "这不是确定错误；页码、编号、日期写法或单位换算都可能误报。人工确认同一编号的主张与口径一致后再发布")
    elif rows:
        rep.add(OK, "数值一致", f"{len(rows)} 条速查与台账对得上")


def check_freshness(rep, doc: Doc) -> None:
    """时效：每条事实有没有 as_of 和 ttl，有没有已经过期的。"""
    fm_text = read_reference(doc, "facts.md")
    if fm_text is None:
        return
    ents = fact_entries(fm_text)
    if not ents:
        return

    today = date.today()
    no_anchor, stale, weak = [], [], []
    checked = 0
    for fid, b in ents:
        if PLACEHOLDER.search(b):
            continue
        checked += 1
        ma = re.search(r"as_of\**\s*[:：]\s*(\d{4})\s*[-年./]?\s*(\d{1,2})?", b)
        mt = re.search(r"ttl\**\s*[:：]\s*`?(permanent|12m|3m)", b, re.IGNORECASE)
        if not ma:
            no_anchor.append(fid)
            continue
        y, mo = int(ma.group(1)), int(ma.group(2) or 1)
        if not (1800 <= y <= today.year + 1 and 1 <= mo <= 12):  # 下限放到 1800：历史人物的 as_of 本来就在 20 世纪之前
            weak.append(fid)
            continue
        if mt and mt.group(1).lower() != "permanent":
            months = TTL_MONTHS[mt.group(1).lower()] * STALE_GRACE
            span = (today.year - y) * 12 + (today.month - mo)
            if span > months:
                stale.append(f"{fid}（{span} 个月）")

    if no_anchor:
        rep.add(WARN, "时效锚点", f"{len(no_anchor)} 条没有 as_of：" + "、".join(no_anchor[:5]),
                "每条标 as_of（截止年月）与 ttl（permanent/12m/3m）；周期缺失时无法判断何时复核")
    if weak:
        rep.add(WARN, "时效锚点", "as_of 写法认不出来：" + "、".join(weak[:4]),
                "写成 YYYY-MM，例如 as_of: 2026-11")
    if stale:
        rep.add(WARN, "过期事实", f"{len(stale)} 条已超过复核周期两倍：" + "、".join(stale[:4]),
                "超过复核周期两倍只是筛查提示；重新核实后更新，无法核实时降级为带日期的历史信息")
    if not checked:
        return                       # 全都没填，交给「待填占位」，这里不报假绿
    if not no_anchor and not weak and not stale:
        rep.add(OK, "时效锚点", f"{checked} 条都有 as_of，无过期")


def check_confidence(rep, doc: Doc) -> None:
    """置信度必须落在定义好的四档里，不能自造词。"""
    fm_text = read_reference(doc, "facts.md")
    if fm_text is None:
        return
    ents = fact_entries(fm_text)
    odd, checked = [], 0
    for fid, b in ents:
        if PLACEHOLDER.search(b):
            continue
        checked += 1
        m = re.search(r"置信度\**\s*[:：]\s*(.+)", b)
        if not m:
            odd.append(fid + "（无此栏）")
        else:
            value = m.group(1).strip().strip("`* \t")
            if value.startswith("[") and value.endswith("]"):
                value = value[1:-1].strip()
            if not CONF_LABEL.fullmatch(value):
                odd.append(f"{fid}（{value[:10]}）")
    if not checked:
        return
    if odd:
        rep.add(BAD, "置信度", "不在四档定义内：" + "、".join(odd[:4]),
                "只用 A 一手确证 / B 多源交叉 / C 单一来源 / D 存疑，判定条件见 integrity-playbook.md 第 1 节")
    else:
        rep.add(OK, "置信度", f"{checked} 条都在四档内")
