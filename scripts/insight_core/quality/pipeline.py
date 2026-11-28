"""机检编排：判定新旧骨架、按顺序跑检查集、输出汇总与退出码。

检查项的顺序就是输出顺序，改动会改变人读到的第一条问题，所以顺序在此固定。
"""
from __future__ import annotations

import re
from pathlib import Path

from insight_core.checks import BAD, OK, WARN, CheckReport
from insight_core.markdown import find_section, sections
from insight_core.quality.boundary import check_boundary, check_delivery_claims
from insight_core.quality.context import Doc, load, reference
from insight_core.quality.discipline import (check_cases, check_expression, check_moves,
                                             check_rules, check_tensions)
from insight_core.quality.evidence import (check_claim_ledger, check_facts,
                                           check_research_notes, check_sources)
from insight_core.quality.integrity import (check_confidence, check_freshness,
                                            check_number_consistency, check_xref)
from insight_core.quality.method import check_core, check_judgment, check_methods
from insight_core.quality.structure import (check_fidelity, check_holdout, check_identity,
                                            check_layout, check_placeholder)


def is_current(doc: Doc) -> bool:
    """当前格式的标志：有证据台账，或已有「使用规则」一节。"""
    has_ledger = reference(doc, "claims.jsonl").is_file()
    has_rules = find_section(doc.sections, r"使用规则|使用说明|运行纪律|how to use")[1] is not None
    return has_ledger or has_rules


def run_current(rep: CheckReport, doc: Doc) -> None:
    """当前格式：运行纪律 → 证据 → 方法 → 边界 → 占位。"""
    check_rules(rep, doc)
    check_moves(rep, doc)
    check_expression(rep, doc)
    check_cases(rep, doc)
    check_tensions(rep, doc)
    check_boundary(rep, doc, v2=True)
    check_sources(rep, doc)
    check_claim_ledger(rep, doc)
    # Optional evidence layers are inspected whenever present; their absence is
    # a warning, not a reason to classify an otherwise current Skill as legacy.
    check_facts(rep, doc)
    check_methods(rep, doc)
    check_xref(rep, doc)
    check_delivery_claims(rep, doc)
    check_number_consistency(rep, doc)
    check_freshness(rep, doc)
    check_confidence(rep, doc)
    check_judgment(rep, doc)
    check_core(rep, doc)
    check_placeholder(rep, doc)
    check_research_notes(rep, doc)


def run_legacy(rep: CheckReport, doc: Doc) -> None:
    """旧版骨架：只做迁移审阅，结论不能当发布通过。"""
    title, t = find_section(doc.sections, r"心智模型|mental model")
    n = len(sections(t, 3)) if t else 0
    rep.add(WARN if n == 0 else OK, "解释框架", f"{n} 项；仅报告结构，不设数量门槛")
    if t and not re.search(r"局限|失效|不适用|盲区|limit", t, re.IGNORECASE):
        rep.add(BAD, "模型局限", "心智模型没有写失效条件")
    title, t = find_section(doc.sections, r"表达|说话|voice|expression")
    if t is None:
        rep.add(BAD, "表达", "没有表达一节")
    else:
        rep.add(OK, "表达", "有")
    title, t = find_section(doc.sections, r"张力|矛盾|没想清楚|价值观|tension")
    if t is None or not re.search(r"张力|矛盾|tension|paradox", t, re.IGNORECASE):
        rep.add(BAD, "内在张力", "没找到张力或矛盾的记录")
    else:
        rep.add(OK, "内在张力", "有")
    check_boundary(rep, doc, v2=False)
    check_sources(rep, doc)


def run_quality(target: Path, legacy: bool = False) -> int:
    """检查一个 Skill 目录，打印逐项结果；返回 0 通过 / 1 未通过 / 2 无法执行。"""
    p = Path(target)
    root = p if p.is_dir() else p.parent
    skill = root / "SKILL.md"
    if not skill.exists():
        print(f"✗ 找不到 {skill}。参数应是人物 Skill 的目录，或其中的 SKILL.md。")
        return 2
    doc = load(root)
    current = is_current(doc)
    if not current and not legacy:
        print(f"✗ {root.name} 看起来是旧版骨架。默认不降级检查；迁移审阅请显式运行 --legacy。旧版检查不能代表当前发布标准。")
        return 1

    rep = CheckReport()
    skel = "当前格式；事实、方法、案例、判据与内核按材料可选" if current else "旧版迁移审阅"
    print(f"机检：{root.name}（{skel}）")
    if legacy:
        print("⚠ 旧版审阅模式：无论结构检查结果如何，不能作为当前发布通过。")
    print("-" * 56)

    check_layout(rep, doc)
    check_identity(rep, doc)
    check_fidelity(rep, doc)
    check_holdout(rep, doc)
    if current:
        run_current(rep, doc)
    else:
        run_legacy(rep, doc)
        check_placeholder(rep, doc)
        rep.add(BAD, "发布标准", "旧版结构不满足当前标准", "按当前模板迁移后再做完整验证")

    code = rep.dump(
        bad_msg=f"{sum(1 for row in rep.rows if row[0] == BAD)} 项必须修（✗），"
                f"{sum(1 for row in rep.rows if row[0] == WARN)} 项提醒（!）。按建议逐项处理，再跑一遍。",
        warn_msg=f"必备件齐了，有 {sum(1 for row in rep.rows if row[0] == WARN)} 项提醒。"
                 "请按 validation-playbook.md 进行适用的验证。",
        ok_msg="必备件齐了。静态检查不代表来源真实性或任务效用已验证。",
    )
    if legacy:
        return max(code, 1)
    return code
