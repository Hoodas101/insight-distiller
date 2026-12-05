"""边界与交付申报：边界三格、局限、调研时间、禁区与覆盖度。

边界写成免责声明就没有用：第三列必须是运行时照得着做的动作。
"""
from __future__ import annotations

import re

from insight_core.checks import BAD, OK, WARN
from insight_core.markdown import find_section
from insight_core.quality.context import Doc


def list_items(text: str) -> list[str]:
    """无序和有序列表项都算（顶格的）。"""
    return re.findall(r"^(?:[-*+]|\d+[.、)])\s+\S", text, re.MULTILINE)


_GRID_HEADER = re.compile(r"话题|场景|领域|情境")


def _is_separator(cells: list[str]) -> bool:
    """分隔行：每格只由 - 与 : 组成（允许首尾缺竖线造成的空格）。"""
    solid = [c for c in cells if c]
    return bool(solid) and all(re.fullmatch(r":?-+:?", c) for c in solid)


def boundary_actions(text: str) -> tuple[list[str], list[str], int] | None:
    """读边界三格的表格。

    返回 (缺「回应方式」列的行, 第三列不像动作的格子, 数据行数)；
    不是三格表返回 None，由关键词检查兜底。三类问题各占一项：
    表结构缺列、列内容不合格、表本身没写满三行——混在一个列表里就分不清
    「表少了列」和「列写空了」，两列表曾因每行 `len(cells) < 3` 被整行跳过、
    `bad` 为空，最后报「✓ 齐，且每格有回应动作」。

    这里不用 markdown.table_rows：它按"整行只含 -:| 就丢掉"的规则过滤，
    会把分隔行当噪声删掉，无法区分"没有表格"与"表格写了但不满三行"。
    本函数要的是句法层面的表格探测，不是内容层面的行提取。
    """
    rows = [l for l in text.split("\n") if l.strip().startswith("|")]
    if not rows or not _GRID_HEADER.search(rows[0]):
        return None                     # 不是三格表，交给关键词检查
    act = re.compile(r"答|回应|说明|照实|不硬答|推断|引案例|不编|标|查|讲")
    missing: list[str] = []
    bad = []
    data = 0
    for line in rows[1:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if _is_separator(cells):
            continue                    # 少尾竖线或多一列的分隔行，都不是数据
        if cells[0] in ("", "话题"):
            continue                    # 重复表头
        data += 1
        if len(cells) < 3:
            missing.append(cells[0] or "（无话题）")
        elif not act.search(cells[-1]):
            bad.append(cells[0] or cells[-1][:12])
    return missing, bad, data


def check_boundary(rep, doc: Doc, v2: bool) -> None:
    """边界一节：局限、调研时间，当前格式还要查三格与回应动作。"""
    title, text = find_section(doc.sections, r"边界|boundar")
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
        result = boundary_actions(text)
        if result is None:
            rep.add(OK, "边界三格", "齐，且每格有回应动作")
        else:
            missing, bad, data = result
            if data < 3:
                rep.add(BAD, "边界三格", f"边界表只有 {data} 行数据，三格要各占一行",
                        "每格一行，最后写运行时照做得了的动作：直接答 / 答并说明是推断 / 说不谈，不硬答")
            elif missing:
                rep.add(BAD, "边界三格", "边界表缺「回应方式」列：" + "、".join(missing[:3]),
                        "第三列写运行时照做得了的动作：直接答 / 答并说明是推断 / 说不谈，不省这一列")
            elif bad:
                rep.add(BAD, "边界三格", "这些格子的回应方式不是动作：" + "、".join(bad[:3]),
                        "改成运行时能照做的写法：直接答、答并说明是推断、说不谈/看不准，不硬答")
            else:
                rep.add(OK, "边界三格", "齐，且每格有回应动作")


def check_delivery_claims(rep, doc: Doc) -> None:
    """交付申报：使用禁区、覆盖度、材料代表性。漏项可能导致误用。"""
    title, t = find_section(doc.sections, r"边界|boundar")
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
