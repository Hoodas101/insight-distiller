#!/usr/bin/env python3
"""
机检一份知微蒸馏报告的交付纪律。与 quality_check.py 分工：
- quality_check.py 检查运行时 Skill 目录（结构/台账/边界）；
- check_report.py 检查默认交付的报告 markdown（锚点映射/版式/外化产物/验证状态/行文工艺）。

它查的是「规则有没有落地」，不查事实真伪、洞见深浅或真人质量。静态检查通过
不等于报告真实有效；这不是真人盲评，也不证明质量已提升。

用法:
    python3 check_report.py <report.md> [--strict] [--json]

输出 ✓ / ! / ✗：✗ 阻断（必须修），! 待关注，✓ 通过。
"""

import re
from pathlib import Path

from insight_core.checks import BAD, OK, WARN, CheckReport, ensure_utf8_console
from insight_core.markdown import (has_numbered_section, numbered_section,
                                   split_appendix, table_rows)

ensure_utf8_console()

E_MARK = re.compile(r"E\d+")
E_TAG = re.compile(r"\[E\d+(?:/E\d+)*\]")
META = re.compile(r"写法约束|遵循\s*v[0-9X]|清晰性检查已过|字数说明|结构：知微|符合\s*≥\s*4500")
CIRCLED = re.compile(r"[①②③④⑤⑥]")
# 括号模板标题：招式（遇到X就Y）/ 关键案例（3-5张）/ 常见误读（≥2条）
TPL_HEAD = re.compile(r"^#{1,4}\s+.*[（(](?:遇到|\d+\s*[–-]\s*\d+\s*张|≥\s*\d+|有则写).*[）)]", re.M)
LIT_HEAD = re.compile(r"^#{1,4}\s+.*(?:先看错的几处|惯用的几手|随身的几条规矩|几个关键节点|日子怎么过|他怎么想问题).*$", re.M)
CN_NUM_HEAD = re.compile(r"^##\s+[一二三四五六七八九十]+、", re.M)
SUPERLATIVE = re.compile(r"终局|必然|证明|一定")
AI_CLICHE = re.compile(r"此外|值得注意的是|总的来说|不仅如此|由此可见")
NOT_BUT = re.compile(r"不是[^。；！？\n]{1,22}而是")


def _appendix_e_codes(appendix: str) -> set[str]:
    """只从附录 A 表格第一列提取已登记的 E 码，避免正文散落提及被误判为已定位。"""
    rows = table_rows(appendix)
    codes: set[str] = set()
    for cells in rows:
        if cells:
            codes.update(E_MARK.findall(cells[0]))
    if codes:
        return codes
    # 若附录里存在表但无 E 码，则不回退全文本，真实暴露缺失；无表时保持空集。
    return set()


def check_xref(rep, body, appendix):
    """① 正文锚点 ↔ 附录 A 表格第一列 1:1 映射、悬空编号"""
    body_e = set(E_MARK.findall(body))
    app_e = _appendix_e_codes(appendix)
    missing = sorted(body_e - app_e, key=lambda x: int(x[1:]))
    if missing:
        rep.add(BAD, "证据映射", "正文锚点在附录 A 缺失：" + "、".join(missing), "补齐附录 A 证据表条目或删掉悬空锚点")
    elif not appendix:
        rep.add(BAD, "证据映射", "未找到「附录 A｜证据索引」", "按 report-template 补附录 A 四列表")
    elif not body_e:
        rep.add(WARN, "证据映射", "正文未出现任何 [E##] 锚点", "关键判断段末应挂锚点；纯叙述报告可说明例外")
    else:
        rep.add(OK, "证据映射", f"正文 {len(body_e)} 个 E 码全部可在附录定位（附录 {len(app_e)} 条）")
    # 附录正文锚点数量密度：正文锚点远少于附录不算错（附录含背景/旁证），只提醒
    if appendix and body_e and len(body_e) < len(app_e) * 0.2:
        rep.add(WARN, "证据密度", f"正文仅引用 {len(body_e)}/{len(app_e)} 个附录条目", "正文未引用的条目视为背景/旁证；如属实可在附录阅读约定写明")


def check_inline_anchor(rep, body):
    """② 正文行内锚点为零 + 段末同行（覆盖中英文正文）"""
    solo, inside = 0, []
    for line in body.split("\n"):
        st = line.strip()
        if not st:
            continue
        if st.startswith("|"):  # 表格行（案例卡出处列、基线表）允许行末锚点
            continue
        if E_TAG.fullmatch(st):
            solo += 1
        m = re.search(r"\[E\d+(?:/E\d+)*\](.+)$", st)
        if m and re.search(r"[\u4e00-\u9fffA-Za-z0-9]", m.group(1)):
            inside.append(st[:50])
    if solo:
        rep.add(BAD, "锚点落位", f"正文有 {solo} 处锚点另起一行", "锚点须紧接关键段最后一句句末同一行，不另起行")
    if inside:
        rep.add(BAD, "锚点落位", f"正文有 {len(inside)} 处段落内部行内锚点", "段落内部不写 [E##]，只在段末同行写")
    if not solo and not inside:
        rep.add(OK, "锚点落位", "无另起行锚点、无段落内部锚点")


