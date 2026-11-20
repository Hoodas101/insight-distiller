#!/usr/bin/env python3
"""
机检一份知微蒸馏报告的交付纪律。与 quality_check.py 分工：
- quality_check.py 检查运行时 Skill 目录（结构/台账/边界）；
- check_report.py 检查默认交付的报告 markdown（锚点映射/版式/外化产物/验证状态）。

它查的是「规则有没有落地」，不查事实真伪、洞见深浅或真人质量。静态检查通过
不等于报告真实有效；这不是真人盲评，也不证明质量已提升。

用法:
    python3 check_report.py <report.md> [--strict]

输出 ✓ / ! / ✗：✗ 阻断（必须修），! 待关注，✓ 通过。
"""

import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

OK, WARN, BAD = "✓", "!", "✗"
E_MARK = re.compile(r"E\d+")
E_TAG = re.compile(r"\[E\d+(?:/E\d+)*\]")
META = re.compile(r"写法约束|遵循\s*v[0-9X]|清晰性检查已过|字数说明|结构：知微|符合\s*≥\s*4500")
CIRCLED = re.compile(r"[①②③④⑤⑥]")
# 括号模板标题：招式（遇到X就Y）/ 关键案例（3-5张）/ 常见误读（≥2条）
TPL_HEAD = re.compile(r"^#{1,4}\s+.*[（(](?:遇到|\d+\s*[–-]\s*\d+\s*张|≥\s*\d+|有则写).*[）)]", re.M)
LIT_HEAD = re.compile(r"^#{1,4}\s+.*(?:先看错的几处|惯用的几手|随身的几条规矩|几个关键节点|日子怎么过|他怎么想问题).*$", re.M)
CN_NUM_HEAD = re.compile(r"^##\s+[一二三四五六七八九十]+、", re.M)


class Report:
    def __init__(self):
        self.rows = []

    def add(self, mark, name, msg, fix=""):
        self.rows.append((mark, name, msg, fix))

    def dump(self, strict=False):
        for mark, name, msg, fix in self.rows:
            print(f"  {mark} {name}：{msg}")
            if fix and mark != OK:
                print(f"      → {fix}")
        bad = sum(1 for r in self.rows if r[0] == BAD)
        warn = sum(1 for r in self.rows if r[0] == WARN)
        print("-" * 56)
        if bad:
            print(f"{bad} 项必须修（✗），{warn} 项提醒（!）。纪律未过；修完再跑。")
        elif warn:
            print(f"纪律通过，{warn} 项提醒。静态检查不证明事实真实或洞见有效。")
        else:
            print("纪律全过。静态检查不证明事实真实、洞见有效或真人质量，需另行验证。")
        return 1 if bad or (strict and warn) else 0


def split_appendix(text, title=r"^##\s*附录\s*A"):
    m = re.search(title, text, re.M)
    if not m:
        return text, ""
    return text[:m.start()], text[m.start():]


def check_xref(rep, body, appendix):
    """① 正文锚点 ↔ 附录 A 1:1 映射、悬空编号"""
    body_e = set(E_MARK.findall(body))
    app_e = set(E_MARK.findall(appendix))
    missing = sorted(body_e - app_e, key=lambda x: int(x[1:]))
    if missing:
        rep.add(BAD, "证据映射", "正文锚点在附录 A 缺失：" + "、".join(missing), "补齐附录条目或删掉悬空锚点")
    elif not appendix:
        rep.add(BAD, "证据映射", "未找到「附录 A｜证据索引」", "按 report-template 补附录 A 六列表")
    elif not body_e:
        rep.add(WARN, "证据映射", "正文未出现任何 [E##] 锚点", "关键判断段末应挂锚点；纯叙述报告可说明例外")
    else:
        rep.add(OK, "证据映射", f"正文 {len(body_e)} 个 E 码全部可在附录定位（附录 {len(app_e)} 条）")
    # 附录正文锚点数量密度：正文锚点远少于附录不算错（附录含背景/旁证），只提醒
    if appendix and body_e and len(body_e) < len(app_e) * 0.2:
        rep.add(WARN, "证据密度", f"正文仅引用 {len(body_e)}/{len(app_e)} 个附录条目", "正文未引用的条目视为背景/旁证；如属实可在附录阅读约定写明")


