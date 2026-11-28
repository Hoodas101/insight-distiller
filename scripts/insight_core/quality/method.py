"""方法层：方法块、判断内核、判据。

这一层检查「能不能照着做、做完能不能判断」以及可选判断层的审查字段。
材料不足时允许明确记录未提炼——不提炼是合法状态，编造不是。
"""
from __future__ import annotations

import re

from insight_core.checks import BAD, OK, WARN
from insight_core.markdown import find_section
from insight_core.quality.context import Doc, read_reference

K_FIELDS = {"命题": r"一句话|主张|命题", "证据": r"证据|来源|依据",
            "适用范围": r"适用范围|边界|不适用|失效", "反例/未知": r"反例|冲突|未知|局限|撤回|推翻"}

J_FIELDS = {"命题": r"命题", "证据": r"证据|来源|依据",
            "边界/未知": r"反例|冲突|范围|边界|未知|局限|不适用"}


def method_blocks(text: str) -> list[tuple[str, str]]:
    """解析方法块（M 编号），SKILL.md 里可能是 #### 级，methods.md 里是 ## 级。"""
    parts = re.split(r"(?m)^#{2,4}\s*(M\d+)[^\n]*\n", text)
    return [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def check_methods(rep, doc: Doc) -> None:
    """方法层：能不能照着做、能不能判断做完没。"""
    blocks = []
    methods_text = read_reference(doc, "methods.md")
    if methods_text is not None:
        blocks += method_blocks(methods_text)
    title, t = find_section(doc.sections, r"方法|methods?")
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


def check_core(rep, doc: Doc) -> None:
    """检查可选的判断内核；证据不足时允许明确不提炼。"""
    ct = read_reference(doc, "core.md")
    if ct is None:
        return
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


def check_judgment(rep, doc: Doc) -> None:
    """检查可选判据；材料不足时允许明确不提炼。"""
    jt = read_reference(doc, "judgment.md", regular=True)
    if jt is not None:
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

    title, jsec = find_section(doc.sections, r"判断与排序|判断框架|判据|judgment")
    if jsec is not None and (not re.search(r"证据|来源", jsec) or not re.search(r"未知|边界|推断|不确定", jsec)):
        rep.add(WARN, "判断摘要", "未明显区分依据与边界", "说明哪些内容有来源支持、哪些是有限推断或未知")
    elif jsec is not None:
        rep.add(OK, "判断摘要", "指出依据与推断/未知边界")