def check_meta(rep, text):
    """③ 元信息零残留 + 符号纪律"""
    hits = META.findall(text)
    if hits:
        rep.add(BAD, "元信息残留", f"命中 {len(hits)} 处：{sorted(set(hits))}", "删掉所有写给模板/审核者的自证语句")
    else:
        rep.add(OK, "元信息残留", "正则命中 0")
    cir = CIRCLED.findall(text)
    if cir:
        rep.add(WARN, "符号纪律", f"出现圈码/分层符号 {sorted(set(cir))}", "四类表述用全称，勿借 ①②③ 作分类标签")


def check_headings(rep, text):
    """④ 标题无括号模板/文艺隐喻 + 中文数字连续"""
    tpl = [m.group(0) for m in TPL_HEAD.finditer(text)]
    lit = [m.group(0) for m in LIT_HEAD.finditer(text)]
    if tpl:
        rep.add(BAD, "标题明确化", f"括号模板标题 {len(tpl)} 处：" + "；".join(tpl[:3]), "改用明确的内容名词标题")
    if lit:
        rep.add(BAD, "标题明确化", f"文艺隐喻标题 {len(lit)} 处：" + "；".join(lit[:3]), "改用明确的内容名词标题")
    if not tpl and not lit:
        rep.add(OK, "标题明确化", "无括号模板/文艺隐喻标题")
    heads = CN_NUM_HEAD.findall(text)
    nums = [re.match(r"##\s+([一二三四五六七八九十]+)、", h).group(1) for h in heads]
    cn_map = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}

    def cn2int(n):
        if n == "十":
            return 10
        if "十" in n:
            a, b = n.split("十")
            return (cn_map.get(a, 1) * 10) + (cn_map.get(b, 0) if b else 0)
        return cn_map.get(n, -1)

    if nums:
        idx = [cn2int(n) for n in nums]
        if any(i < 0 for i in idx):
            rep.add(WARN, "分节编号", "中文数字节编号无法解析", "用「一、二、…、十、十一、」规范写法")
        else:
            gaps = [i for i in range(1, len(idx)) if idx[i] != idx[i - 1] + 1]
            if gaps:
                rep.add(WARN, "分节编号", f"中文数字节编号有跳号/重复（{nums[:6]}…）", "删可选节后重新连续编号，不留空号")
            else:
                rep.add(OK, "分节编号", f"{len(nums)} 个中文数字主节连续")
    else:
        rep.add(WARN, "分节编号", "未发现中文数字主节", "报告模板要求主节中文数字连续编号")


def check_delta_ledger(rep, text):
    """⑤ 基线—增量账本必写：表存在、基线逐项列全、判定列、推翻≥1"""
    if not has_numbered_section(text, r"基线与增量账本"):
        rep.add(BAD, "增量账本", "缺少「基线与增量账本」必写节（旧「简报勘误（有则写）」不合格）", "按 P0-1 补三列表：基线说法｜一手材料显示｜判定与证据")
        return
    sec = numbered_section(text, r"基线与增量账本")
    rows = [r for r in table_rows(sec) if r and r[0] != "基线说法（逐项点名）"]
    data = [r for r in rows if any(k in r[0] for k in ("简报", "旧报告", "调研前", "先验"))]
    if len(data) < 3:
        rep.add(WARN, "增量账本", f"账本仅 {len(data)} 条基线行（须逐项列全可过时断言；基线少时写明基线项总数上限，不凑数）", "补齐逐项核对的基线条目")
    else:
        rep.add(OK, "增量账本", f"{len(data)} 条基线行")
    verdicts = [c for r in data for c in r[1:] if re.search(r"推翻|加深|新增|证实|保持", c)]
    if data and not verdicts:
        rep.add(BAD, "增量账本", "判定列缺失（无推翻/加深/新增/证实/保持字样）", "每行判定列写明判定与 [E##]")
    has_overturn = any("推翻" in c for c in verdicts)
    no_overturn_note = bool(re.search(r"逐项核对.{0,12}无推翻|无.{0,4}推翻", sec))
    if data and not has_overturn and not no_overturn_note:
        rep.add(WARN, "增量账本", "无「推翻」行，也未逐项说明为何无推翻", "补一条推翻，或写明逐项核对后无推翻及各基线结论")
    if re.search(r"(?<!禁止)(?<!无孤立的)勘误[：:]\s*无", text):
        rep.add(BAD, "增量账本", '出现孤立的"勘误：无"', "改为逐项列出核对过的基线及结论")
    named = set()
    for r in data:
        for k in ("简报", "旧报告", "调研前", "先验"):
            if k in r[0]:
                named.add(k)
    if named and len(named) < 2:
        rep.add(WARN, "增量账本", f"基线仅点名 {sorted(named)}，应至少含简报/旧报告/调研前印象中的多项", "逐项点名不同基线来源")