def check_inline_anchor(rep, body):
    """② 正文行内锚点为零 + 段末同行"""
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
        if m and re.search(r"[\u4e00-\u9fff]", m.group(1)):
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
    def cn2int(n):
        if n == "十":
            return 10
        if "十" in n:
            a, b = n.split("十")
            return (cn_map.get(a, 1) * 10) + (cn_map.get(b, 0) if b else 0)
        return cn_map.get(n, -1)
    cn_map = {"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9}
    if nums:
        idx = [cn2int(n) for n in nums]
        if any(i < 0 for i in idx):
            rep.add(WARN, "分节编号", "中文数字节编号无法解析", "用「一、二、…、十、十一、」规范写法")
        else:
            gaps = [i for i in range(1, len(idx)) if idx[i] != idx[i-1] + 1]
            if gaps:
                rep.add(WARN, "分节编号", f"中文数字节编号有跳号/重复（{nums[:6]}…）", "删可选节后重新连续编号，不留空号")
            else:
                rep.add(OK, "分节编号", f"{len(nums)} 个中文数字主节连续")
    else:
        rep.add(WARN, "分节编号", "未发现中文数字主节", "报告模板要求主节中文数字连续编号")


def _table_rows(section):
    rows = []
    for line in section.split("\n"):
        st = line.strip()
        if st.startswith("|") and not re.match(r"^\|[\s\-:|]+\|$", st):
            rows.append([c.strip() for c in st.strip("|").split("|")])
    return rows


def check_delta_ledger(rep, text):
    """⑤ 基线—增量账本必写：表存在、基线逐项列全、判定列、推翻≥1"""
    m = re.search(r"^##\s*[一二三四五六七八九十]+、\s*基线与增量账本", text, re.M)
    if not m:
        rep.add(BAD, "增量账本", "缺少「基线与增量账本」必写节（旧「简报勘误（有则写）」不合格）", "按 P0-1 补三列表：基线说法｜一手材料显示｜判定与证据")
        return
    nxt = re.search(r"^##\s+", text[m.end():], re.M)
    sec = text[m.start(): m.end() + (nxt.start() if nxt else len(text))]
    rows = [r for r in _table_rows(sec) if r and r[0] not in ("基线说法（逐项点名）", "基线说法（简报/旧报告/调研前印象，逐项点名）", "基线说法（逐项点名）")]
    data = [r for r in rows if any(k in r[0] for k in ("简报", "旧报告", "调研前", "先验"))]
    if len(data) < 3:
        rep.add(WARN, "增量账本", f"账本仅 {len(data)} 条基线行（须逐项列全可过时断言；基线少时写明基线项总数上限，不凑数）", "补齐逐项核对的基线条目")
    else:
        rep.add(OK, "增量账本", f"{len(data)} 条基线行")
    # 判定列
    verdicts = [c for r in data for c in r[1:] if re.search(r"推翻|加深|新增|证实|保持", c)]
    if data and not verdicts:
        rep.add(BAD, "增量账本", "判定列缺失（无推翻/加深/新增/证实/保持字样）", "每行判定列写明判定与 [E##]")
    # 推翻至少一行，或逐项说明无推翻
    has_overturn = any("推翻" in c for c in verdicts)
    no_overturn_note = bool(re.search(r"逐项核对.{0,12}无推翻|无.{0,4}推翻", sec))
    if data and not has_overturn and not no_overturn_note:
        rep.add(WARN, "增量账本", "无「推翻」行，也未逐项说明为何无推翻", "补一条推翻，或写明逐项核对后无推翻及各基线结论")
    # 禁止孤立"勘误：无"
    if re.search(r"(?<!禁止)(?<!无孤立的)勘误[：:]\s*无", text):
        rep.add(BAD, "增量账本", '出现孤立的"勘误：无"', "改为逐项列出核对过的基线及结论")
    # 基线列点名三类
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
    has_sec = bool(re.search(r"^##\s*[一二三四五六七八九十]+、\s*他人的评价与批评", text, re.M))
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
    """P1-1：结论节锚点指向 C/D 级且未标「仅作旁证」→ WARN"""
    cm = re.search(r"^##\s*[一二三四五六七八九十]+、\s*先看结论", body, re.M)
    if not cm:
        return
    nxt = re.search(r"^##\s+", body[cm.end():], re.M)
    csec = body[cm.start(): cm.end() + (nxt.start() if nxt else len(body))]
    concl_e = set(E_MARK.findall(csec))
    if not concl_e:
        return
    # 附录表中按 E 号收集限制列文本
    low = []
    for line in appendix.split("\n"):
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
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


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="机检知微蒸馏报告的交付纪律；不查事实真伪与洞见质量。")
    ap.add_argument("target", help="报告 markdown 路径")
    ap.add_argument("--strict", action="store_true", help="把 WARN 也当失败退出")
    args = ap.parse_args(argv)
    p = Path(args.target)
    if not p.is_file():
        print(f"✗ 找不到 {p}")
        return 2
    text = p.read_text(encoding="utf-8", errors="replace")
    body, appendix = split_appendix(text)
    rep = Report()
    check_xref(rep, body, appendix)
    check_inline_anchor(rep, body)
    check_meta(rep, text)
    check_headings(rep, text)
    check_delta_ledger(rep, text)
    check_criticism(rep, text)
    check_validation(rep, text)
    check_attribution(rep, text)
    check_conclusion_evidence(rep, body, appendix)
    print(f"机检报告：{p.name}")
    print("-" * 56)
    return rep.dump(strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
