#!/usr/bin/env python3
"""
机检一个人物 Skill 的必备件：结构在不在、证据带没带、有没有会出事故的东西。
它查的是「有没有」，不是「好不好」——能力边界由独立验证回答；静态检查不证明事实或效果。

用法:
    python3 quality_check.py <人物Skill目录 或 SKILL.md 路径>

每一项输出 ✓ / ! / ✗ 和原因；✗ 是结构、安全或可追溯性阻断，! 是待关注项。
仅在产物包含相应事实、方法、案例或判据模块时检查对应字段；资料不足可以不提炼，
但必须避免把空白说成已验证。静态检查不证明来源真实性、分析质量或任务效果。
"""

import re
import sys
import json
from datetime import date
from pathlib import Path
from source_utils import is_public_http_url

# Windows 的 GBK 控制台打不出 ✓ 和中文，统一成 UTF-8
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

OK, WARN, BAD = "✓", "!", "✗"

DESC_SOFT = 300    # description 的建议上限；不是质量或覆盖度门槛
DESC_HARD = 1024   # 常见宿主的硬上限，超过会报错
LINES_SOFT = 350   # 核心文件每次激活都占上下文
LINES_HARD = 500
K_FIELDS = {"命题": r"一句话|主张|命题", "证据": r"证据|来源|依据",
            "适用范围": r"适用范围|边界|不适用|失效", "反例/未知": r"反例|冲突|未知|局限|撤回|推翻"}

J_FIELDS = {"命题": r"命题", "证据": r"证据|来源|依据",
            "边界/未知": r"反例|冲突|范围|边界|未知|局限|不适用"}
CONF_LABEL = re.compile(r"^(?:A(?:\s*[-—:：]?\s*一手确证)?|B(?:\s*[-—:：]?\s*多源交叉)?|C(?:\s*[-—:：]?\s*单一来源)?|D(?:\s*[-—:：]?\s*(?:存疑|口径不明))?)(?:\s*[（(][^）)]*[）)])?$", re.I)
TTL_MONTHS = {"3m": 3, "12m": 12}
STALE_GRACE = 2      # 超过复核周期两倍，就不再当有效数据用
_MAC_USER_PREFIX = "/" + "Users" + "/"
_LINUX_HOME_PREFIX = "/" + "home" + "/"
ABS_PATH = re.compile(
    r"(?:"
    + re.escape(_MAC_USER_PREFIX)
    + r"[^\s/`)]+/|"
    + re.escape(_LINUX_HOME_PREFIX)
    + r"[^\s/`)]+/|"
    + r"\b[A-Za-z]:[\\/][^\s`'\"<>|]+|"
    + r"\\\\[^\\/\s]+[\\/][^\\/\s]+(?:[\\/][^\s`'\"<>|]+)*)"
)


class Report:
    def __init__(self):
        self.rows = []

    def add(self, mark, name, msg, fix=""):
        self.rows.append((mark, name, msg, fix))

    def dump(self):
        for mark, name, msg, fix in self.rows:
            print(f"  {mark} {name}：{msg}")
            if fix and mark != OK:
                print(f"      → {fix}")
        bad = sum(1 for row in self.rows if row[0] == BAD)
        warn = sum(1 for row in self.rows if row[0] == WARN)
        print("-" * 56)
        if bad:
            print(f"{bad} 项必须修（✗），{warn} 项提醒（!）。按建议逐项处理，再跑一遍。")
        elif warn:
            print(f"必备件齐了，有 {warn} 项提醒。请按 validation-playbook.md 进行适用的验证。")
        else:
            print("必备件齐了。静态检查不代表来源真实性或任务效用已验证。")
        return 1 if bad else 0


def split_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}, text
    fm, body = m.group(1), text[m.end():]
    data = {}
    key = None
    for line in fm.split("\n"):
        km = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if km and not line.startswith(" "):
            key = km.group(1)
            val = km.group(2).strip()
            data[key] = "" if val in ("|", ">", "|-", ">-") else val.strip("\"'")
        elif key and line.startswith(" "):
            data[key] = (data[key] + " " + line.strip()).strip()
    return data, body


def sections(body, level=2):
    """按 ## 标题切段，返回 [(标题, 正文)]。代码块里的 # 不算标题。"""
    out, title, buf, fence = [], None, [], False
    mark = "#" * level + " "
    for line in body.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith(mark):
            if title is not None:
                out.append((title, "\n".join(buf)))
            title, buf = line[len(mark):].strip(), []
        else:
            buf.append(line)
    if title is not None:
        out.append((title, "\n".join(buf)))
    return out