def check_criticism(rep, text):
    """⑥ 有争议材料时「他人的评价与批评」专节存在"""
    has_signal = bool(re.search(r"争议|质疑|批评|负面评价|实测落差|榜单口径|千金买马骨", text))
    has_sec = has_numbered_section(text, r"他人的评价与批评")
    if has_signal and not has_sec:
        rep.add(WARN, "批评专节", "报告出现争议/质疑/批评信号，但无「他人的评价与批评」专节", "有公开争议时设专节正反并列、每条带可信度与锚点")
    elif has_sec:
        rep.add(OK, "批评专节", "已设「他人的评价与批评」节")
    else:
        rep.add(OK, "批评专节", "未发现争议信号，专节可省略")


def check_validation(rep, text):
    """⑦ 验证状态声明存在且如实"""
    m = re.search(r"验证状态[：:]?\s*([^\n]{0,120})", text)
    if not m:
        rep.add(BAD, "验证状态", "「使用边界」缺验证状态行", "加验证状态行，写「本轮未做独立验证（无独立答题/评分代理）」")
        return
    v = m.group(1)
    if re.search(r"未(?:做|经).{0,8}独立验证|未独立验证", v):
        rep.add(OK, "验证状态", "如实标注未做独立验证")
    elif re.search(r"盲测通过|已验证|验证通过", v):
        rep.add(BAD, "验证状态", "声称已验证/盲测通过，但无独立验证证据", "改为「未做独立验证」；留下钩子不等于已验证")
    else:
        rep.add(WARN, "验证状态", "验证状态措辞不明确", "明确写「本轮未做独立验证」或列出实际完成的验证")


def check_attribution(rep, text):
    """⑧ 多说话人材料首屏归属块存在"""
    multi = bool(re.search(r"播客|访谈|嘉宾|对谈|播客原文|逐字稿", text[:4000]))
    if not multi:
        return
    m = re.search(r"纪律[（(]先读[）)]", text)
    if not m:
        rep.add(WARN, "首屏归属", "报告含播客/访谈/嘉宾材料，但首屏无「纪律（先读）」块", "首屏加归属/口径/证据分级三行")
        return
    sec = text[m.start(): m.start() + 600]
    if "归属" in sec and "口径" in sec and re.search(r"证据分级|[ABC]\s*[＝=]", sec):
        rep.add(OK, "首屏归属", "归属/口径/证据分级三行齐全")
    else:
        rep.add(WARN, "首屏归属", "「纪律（先读）」块缺归属/口径/证据分级中的一行", "补齐三行")


def check_conclusion_evidence(rep, body, appendix):
    """⑨ 结论节锚点指向 C/D 级且未标「仅作旁证」→ WARN"""
    if not has_numbered_section(body, r"先看结论"):
        return
    csec = numbered_section(body, r"先看结论")
    concl_e = set(E_MARK.findall(csec))
    if not concl_e:
        return
    low = []
    for cells in table_rows(appendix):
        em = E_MARK.search(cells[0])
        if not em or em.group(0) not in concl_e:
            continue
        joined = " ".join(cells[1:])
        if re.search(r"\bC\b|单一来源|\bD\b|存疑|旁证|未跨源|未核实", joined):
            if not re.search(r"仅作旁证|不进结论|已升级|第二.*独立", joined):
                low.append(em.group(0))
    if low:
        rep.add(WARN, "结论证据等级", "结论锚点含 C/D 级证据未标「仅作旁证」：" + "、".join(sorted(set(low), key=lambda x: int(x[1:]))), "补第二独立权威源升级为 B，或在限制列标「仅作旁证、不进结论」")
    else:
        rep.add(OK, "结论证据等级", f"结论节 {len(concl_e)} 个锚点未发现未降级的 C/D 证据")


