#!/usr/bin/env python3
"""
把一份知微蒸馏报告抽取成运行时 Skill 的**草稿**（只生成草稿，不自动发布）。

抽取内容：
- 从附录 A 证据索引 → references/claims.jsonl 草稿行（待人工补 source_family_id 等字段）
- 从「典型案例」表 → references/casebook.md 草稿
- 从「说话方式与表达」节 → references/voice.md 草稿（原话逐字保留，待人工核授权）
- 从「先看结论 / 思维模型与判断方法 / 使用边界」→ SKILL.md 骨架草稿

输出目录若已存在且非空，默认拒绝覆盖（--force 才覆盖）。生成后**必须人工审校**：
本脚本不核对事实真伪、不证明授权、不执行独立验证、不写任何"已验证"结论。
FIDELITY.md 固定写"状态：未验证；来源报告：<文件名>；需人工审校与来源核验"。

用法:
    python3 promote_report_to_skill.py <report.md> <out-dir> [--person 名称] [--force]
"""

import re
import sys
import argparse
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def section(text, pattern):
    """取第一个匹配标题的节内容（到下一个同级标题为止）"""
    m = re.search(r"^##\s+[一二三四五六七八九十]+、\s*" + pattern + r"[^\n]*\n", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    nxt = re.search(r"^##\s+", rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def table_rows(sec):
    rows = []
    for line in sec.split("\n"):
        st = line.strip()
        if not st.startswith("|"):
            continue
        cells = [c.strip() for c in st.strip("|").split("|")]
        if re.match(r"^[\s\-:|]+$", "".join(cells)):
            continue
        rows.append(cells)
    return rows


def extract_title(text):
    m = re.match(r"^#\s+(.+?)(?:：|\s*—|\s*-)", text)
    if m:
        return m.group(1).strip()
    m = re.match(r"^#\s+(.+)", text, re.M)
    return m.group(1).strip() if m else "未命名对象"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", help="知微蒸馏报告 markdown 路径")
    ap.add_argument("out", help="输出 Skill 草稿目录")
    ap.add_argument("--person", help="对象名称；默认从报告一级标题抽取")
    ap.add_argument("--force", action="store_true", help="覆盖非空输出目录（默认拒绝）")
    args = ap.parse_args(argv)

    rp = Path(args.report)
    if not rp.is_file():
        print(f"✗ 找不到报告 {rp}")
        return 2
    out = Path(args.out)
    if out.exists() and any(out.iterdir()) and not args.force:
        print(f"✗ 输出目录非空：{out}（确认覆盖请加 --force）")
        return 1
    text = rp.read_text(encoding="utf-8", errors="replace")
    person = args.person or extract_title(text)
    refs = out / "references"
    refs.mkdir(parents=True, exist_ok=True)

    # SKILL.md 骨架
    concl = section(text, r"先看结论")
    models = section(text, r"思维模型与判断方法")
    bounds = section(text, r"使用边界")
    skill = f'''---
name: {person}-analysis
description: 基于蒸馏报告抽取的运行时分析草稿；需人工审校与来源核验后方可使用。
---

# {person} · 证据驱动分析（草稿）

> 由报告 {rp.name} 自动抽取。仅草稿：未核对事实真伪、未验证授权、未做效果测试。发布前逐条人工审校。

## 使用规则

- 使用第三人称归因；区分事实、本人表述、行动、第三方评价与研究者推断。
- 重要主张对应可定位来源；无法核实或互相冲突时标明状态与范围。
- 只调用材料实际支持的判据、模型、方法或案例，不补写动机或"本质"。
- 应用于新问题时比较目标、约束和情境差异，不把案例直接套用。
- 遵守授权、隐私、版权与不冒充真人的边界；未验证前不声称有效。

## 适用范围

{ (bounds.strip()[:600] or "[从报告使用边界人工补充对象、问题、材料范围与覆盖限制]") }

## 运行时判据

{ (models.strip()[:1200] or "[从报告思维模型与判断方法人工补充可判条件与边界]") }

## 来源索引

[主要来源定位见 references/claims.jsonl 草稿；人工补齐 source_family_id、lineage 与 current_run_check 后才可发布。]

## 先看结论（草稿，人工核对）

{ concl.strip()[:1000] }
'''
    (out / "SKILL.md").write_text(skill, encoding="utf-8")

    # FIDELITY.md（固定未验证）
    fid = f'''# 验证记录
状态：未验证
来源报告：{rp.name}
说明：本 Skill 目录由 promote_report_to_skill.py 自动抽取为草稿，未核对事实真伪、未验证授权、未做独立效果测试。发布前须人工审校案例/原话/主张，并运行 quality_check.py 与适用的验证。

## 限制
静态抽取不证明事实正确、迁移有效或表现稳定。禁止把本草稿当作已验证 Skill 使用。
'''
    (out / "FIDELITY.md").write_text(fid, encoding="utf-8")

    # claims.jsonl 草稿（从附录 A 证据表抽编号+定位）
    app = text.split("附录 A", 1)[1] if "附录 A" in text else ""
    claims = []
    for row in table_rows(app):
        e = re.search(r"E\d+", row[0]) if row else None
        if not e or len(row) < 2:
            continue
        # 草稿只放 id/引用/待核字段；完整 schema 由人工补
        import json
        claims.append(json.dumps({
            "claim_id": "R-" + e.group(0),
            "claim": "[待人工从报告正文补写该证据支撑的具体主张]",
            "source_family_id": "[待人工填]",
            "source_lineage": "[待人工填]",
            "current_run_check": "[待人工填]",
            "locator": row[1],
            "status": "draft_unverified",
        }, ensure_ascii=False))
    (refs / "claims.jsonl").write_text("\n".join(claims) + ("\n" if claims else ""), encoding="utf-8")

    # casebook.md 草稿
    cases = table_rows(section(text, r"典型案例"))
    case_md = ["# 案例库（草稿，待人工审校出处与授权）", ""]
    for i, row in enumerate(cases[1:], 1):  # 跳过表头
        if len(row) < 2 or "…" in row[0]:
            continue
        case_md += [f"## C{i:02d}｜{row[0][:60]}", ""]
        case_md += [f"- 做了什么：{row[1] if len(row)>1 else ''}", ""]
        case_md += [f"- 出处：{row[-1] if row else '[待人工填]'}（草稿，未核验）", ""]
    if len(case_md) <= 2:
        case_md = ["# 案例库（草稿）", "", "[报告未抽到案例卡；按 skill-template.md，证据不足时可在 FIDELITY.md 写明省略，不补造案例。]"]
    (refs / "casebook.md").write_text("\n".join(case_md), encoding="utf-8")

    # voice.md 草稿
    voice = section(text, r"说话方式与表达")
    voice_md = ["# 表达与原话（草稿，待人工审校授权与逐字校验）", "",
                voice.strip()[:2000] or "[报告未抽到表达材料；证据不足时可在 FIDELITY.md 写明省略，禁止编造金句。]",
                "", "> 注意：只记录带出处的原话与表达规则，不仿写独特措辞、不做「像不像本人」测试。"]
    (refs / "voice.md").write_text("\n".join(voice_md), encoding="utf-8")

    print(f"已生成草稿：{out}")
    print(f"  SKILL.md / FIDELITY.md（状态：未验证）")
    print(f"  references/claims.jsonl（{len(claims)} 行草稿）")
    print(f"  references/casebook.md / voice.md")
    print("下一步：人工审校所有草稿字段 → 运行 quality_check.py <out-dir> → 按需验证。脚本不做发布。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
