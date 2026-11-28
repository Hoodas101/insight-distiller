"""必备件与安全底线：交付件形状、身份边界、验证记录、封存隔离、待填占位。

这些项与「材料提炼得好不好」无关，只回答两件事：该有的文件在不在，
有没有会直接造成事故的写法（冒充本人、封存题泄漏、绝对路径外泄）。
"""
from __future__ import annotations

import re

from insight_core.checks import BAD, OK, WARN
from insight_core.locators import PLACEHOLDER
from insight_core.quality.context import Doc, read_reference, reference

DESC_SOFT = 300    # description 的建议上限；不是质量或覆盖度门槛
DESC_HARD = 1024   # 常见宿主的硬上限，超过会报错
LINES_SOFT = 350   # 核心文件每次激活都占上下文
LINES_HARD = 500

# 拼出来而不是写整串，避免本仓库自己被「绝对路径」规则命中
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


def check_layout(rep, doc: Doc) -> None:
    """frontmatter、description、SKILL.md 篇幅、本机绝对路径。"""
    name, desc = doc.frontmatter.get("name", ""), doc.frontmatter.get("description", "")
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

    n_lines = doc.text.count("\n") + 1
    if n_lines > LINES_HARD:
        rep.add(BAD, "篇幅", f"SKILL.md {n_lines} 行，超过 {LINES_HARD} 行",
                "把案例详情移到 references/casebook.md，原话移到 references/expression-context.md，时间线和谱系移到 references/")
    elif n_lines > LINES_SOFT:
        rep.add(WARN, "篇幅", f"SKILL.md {n_lines} 行，建议 {LINES_SOFT} 行内", "核心文件每次激活都加载；只在特定问题上用到的内容下沉到 references/")
    else:
        rep.add(OK, "篇幅", f"SKILL.md {n_lines} 行")

    hits = []
    for f in [doc.root / "SKILL.md", reference(doc, "casebook.md"), reference(doc, "expression-context.md")]:
        if f.exists():
            for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
                if ABS_PATH.search(line):
                    hits.append(f"{f.name}:{i}")
    if hits:
        rep.add(BAD, "绝对路径", "出现本机绝对路径：" + "、".join(hits[:5]) + ("…" if len(hits) > 5 else ""),
                "改成相对本 Skill 目录的路径（references/…）")
    else:
        rep.add(OK, "绝对路径", "没有")


def check_identity(rep, doc: Doc) -> None:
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
        for m in re.finditer(pat, doc.text, re.I):
            matches.append(m.group(0))
    if matches:
        rep.add(BAD, "身份边界", "发现直接冒充/第一人称代言指令：" + "；".join(matches[:3]),
                "改成第三人称、归因式分析；不得声称代表本人或暗示本人背书")
    else:
        rep.add(OK, "身份边界", "未发现列入规则库的直接身份冒充指令")


def check_fidelity(rep, doc: Doc) -> None:
    """FIDELITY.md：状态、限制，以及（若报告了结果）设计、结果与比较组。"""
    path = doc.root / "FIDELITY.md"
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


def check_holdout(rep, doc: Doc) -> None:
    """封存题、评分键不得出现在运行时目录。"""
    protected_prefixes = ("holdout", "sealed", "封存题", "封存件", "评分键", "题目-")
    found = [p for p in doc.root.rglob("*")
             if p.name.casefold().startswith(tuple(x.casefold() for x in protected_prefixes))]
    if found:
        rep.add(BAD, "封存题隔离", "封存题位于运行时目录", "把题目与评分依据移到 Skill 目录之外，避免泄漏给答题模型")
    else:
        rep.add(OK, "封存题隔离", "运行时目录未发现常见封存题/评分键命名")


def check_placeholder(rep, doc: Doc) -> None:
    """任何发布材料中的未填占位都阻断发布，包括验证记录和嵌套底稿。"""
    hits = []
    scan = [doc.root / "SKILL.md", doc.root / "FIDELITY.md"]
    refdir = doc.root / "references"
    if refdir.is_dir():
        scan.extend(f for f in sorted(refdir.rglob("*")) if f.is_file() and f.suffix.lower() in {".md", ".txt", ".jsonl", ".yaml", ".yml", ".csv"})
    for f in scan:
        if not f.is_file():
            continue
        body = f.read_text(encoding="utf-8", errors="replace")
        n = len(PLACEHOLDER.findall(body))
        if n:
            hits.append(f"{f.relative_to(doc.root)} {n} 处")
    if hits:
        rep.add(BAD, "待填占位", "还有没填的地方：" + "、".join(hits[:12]), "填完全部必要材料后重跑；不能把 FIDELITY 模板或历史占位当验证记录交付")
    else:
        rep.add(OK, "待填占位", "主文件、FIDELITY 和嵌套参考材料中没有占位")
