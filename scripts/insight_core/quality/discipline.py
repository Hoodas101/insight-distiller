"""运行纪律与表达：使用规则、招式、表达语境、案例库、内在张力。

这些项检查「运行时照不照得到着做」：身份与证据规则是否写成可执行条目，
案例与索引是否对得上，表达材料是否明确只作描述。案例数量不设固定配额。
"""
from __future__ import annotations

import re

from insight_core.checks import BAD, OK, WARN
from insight_core.locators import has_locator
from insight_core.markdown import find_section, sections
from insight_core.quality.context import Doc, reference


def check_rules(rep, doc: Doc) -> None:
    """使用规则：身份、证据、推断、隐私边界必须写成可执行规则。"""
    title, t = find_section(doc.sections, r"使用规则|使用说明|运行纪律|how to use")
    if t is None:
        rep.add(BAD, "运行纪律", "没有「使用规则」一节", "说明第三人称归因、事实/推断区分、来源回查、隐私与高风险边界")
        return
    need = {"第三人称/非冒充": r"第三人称|不冒充|不代表本人", "推断要说明": r"推断",
            "案例需有依据": r"案例", "原话带出处": r"出处|来源", "数字需入账": r"台账|claims\.jsonl",
            "隐私/高风险边界": r"隐私|高风险|暂停|核查"}
    miss = [k for k, rx in need.items() if not re.search(rx, t, re.I)]
    if miss:
        rep.add(BAD, "运行纪律", "缺：" + "、".join(miss), "将身份、证据、推断、隐私边界写成可执行规则")
    else:
        rep.add(OK, "运行纪律", "身份边界、来源、推断和隐私要点齐")


def check_moves(rep, doc: Doc) -> None:
    """招式与行为模式：证据依赖项，不设数量门槛；缺定位只提醒。"""
    title, t = find_section(doc.sections, r"招式|可观察的行为模式|可观察行动|动手|moves?\b")
    if t is None:
        return
    subs = sections(t, 3)
    if subs and any(not has_locator(b) for _, b in subs):
        rep.add(WARN, "行为模式", "部分条目缺可定位来源", "补充来源定位；质量检查不做联网核验")


def check_expression(rep, doc: Doc) -> None:
    """表达材料语境：只作描述，不复刻声音。"""
    title, t = find_section(doc.sections, r"表达材料语境|表达特征|材料语境|表达|expression-context")
    if t is not None and not re.search(r"不仿|不模仿|不复刻|仅描述|只描述", t):
        rep.add(BAD, "表达材料语境", "缺少用途边界", "明确只作描述，不复刻独特声音或把生成文本包装为本人发言")
    elif t is not None:
        rep.add(OK, "表达材料语境", "明确为材料描述而非生成目标")


def check_cases(rep, doc: Doc) -> None:
    """案例索引、案例库、人物默认件（casebook/voice）。"""
    title, t = find_section(doc.sections, r"案例|case")
    casebook = reference(doc, "casebook.md")
    indexed = set(re.findall(r"\bC\d+\b", t or ""))
    if not casebook.exists() and indexed:
        rep.add(BAD, "案例索引", "SKILL.md 引用了案例编号，但缺少 references/casebook.md", "补齐被引用的案例卡，或删除无依据的索引编号")
    elif casebook.is_file():
        cb = casebook.read_text(encoding="utf-8", errors="replace")
        cards = sections(cb, 2)
        ids = {m.group(1) for s, _ in cards for m in [re.match(r"(C\d+)", s)] if m}
        nosrc = [s.split("·")[0].strip() for s, b in cards if re.match(r"C\d+", s) and not re.search(r"出处|https?://|《", b)]
        if ids and indexed - ids:
            rep.add(BAD, "案例索引", "索引里有、案例库里没有：" + "、".join(sorted(indexed - ids)), "索引和 casebook.md 的编号要对得上")
        if nosrc:
            rep.add(BAD, "案例库", "没有出处的案例卡：" + "、".join(nosrc[:6]), "每张卡写可定位出处；无法核实的案例不作事实陈述")
        if ids and ids - indexed:
            rep.add(WARN, "案例索引", f"{len(ids)} 张卡未进索引：" + "、".join(sorted(ids - indexed)[:6]), "同步维护案例索引")
        if ids and not (indexed - ids) and not nosrc and not (ids - indexed):
            rep.add(OK, "案例库", f"{len(ids)} 张，索引与出处格式检查通过；仍需人工核实内容")

    # 人物 Skill 默认件：casebook/voice（弹性下限，不抄固定配额；证据不足时须在 FIDELITY 写明）
    is_person = bool(re.search(r"人物|这个人|本人|此人|人物档案", doc.text[:1200], re.I))
    if not is_person:
        return
    voice_p = reference(doc, "voice.md")
    if not casebook.exists():
        rep.add(WARN, "人物默认件", "人物 Skill 缺少 references/casebook.md", "补 3–6 张带出处案例卡；证据不足时在 FIDELITY.md 写明省略原因")
    elif casebook.is_file():
        cb = casebook.read_text(encoding="utf-8", errors="replace")
        n_cards = len({m.group(1) for m in re.finditer(r"^#{1,3}\s*(C\d+)", cb, re.M)})
        if n_cards and n_cards < 3:
            rep.add(WARN, "人物默认件", f"案例卡仅 {n_cards} 张（快速档建议 ≥3）", "补齐有出处的案例；不足 3 张时确保 FIDELITY 写明原因")
    if not voice_p.exists():
        rep.add(WARN, "人物默认件", "人物 Skill 缺少 references/voice.md", "补带出处的原话与表达规则；无足够原话时在 FIDELITY.md 写明省略原因，禁止编造金句")


def check_tensions(rep, doc: Doc) -> None:
    """差异与冲突可选：不做矛盾配额，出现即记录。"""
    title, t = find_section(doc.sections, r"差异|冲突|张力|矛盾|tension")
    if t is not None:
        rep.add(OK, "差异与冲突", "已提供相关说明；仍需人工核对来源")