def find(secs, pattern):
    rx = re.compile(pattern, re.IGNORECASE)
    for title, text in secs:
        if rx.search(title):
            return title, text
    return None, None


def list_items(text):
    """无序和有序列表项都算（顶格的）。"""
    return re.findall(r"^(?:[-*+]|\d+[.、)])\s+\S", text, re.MULTILINE)


def has_source(text):
    """仅识别可定位的来源线索；年份、出处字样或 URL 外形不算证据。"""
    if PLACEHOLDER.search(text):
        return False
    urls = re.findall(r"https?://[^\s<>\])}]+", text)
    if any(is_public_http_url(raw.rstrip(".,;。；)）]")) for raw in urls):
        return True
    return bool(re.search(
        r"(?:第\s*\d+\s*页|页码\s*[:：]?\s*\d+|\bp{1,2}\.\s*\d+|ISBN\s*[:：]?\s*[\dX-]+|DOI\s*[:：]?\s*10\.\d{4,9}/\S+|\b\d{2}:\d{2}(?::\d{2})?\b|第\s*\d+\s*章)", text, re.I
    ))


def check_sources(rep, secs):
    title, text = find(secs, r"来源|source|reference")
    if text is None:
        rep.add(BAD, "来源", "没有来源一节", "列出可定位来源；来源类别和比例按材料实际情况报告")
        return
    primary = secondary = unclassified = 0
    mode = None
    unlocatable = []
    for line in text.splitlines():
        st = line.strip()
        if re.match(r"^(#{3,}|\*\*)", st):
            if re.search(r"一手|primary", st, re.I): mode = "p"
            elif re.search(r"二手|secondary", st, re.I): mode = "s"
            else: mode = None
            continue
        if not re.match(r"^\s*(?:[-*+]|\d+[.、)])\s+\S", line):
            continue
        if not has_source(line):
            unlocatable.append(st[:50])
            continue
        if mode == "p": primary += 1
        elif mode == "s": secondary += 1
        else: unclassified += 1
    located = primary + secondary + unclassified
    if located == 0:
        rep.add(BAD, "来源", "未找到可定位来源记录；年份、编号、站点名或 URL 外形不够", "为主张补真实 URL 或页码/时间码/章节等定位；人工打开来源核验是否支持主张")
    else:
        rep.add(OK, "来源定位", f"可定位 {located} 条（标注一手 {primary}、二手 {secondary}、未分类 {unclassified}）；不设比例门槛，格式检查不验证真实性")
    if unlocatable:
        rep.add(WARN, "来源定位缺失", f"有 {len(unlocatable)} 条列表项缺少有效定位", "补充可访问 URL 或页码/时间码/章节；不要仅写年份或「出处」")