def check_summary_and_conclusions(rep, body):
    """⑩ 一句话总纲（≤40 字）+ 结论条数（3–6 条）+ 防机械主语开头"""
    if not has_numbered_section(body, r"先看结论"):
        return
    csec = numbered_section(body, r"先看结论")
    issues = []
    sm = re.search(r"\*\*一句话总纲\*\*[：:]\s*([^\n]+)", csec)
    if not sm:
        issues.append("缺少「**一句话总纲**：」")
    else:
        summary = E_TAG.sub("", sm.group(1)).strip()
        if len(summary) > 40:
            issues.append(f"一句话总纲 {len(summary)} 字（建议 ≤40 字）")
    items = [m.group(1).strip() for m in re.finditer(r"^\s*\d+\.\s+(.+)$", csec, re.M)]
    if not (3 <= len(items) <= 6):
        issues.append(f"结论条数为 {len(items)} 条（建议 3–6 条）")
    pronoun_starts = sum(1 for item in items if re.match(r"^(?:他|她)\b|^(?:他|她)[\u4e00-\u9fff]", item))
    if pronoun_starts >= 2:
        issues.append(f"有 {pronoun_starts} 条结论以「他/她」机械开头")
    if issues:
        rep.add(WARN, "总纲与结论", "；".join(issues), "首屏配 ≤40 字总纲、3–6 条判断句，主语明确时省略「他/她」")
    else:
        rep.add(OK, "总纲与结论", f"总纲 ≤40 字，结论 {len(items)} 条，无机械主语开头")


def check_superlatives(rep, body):
    """⑪ 结论节使用最高级词（终局/必然/证明/一定）时，核对「使用边界」存在"""
    if not has_numbered_section(body, r"先看结论"):
        return
    csec = numbered_section(body, r"先看结论")
    hits = sorted(set(SUPERLATIVE.findall(csec)))
    if not hits:
        return
    has_bounds = has_numbered_section(body, r"使用边界")
    if not has_bounds:
        rep.add(WARN, "最高级词限定", f"结论出现最高级词 {hits}，但缺少「使用边界」节做对应限定", "补「使用边界」节或改用与证据强度相称的表述")
        return
    bsec = numbered_section(body, r"使用边界")
    if len(bsec.strip()) < 40:
        rep.add(WARN, "最高级词限定", f"结论出现最高级词 {hits}，但「使用边界」内容过薄", "在「使用边界」写明推翻条件与外推限制")
    else:
        rep.add(OK, "最高级词限定", f"结论含 {hits}，已设「使用边界」承接限定")


def check_ai_cliches(rep, body):
    """⑫ 去 AI 味轻检：机械过渡词与「不是…而是…」套路密度"""
    cliches = AI_CLICHE.findall(body)
    not_buts = NOT_BUT.findall(body)
    if len(cliches) >= 4 or len(not_buts) >= 3:
        rep.add(
            WARN, "行文去AI味",
            f"检测到高频模板句式（机械过渡词 {len(cliches)} 处、「不是…而是…」{len(not_buts)} 处）",
            "删去「此外/值得注意的是/总的来说」等机械过渡，减少排比与套路句",
        )
    else:
        rep.add(OK, "行文去AI味", f"未见高频模板堆积（过渡词 {len(cliches)} 处、套路句 {len(not_buts)} 处）")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="机检知微蒸馏报告的交付纪律；不查事实真伪与洞见质量。")
    ap.add_argument("target", help="报告 markdown 路径")
    ap.add_argument("--strict", action="store_true", help="把 WARN 也当失败退出")
    ap.add_argument("--json", action="store_true", dest="as_json", help="输出机器可读 JSON（供 Agent 自修循环）")
    args = ap.parse_args(argv)
    p = Path(args.target)
    if not p.is_file():
        if args.as_json:
            import json
            print(json.dumps({
                "target": str(p),
                "passed": False,
                "exit_code": 2,
                "error": f"找不到 {p}",
                "counts": {"ok": 0, "warn": 0, "bad": 0},
                "checks": [],
            }, ensure_ascii=False, indent=2))
        else:
            print(f"✗ 找不到 {p}")
        return 2
    text = p.read_text(encoding="utf-8", errors="replace")
    body, appendix = split_appendix(text)
    rep = CheckReport()
    check_xref(rep, body, appendix)
    check_inline_anchor(rep, body)
    check_meta(rep, text)
    check_headings(rep, text)
    check_delta_ledger(rep, text)
    check_criticism(rep, text)
    check_validation(rep, text)
    check_attribution(rep, text)
    check_conclusion_evidence(rep, body, appendix)
    check_summary_and_conclusions(rep, body)
    check_superlatives(rep, body)
    check_ai_cliches(rep, body)
    if args.as_json:
        return rep.dump_json(target=p.name, strict=args.strict)
    print(f"机检报告：{p.name}")
    print("-" * 56)
    return rep.dump(strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