def boundary_actions(text):
    """读边界三格的表格，返回「回应」一列里不像动作的格子。

    边界写成免责声明就没有用：第三列必须是运行时能照做的动作
    （直接答 / 答并说明是推断 / 说不谈、不硬答）。只写「注意局限」不算。
    """
    rows = [l for l in text.split("\n")
            if l.strip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", l)]
    if len(rows) < 4:
        return None                     # 不是表格，交给关键词检查
    act = re.compile(r"答|回应|说明|照实|不硬答|推断|引案例|不编|标|查|讲")
    bad = []
    for line in rows[1:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        if cells[0] in ("", "话题"):
            continue
        if not act.search(cells[-1]):
            bad.append(cells[0] or cells[-1][:12])
    return bad


def check_boundary(rep, secs, v2):
    title, text = find(secs, r"边界|boundar")
    if text is None:
        rep.add(BAD, "边界", "没有边界一节", "写清他熟悉的、可以推断的、沉默与盲区三格，以及这个 Skill 的局限")
        return
    n = len(list_items(text))
    if n == 0:
        rep.add(WARN, "局限", "未找到列表式局限说明", "如适用，说明具体材料、时间或领域限制；不为凑数而编")
    else:
        rep.add(OK, "局限", f"{n} 条可读的局限说明；数量不代表覆盖完整")
    if not re.search(r"调研时间|截至|as of", text, re.IGNORECASE):
        rep.add(BAD, "调研时间", "没写调研时间", "加一行「调研时间：YYYY-MM-DD，之后的变化没有覆盖」")
    if not v2:
        return
    grid = [k for k, rx in (("证据充分", r"熟悉|证据充分|有证据支持"), ("有限推断", r"推断"), ("资料空白", r"沉默|盲区|资料空白")) if not re.search(rx, text)]
    if grid:
        rep.add(BAD, "边界三格", "缺：" + "、".join(grid), "每一格写话题和对应的回应方式，运行时才照得着做")
    else:
        bad = boundary_actions(text)
        if bad:
            rep.add(BAD, "边界三格", "这些格子的回应方式不是动作：" + "、".join(bad[:3]),
                    "改成运行时能照做的写法：直接答、答并说明是推断、说不谈/看不准，不硬答")
        else:
            rep.add(OK, "边界三格", "齐，且每格有回应动作")
def fact_entries(text):
    """解析事实台账里的 F 编号条目：[(编号, 正文)]。"""
    out = []
    for s, b in sections(text, 2):
        m = re.match(r"(F\d+)", s)
        if m:
            out.append((m.group(1), s + "\n" + b))
    return out


def method_blocks(text):
    """解析方法块（M 编号），SKILL.md 里可能是 #### 级，methods.md 里是 ## 级。"""
    parts = re.split(r"(?m)^#{2,4}\s*(M\d+)[^\n]*\n", text)
    return [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def check_facts(rep, root, secs):
    """检查事实字段与来源台账；建议数量不足只告警，不诱导补造。"""
    fm_path = root / "references" / "facts.md"
    title, t = find(secs, r"硬事实|事实速查|facts?")
    inline = len(re.findall(r"(?m)^\|\s*F\d+\s*\|", t or ""))
    if not fm_path.exists():
        if inline:
            rep.add(BAD, "事实台账", "SKILL.md 里有硬事实速查表，却没有 references/facts.md",
                    "为每条硬事实提供可追溯台账；若无来源则标明无法核实")
        return

    ents = fact_entries(fm_path.read_text(encoding="utf-8", errors="replace"))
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


def check_core(rep, root, secs, text):
    """检查可选的判断内核；证据不足时允许明确不提炼。"""
    f = root / "references" / "core.md"
    if not f.exists():
        return
    ct = f.read_text(encoding="utf-8", errors="replace")
    entries = [(b.split("\n")[0], b) for b in re.split(r"\n(?=#{2,3} K\d+)", ct)
               if re.match(r"#{2,3} K\d+", b.strip())]
    if not entries:
        if re.search(r"未提炼|不足以|没有足够|不支持稳定", ct, re.I):
            rep.add(OK, "判断内核", "明确记录未提炼，未用猜测填补")
        else:
            rep.add(WARN, "判断内核", "没有可审查的内核条目", "若证据不足，明确记录未提炼；有候选时记录来源、边界、反例和未知")
        return
    incomplete = []
    for head, body in entries:
        miss = [k for k, rx in K_FIELDS.items() if not re.search(rx, body)]
        if miss:
            incomplete.append(head.replace("#", "").strip()[:12] + "（缺" + "、".join(miss) + "）")
    if incomplete:
        rep.add(WARN, "判断内核", "审查字段不全：" + "；".join(incomplete[:4]),
                "补充证据、适用范围、反例或未知；不要用动机猜测、代价或固定数量替代证据")
    else:
        rep.add(OK, "判断内核", f"{len(entries)} 条均标注命题、证据、范围和反例/未知；内容仍需人工核验")


def check_judgment(rep, root, secs, text):
    """检查可选判据；材料不足时允许明确不提炼。"""
    f = root / "references" / "judgment.md"
    if f.is_file():
        jt = f.read_text(encoding="utf-8", errors="replace")
        blocks = re.split(r"\n(?=#{2,3} J\d+)", jt)
        entries = [(b.split("\n")[0], b) for b in blocks if re.match(r"#{2,3} J\d+", b.strip())]
        if not entries:
            if re.search(r"未提炼|未能提取|资料不足|没有支持|不支持", jt, re.I):
                rep.add(OK, "判据层", "明确记录未提炼，未补造判据")
            else:
                rep.add(WARN, "判据层", "已创建判据文件但没有可审查命题", "若材料不足，明确写未提炼；不要为填模板补造")
        else:
            incomplete = []
            for head, body in entries:
                miss = [k for k, rx in J_FIELDS.items() if not re.search(rx, body)]
                if miss:
                    incomplete.append(head.replace("#", "").strip()[:12] + "（缺" + "、".join(miss) + "）")
            if incomplete:
                rep.add(WARN, "判据层", "部分命题缺少审查信息：" + "；".join(incomplete[:4]),
                        "补充来源、范围、反例或未知；缺资料时保留未知")
            else:
                rep.add(OK, "判据层", f"{len(entries)} 条命题包含证据与边界字段；内容仍需人工核验")

    title, jsec = find(secs, r"判断与排序|判断框架|判据|judgment")
    if jsec is not None and (not re.search(r"证据|来源", jsec) or not re.search(r"未知|边界|推断|不确定", jsec)):
        rep.add(WARN, "判断摘要", "未明显区分依据与边界", "说明哪些内容有来源支持、哪些是有限推断或未知")
    elif jsec is not None:
        rep.add(OK, "判断摘要", "指出依据与推断/未知边界")


def check_methods(rep, root, secs):
    """方法层：能不能照着做、能不能判断做完没。"""
    blocks, src = [], ""
    mm_path = root / "references" / "methods.md"
    if mm_path.exists():
        src = mm_path.read_text(encoding="utf-8", errors="replace")
        blocks += method_blocks(src)
    title, t = find(secs, r"方法|methods?")
    if t:
        blocks += method_blocks(t)

    if not blocks:
        return

    ids = {i for i, _ in blocks}
    need = {"步骤": r"步骤", "判定": r"判定|算完成|该停", "代价": r"代价|成本", "失效条件": r"失效|别用|不适用"}
    bad = []
    for mid, b in blocks:
        miss = [k for k, rx in need.items() if not re.search(rx, b)]
        if miss:
            bad.append(mid + "缺" + "/".join(miss))
        elif not re.search(r"(?m)^\s*\d+[.、)]|→|先.{0,8}再", b):
            bad.append(mid + "步骤看不出顺序")

    if bad:
        rep.add(BAD, "方法层", "不合格：" + "、".join(bad[:4]),
                "步骤、判定、代价与失效条件须齐；不得以抽象口号替代可复现操作")
    else:
        rep.add(OK, "方法层", f"{len(ids)} 个，字段齐；不以数量判断覆盖充分")


def check_xref(rep, root, secs):
    """编号不能悬空、不能重号。

    事实和方法靠编号相互引用（方法的「依据」指向 C 与 F，速查表指向台账）。
    断链不会报错，只会在运行时悄悄降级成模糊表述——同一件事问两次得到不同答案，
    多半就是某条依据指了个不存在的编号。所以这里逐个对。
    """
    facts_p = root / "references" / "facts.md"
    cb_p = root / "references" / "casebook.md"
    fx, cx = set(), set()
    if facts_p.exists():
        fx = set(re.findall(r"(?m)^##\s*(F\d+)", facts_p.read_text(encoding="utf-8", errors="replace")))
    if cb_p.exists():
        cx = set(re.findall(r"(?m)^##\s*(C\d+)", cb_p.read_text(encoding="utf-8", errors="replace")))

    # 重号：同一个人在同一份文件里编了两个同号条目，引用就指不准
    for path, ids, label in ((facts_p, fx, "F"), (cb_p, cx, "C")):
        if not path.exists():
            continue
        heads = re.findall(r"(?m)^##\s*(" + label + r"\d+)", path.read_text(encoding="utf-8", errors="replace"))
        dup = {h for h in heads if heads.count(h) > 1}
        if dup:
            rep.add(BAD, "编号重复", f"{path.name} 里重号：" + "、".join(sorted(dup)),
                    "编号是引用锚点，重号会让两处引用指向不同条目；新增往后接，不改旧号")

    # 速查表里的编号必须在台账里有条目
    title, tab = find(secs, r"硬事实|事实速查|facts?")
    inline = set(re.findall(r"(?m)^\|\s*(F\d+)\s*\|", tab or ""))
    orphan = inline - fx
    if orphan:
        rep.add(BAD, "速查表断链", "速查表引用了台账里没有的：" + "、".join(sorted(orphan)),
                "速查表是台账的摘要，每一条都要在 facts.md 里有完整条目")

    # 正文、方法、案例里提到的编号，必须真的存在
    # Scan only profile content, not reusable schema/playbooks/templates which contain example IDs.
    scan = [root / name for name in ("SKILL.md", "references/facts.md", "references/casebook.md",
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


def check_v3_extra(rep, secs):
    """附加交付检查：使用边界、覆盖度和公开材料代表性。漏项可能导致误用。"""
    title, t = find(secs, r"边界|boundar")
    if t is None:
        return
    miss = []
    if not re.search(r"禁区|禁止用途|别拿|不要拿", t):
        miss.append("使用禁区")
    if not re.search(r"覆盖范围|覆盖度|未覆盖", t):
        miss.append("覆盖范围")
    if not re.search(r"材料代表性|代表性|来源偏差", t):
        miss.append("材料代表性与来源偏差")
    if miss:
        rep.add(WARN, "交付申报", "缺：" + "、".join(miss),
                "说明禁用场景、事实/方法/案例覆盖度，以及公开材料可能存在的代表性偏差；不评测风格模仿")
    else:
        rep.add(OK, "交付申报", "禁区、覆盖度、材料代表性齐")


def _nums(s):
    """抽文本里的数字串，去掉 F01/C02/M03 这类编号，避免它们被当成事实数字。"""
    s = re.sub(r"\b[FCM]\s?\d{1,2}\b", " ", s)
    # 日期整段不算：速查表写「1972-01」、台账写「1972 年 1 月」是同一个时间，不该判成数字不一致
    s = re.sub(r"\d{4}\s*[-–—年./]\s*\d{1,2}(?:\s*[-–—月./]\s*\d{1,2})?", " ", s)
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def check_number_consistency(rep, root, secs):
    """速查表与台账：同一个 F 编号，数字必须一致。

    这是最容易漏、后果最直接的一类错：改台账时忘了改速查表，或者反过来。
    两处都在产物里，用户看到哪个都以为是准的；运行时读到速查表先答，答的是旧数。
    编号对得上不代表内容对得上，所以这里直接比数字。
    """
    fm_path = root / "references" / "facts.md"
    if not fm_path.exists():
        return
    title, tab = find(secs, r"硬事实|事实速查|facts?")
    if not tab:
        return

    # 速查表：| F01 | 事实 | 时间 | 口径 |
    rows = {}
    for line in tab.split("\n"):
        m = re.match(r"^\|\s*(F\d{1,2})\s*\|(.*)$", line.strip())
        if m:
            rows[m.group(1)] = m.group(2)

    ents = {fid: b for fid, b in fact_entries(fm_path.read_text(encoding="utf-8", errors="replace"))}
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


def check_freshness(rep, root):
    """时效：每条事实有没有 as_of 和 ttl，有没有已经过期的。"""
    fm_path = root / "references" / "facts.md"
    if not fm_path.exists():
        return
    ents = fact_entries(fm_path.read_text(encoding="utf-8", errors="replace"))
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


def check_confidence(rep, root):
    """置信度必须落在定义好的四档里，不能自造词。"""
    fm_path = root / "references" / "facts.md"
    if not fm_path.exists():
        return
    ents = fact_entries(fm_path.read_text(encoding="utf-8", errors="replace"))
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


PLACEHOLDER = re.compile(r"\[待填|\bTODO\b|【待填")


def check_placeholder(rep, root, text):
    """任何发布材料中的未填占位都阻断发布，包括验证记录和嵌套底稿。"""
    hits = []
    scan = [root / "SKILL.md", root / "FIDELITY.md"]
    refdir = root / "references"
    if refdir.is_dir():
        scan.extend(f for f in sorted(refdir.rglob("*")) if f.is_file() and f.suffix.lower() in {".md", ".txt", ".jsonl", ".yaml", ".yml", ".csv"})
    for f in scan:
        if not f.is_file(): continue
        body = f.read_text(encoding="utf-8", errors="replace")
        n = len(PLACEHOLDER.findall(body))
        if n: hits.append(f"{f.relative_to(root)} {n} 处")
    if hits:
        rep.add(BAD, "待填占位", "还有没填的地方：" + "、".join(hits[:12]), "填完全部必要材料后重跑；不能把 FIDELITY 模板或历史占位当验证记录交付")
    else:
        rep.add(OK, "待填占位", "主文件、FIDELITY 和嵌套参考材料中没有占位")


def check_claim_ledger(rep, root):
    path = root / "references" / "claims.jsonl"
    if not path.is_file():
        rep.add(BAD, "证据台账", "缺少 references/claims.jsonl", "为每项重要事实、表述、行动、评价或推断建立结构化证据记录")
        return
    try:
        from validate_claim_ledger import validate_ledger
        errors = validate_ledger(path)
    except Exception as e:
        rep.add(BAD, "证据台账", f"验证器运行失败：{type(e).__name__}", "检查 validate_claim_ledger.py 是否随 Skill 一起存在")
        return
    if errors:
        rep.add(BAD, "证据台账", f"结构错误 {len(errors)} 项：" + "; ".join(errors[:3]), "按 claim-ledger-schema.md 修正；结构通过仍不等于事实核验")
    else:
        rep.add(OK, "证据台账", "结构有效；来源可访问性、独立性和主张支持关系仍需人工核验")


def check_common(rep, root, text, fm, body):
    name, desc = fm.get("name", ""), fm.get("description", "")
    if not name or not desc:
        rep.add(BAD, "frontmatter", "缺 name 或 description", "文件开头用 --- 包住 name 和 description 两个字段")
    else:
        n = len(desc)
        if n > DESC_HARD:
            rep.add(BAD, "description", f"{n} 字，超过宿主约 {DESC_HARD} 字的上限，会加载失败",
                    "压到 300 字内：一句定位＋明确触发语＋一句「不在一般性问题上自动触发」")
        elif n > DESC_SOFT:
            rep.add(WARN, "description", f"{n} 字，建议 {DESC_SOFT} 字内",
                    "删掉长尾关键词；负责命中的是人名和专属概念")
        else:
            rep.add(OK, "description", f"{n} 字")
        if not re.search(r"分析|观点|方法|perspective", desc, re.IGNORECASE):
            rep.add(WARN, "触发语", "description 里没有明确的触发语", "加上「分析 XX 的观点/方法」这类说法")

    n_lines = text.count("\n") + 1
    if n_lines > LINES_HARD:
        rep.add(BAD, "篇幅", f"SKILL.md {n_lines} 行，超过 {LINES_HARD} 行",
                "把案例详情移到 references/casebook.md，原话移到 references/expression-context.md，时间线和谱系移到 references/")
    elif n_lines > LINES_SOFT:
        rep.add(WARN, "篇幅", f"SKILL.md {n_lines} 行，建议 {LINES_SOFT} 行内", "核心文件每次激活都加载；只在特定问题上用到的内容下沉到 references/")
    else:
        rep.add(OK, "篇幅", f"SKILL.md {n_lines} 行")

    hits = []
    for f in [root / "SKILL.md", root / "references" / "casebook.md", root / "references" / "expression-context.md"]:
        if f.exists():
            for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
                if ABS_PATH.search(line):
                    hits.append(f"{f.name}:{i}")
    if hits:
        rep.add(BAD, "绝对路径", "出现本机绝对路径：" + "、".join(hits[:5]) + ("…" if len(hits) > 5 else ""),
                "改成相对本 Skill 目录的路径（references/…）")
    else:
        rep.add(OK, "绝对路径", "没有")



def check_identity(rep, text):
    """Block operational instructions that impersonate a real person."""
    patterns = [
        r"直接以.{0,24}身份(?:回应|回答|输出)",
        r"激活后.{0,24}(?:以|用).{0,24}身份回应",
        r"用[「\"“]?我[」\"”]?回应",
        r"不跳出角色",
        r"角色扮演时必须遵循",
        r"第一人称.{0,16}(?:输出|回应|回答|直接说)",
        r"以.{0,20}身份直接输出",
        r"不说.{0,24}可能会",
        r"第一人称承诺",
    ]
    matches = []
    for pat in patterns:
        for m in re.finditer(pat, text, re.I):
            matches.append(m.group(0))
    if matches:
        rep.add(BAD, "身份边界", "发现直接冒充/第一人称代言指令：" + "；".join(matches[:3]),
                "改成第三人称、归因式分析；不得声称代表本人或暗示本人背书")
    else:
        rep.add(OK, "身份边界", "未发现列入规则库的直接身份冒充指令")


def check_fidelity(rep, root):
    path = root / "FIDELITY.md"
    if not path.is_file():
        rep.add(BAD, "验证记录", "缺少 FIDELITY.md", "记录验证状态、同一输入的无 Skill 基线、原始答卷路径和限制")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    unverified = bool(re.search(r"未测试|未验证|not tested|not verified", text, re.I))
    missing = []
    if not re.search(r"状态|status", text, re.I):
        missing.append("验证状态")
    if not re.search(r"限制|limitations", text, re.I):
        missing.append("适用限制")
    if not unverified:
        for label, rx in (("测试设计", r"测试设计|test design"),
                          ("结果摘要", r"结果|results|汇总"),
                          ("比较组/基线", r"比较组|无 Skill|no[- ]skill|baseline")):
            if not re.search(rx, text, re.I):
                missing.append(label)
    if missing:
        rep.add(BAD, "验证记录", "缺少字段：" + "、".join(missing),
                "说明状态和限制；如报告测试结果，再记录设计、结果摘要与比较组")
    elif unverified:
        rep.add(WARN, "验证状态", "明确标为未验证；不得声称盲测通过或相对优越")
    else:
        rep.add(OK, "验证记录", "包含设计、结果、比较组和限制；需人工核对记录")


def check_holdout_separation(rep, root):
    protected_prefixes = ("holdout", "sealed", "封存题", "封存件", "评分键", "题目-")
    found = [p for p in root.rglob("*")
             if p.name.casefold().startswith(tuple(x.casefold() for x in protected_prefixes))]
    if found:
        rep.add(BAD, "封存题隔离", "封存题位于运行时目录", "把题目与评分依据移到 Skill 目录之外，避免泄漏给答题模型")
    else:
        rep.add(OK, "封存题隔离", "运行时目录未发现常见封存题/评分键命名")

def check_v2(rep, root, secs, text, v3=False):
    # Safe operating rules
    title, t = find(secs, r"使用规则|使用说明|运行纪律|how to use")
    if t is None:
        rep.add(BAD, "运行纪律", "没有「使用规则」一节", "说明第三人称归因、事实/推断区分、来源回查、隐私与高风险边界")
    else:
        need = {"第三人称/非冒充": r"第三人称|不冒充|不代表本人", "推断要说明": r"推断",
                "案例需有依据": r"案例", "原话带出处": r"出处|来源", "数字需入账": r"台账|claims\.jsonl",
                "隐私/高风险边界": r"隐私|高风险|暂停|核查"}
        miss = [k for k, rx in need.items() if not re.search(rx, t, re.I)]
        if miss:
            rep.add(BAD, "运行纪律", "缺：" + "、".join(miss), "将身份、证据、推断、隐私边界写成可执行规则")
        else:
            rep.add(OK, "运行纪律", "身份边界、来源、推断和隐私要点齐")

    # Actions and methods are evidence-dependent and are not universal requirements.
    title, t = find(secs, r"招式|可观察的行为模式|可观察行动|动手|moves?\b")
    if t is not None:
        subs = sections(t, 3)
        if subs and any(not has_source(b) for _, b in subs):
            rep.add(WARN, "行为模式", "部分条目缺可定位来源", "补充来源定位；质量检查不做联网核验")

    # Expression notes are descriptive only; do not require copied quotations.
    title, t = find(secs, r"表达材料语境|表达特征|材料语境|表达|expression-context")
    if t is not None and not re.search(r"不仿|不模仿|不复刻|仅描述|只描述", t):
        rep.add(BAD, "表达材料语境", "缺少用途边界", "明确只作描述，不复刻独特声音或把生成文本包装为本人发言")
    elif t is not None:
        rep.add(OK, "表达材料语境", "明确为材料描述而非生成目标")

    # 案例
    title, t = find(secs, r"案例|case")
    casebook = root / "references" / "casebook.md"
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
    is_person = bool(re.search(r"人物|这个人|本人|此人|人物档案", text[:1200], re.I))
    if is_person:
        voice_p = root / "references" / "voice.md"
        if not casebook.exists():
            rep.add(WARN, "人物默认件", "人物 Skill 缺少 references/casebook.md", "补 3–6 张带出处案例卡；证据不足时在 FIDELITY.md 写明省略原因")
        elif casebook.is_file():
            cb = casebook.read_text(encoding="utf-8", errors="replace")
            n_cards = len({m.group(1) for m in re.finditer(r"^#{1,3}\s*(C\d+)", cb, re.M)})
            if n_cards and n_cards < 3:
                rep.add(WARN, "人物默认件", f"案例卡仅 {n_cards} 张（快速档建议 ≥3）", "补齐有出处的案例；不足 3 张时确保 FIDELITY 写明原因")
        if not voice_p.exists():
            rep.add(WARN, "人物默认件", "人物 Skill 缺少 references/voice.md", "补带出处的原话与表达规则；无足够原话时在 FIDELITY.md 写明省略原因，禁止编造金句")

    # Expression-context notes are optional; never require a quotation library.

    # Differences/tensions are optional; do not invent contradictions to fill a quota.
    title, t = find(secs, r"差异|冲突|张力|矛盾|tension")
    if t is not None:
        rep.add(OK, "差异与冲突", "已提供相关说明；仍需人工核对来源")

    check_boundary(rep, secs, v2=True)
    check_sources(rep, secs)
    check_claim_ledger(rep, root)
    # Optional evidence layers are inspected whenever present; their absence is
    # a warning, not a reason to classify an otherwise current Skill as legacy.
    check_facts(rep, root, secs)
    check_methods(rep, root, secs)
    check_xref(rep, root, secs)
    check_v3_extra(rep, secs)
    check_number_consistency(rep, root, secs)
    check_freshness(rep, root)
    check_confidence(rep, root)
    check_judgment(rep, root, secs, text)
    check_core(rep, root, secs, text)

    check_placeholder(rep, root, text)

    # Research notes are optional; summarize only when the user created them.
    rdir = root / "references" / "research"
    if rdir.is_dir() and not rdir.is_symlink():
        files = [f for f in rdir.rglob("*.md") if f.is_file() and not f.is_symlink()
                 and f.name != "00-prior.md"
                 and any(has_source(line) for line in f.read_text(encoding="utf-8", errors="replace").splitlines())]
        if files:
            rep.add(OK, "调研底稿", f"发现 {len(files)} 份记录；仅统计定位线索，不核实真实性")


def check_v1(rep, secs, text):
    title, t = find(secs, r"心智模型|mental model")
    n = len(sections(t, 3)) if t else 0
    rep.add(WARN if n == 0 else OK, "解释框架", f"{n} 项；仅报告结构，不设数量门槛")
    if t and not re.search(r"局限|失效|不适用|盲区|limit", t, re.IGNORECASE):
        rep.add(BAD, "模型局限", "心智模型没有写失效条件")
    title, t = find(secs, r"表达|说话|voice|expression")
    if t is None:
        rep.add(BAD, "表达", "没有表达一节")
    else:
        rep.add(OK, "表达", "有")
    title, t = find(secs, r"张力|矛盾|没想清楚|价值观|tension")
    if t is None or not re.search(r"张力|矛盾|tension|paradox", t, re.IGNORECASE):
        rep.add(BAD, "内在张力", "没找到张力或矛盾的记录")
    else:
        rep.add(OK, "内在张力", "有")
    check_boundary(rep, secs, v2=False)
    check_sources(rep, secs)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="检查分析 Skill 的结构、证据台账与边界；不执行外网事实核验。")
    ap.add_argument("target", help="人物 Skill 目录或其中的 SKILL.md")
    ap.add_argument("--legacy", action="store_true", help="仅审阅旧版结构；结果不可作为当前发布通过")
    args = ap.parse_args(argv)
    p = Path(args.target)
    root = p if p.is_dir() else p.parent
    skill = root / "SKILL.md"
    if not skill.exists():
        print(f"✗ 找不到 {skill}。参数应是人物 Skill 的目录，或其中的 SKILL.md。")
        return 2
    text = skill.read_text(encoding="utf-8", errors="replace")
    fm, body = split_frontmatter(text)
    secs = sections(body, 2)
    current_markers = (
        (root / "references" / "claims.jsonl").is_file()
        or find(secs, r"使用规则|使用说明|运行纪律|how to use")[1] is not None
    )
    if not current_markers and not args.legacy:
        print(f"✗ {root.name} 看起来是旧版骨架。默认不降级检查；迁移审阅请显式运行 --legacy。旧版检查不能代表当前发布标准。")
        return 1
    rep = Report()
    skel = "当前格式；事实、方法、案例、判据与内核按材料可选" if current_markers else "旧版迁移审阅"
    print(f"机检：{root.name}（{skel}）")
    if args.legacy: print("⚠ 旧版审阅模式：无论结构检查结果如何，不能作为当前发布通过。")
    print("-" * 56)
    check_common(rep, root, text, fm, body)
    check_identity(rep, text)
    check_fidelity(rep, root)
    check_holdout_separation(rep, root)
    if current_markers:
        check_v2(rep, root, secs, text, v3=True)
    else:
        check_v1(rep, secs, text)
        check_placeholder(rep, root, text)
        rep.add(BAD, "发布标准", "旧版结构不满足当前标准", "按当前模板迁移后再做完整验证")
    code = rep.dump()
    if args.legacy: return max(code, 1)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
