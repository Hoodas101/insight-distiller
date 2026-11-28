"""quality_check 的特征测试夹具：构造一个「完全合格」的人物 Skill 目录。

特征测试（characterization test）锁定的是**当前行为**，不是理想行为：
先证明基线零 ✗，再逐项破坏一个条件，断言对应检查项按现有规则变化。
这样任何后续拆分 quality_check 的改动，只要判定漂移就会立刻失败。

基线设计约束（改动前先读 quality_check.py）：
- 域名不能用 example.com/org/net，那三个是保留域，is_public_http_url 会判非公开。
- 每条限制都对应一个检查项，注释里标了检查项名，便于对齐。
"""
import contextlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

INTERVIEW_URL = "https://www.thepaper.cn/newsDetail_forward_1001"
PROFILE_URL = "https://www.chinadaily.com.cn/a/202308/12/WS001.html"
BIO_URL = "https://www.people.com.cn/n1/2024/0512/c1001-001.html"

FRONTMATTER = """---
name: 测试人物
description: 分析测试人物的观点与方法，第三人称归因；不在一般性问题上自动触发。
---
"""

SKILL_MD = FRONTMATTER + """
# 测试人物

## 使用规则

- 以第三人称归因，不冒充、不代表本人。
- 推断必须说明是推断，并给出依据。
- 案例必须有依据，写明出处。
- 原话带出处，不编造引语。
- 数字需入台账 claims.jsonl。
- 涉及隐私或高风险话题时暂停并核查。

## 边界与使用范围

- 局限：材料集中在 2018–2024 年的公开访谈，之后的变化没有覆盖。
- 覆盖范围：事实、方法与案例三层都有条目，早期经历未覆盖。
- 材料代表性：公开材料以媒体访谈为主，存在自我叙述偏差。

| 话题 | 证据情况 | 回应方式 |
| --- | --- | --- |
| 熟悉的专业领域 | 证据充分 | 直接答，引 C01 |
| 相邻领域 | 只能推断 | 答并说明是推断 |
| 私人生活 | 资料空白 | 说不谈，不硬答 |

使用禁区：不做心理诊断，不代替本人表态。

调研时间：2026-11-20

## 来源

- 一手：访谈实录，见 {interview}（2024-05）
- 二手：人物特写，见 {profile}（2023-08）

## 硬事实速查

| 编号 | 事实 | 时间 | 口径 |
| --- | --- | --- | --- |
| F01 | 出生年份 | 1985 | 公开资料 |
| F02 | 首部作品出版 | 2010 | 出版社记录 |

## 方法

### M01 选题先行

- 步骤：
  1. 列出三个候选选题；
  2. 按可验证性排序后取第一个。
- 判定：三个候选都能落到具体材料，算完成。
- 代价：多花半天，挤占写作时间。
- 失效条件：题材本身没有材料时别用。

## 表达材料语境

仅描述可观察到的表达特征，不复刻独特声音，也不把生成文本包装成本人发言。
媒体访谈中语速偏慢，常用短句收尾。

## 关键案例

- C01：拒绝在未核实数据上签字。
- C02：把会议结论压成一页纸。
- C03：连续三年只做一件事。

## 判断与排序

判断依据来自访谈实录（来源见上）；未知部分标为推断，不外推。

## 内在张力

- 一边强调慢，一边每年出一本书。
""".format(interview=INTERVIEW_URL, profile=PROFILE_URL)

FACTS_MD = """# 事实台账

## F01 出生年份

- 主张：1985 年出生。
- 时间：1985
- 口径：公开资料
- 来源：{bio}
- 置信度：B
- as_of: 2026-11
- ttl: 12m

## F02 首部作品出版

- 主张：2010 年出版首部作品。
- 时间：2010
- 口径：出版社记录
- 来源：{profile}
- 置信度：A
- as_of: 2026-11
- ttl: permanent
""".format(bio=BIO_URL, profile=PROFILE_URL)

CASEBOOK_MD = """# 案例库

## C01 拒绝签字

- 情境：一份数据未核实的报告摆在桌上。
- 动作：他没有签字，要求重核。
- 出处：访谈实录，{interview}

## C02 一页纸结论

- 情境：三小时会议结束后要交纪要。
- 动作：只交一页纸，三条结论。
- 出处：人物特写，{profile}

## C03 三年只做一件事

- 情境：同期有多个合作机会。
- 动作：连续三年只推进一个项目。
- 出处：访谈实录，{interview}
""".format(interview=INTERVIEW_URL, profile=PROFILE_URL)

VOICE_MD = """# 说话方式

- 句短，少用形容词，先给结论。
- 出处：访谈实录，{interview}
""".format(interview=INTERVIEW_URL)

FIDELITY_MD = """# FIDELITY

- 验证状态：未验证
- 适用限制：仅覆盖公开访谈材料，未做独立盲测，不外推到私人领域。
"""

CLAIMS_JSONL = (
    '{"claim_id": "CL001", "claim": "该对象在访谈中说明过取舍标准。", "claim_type": "fact", '
    '"sources": [{"type": "primary", "title": "公开访谈", "author": "主持人", '
    '"published_at": "2026-01", "accessed_at": "2026-02-01", "locator": "第 3 页", '
    '"relation": "quote", "url": "' + INTERVIEW_URL + '"}], '
    '"confidence": "B", "status": "supported", "as_of": "2026-02", "ttl": "12m", '
    '"counterevidence": []}\n'
)


def build_skill(root):
    """在 root 写出一份基线 Skill；返回 root。"""
    root = Path(root)
    (root / "references").mkdir(parents=True, exist_ok=True)
    (root / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
    (root / "FIDELITY.md").write_text(FIDELITY_MD, encoding="utf-8")
    ref = root / "references"
    (ref / "facts.md").write_text(FACTS_MD, encoding="utf-8")
    (ref / "casebook.md").write_text(CASEBOOK_MD, encoding="utf-8")
    (ref / "voice.md").write_text(VOICE_MD, encoding="utf-8")
    (ref / "claims.jsonl").write_text(CLAIMS_JSONL, encoding="utf-8")
    return root


def read(root, relpath):
    return (Path(root) / relpath).read_text(encoding="utf-8")


def write(root, relpath, content):
    path = Path(root) / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def replace(root, relpath, old, new, count=1):
    """精确替换；old 不存在直接抛错，避免变异静默失效导致测试假绿。"""
    text = read(root, relpath)
    if old not in text:
        raise AssertionError(f"{relpath} 里找不到待替换片段：{old!r}")
    write(root, relpath, text.replace(old, new, count))


ROW = re.compile(r"^  ([✓!✗]) (\S+?)：")


def run_quality_full(root, *args):
    """跑 quality_check.main，返回 (退出码, [(标记, 检查项名)], 原始输出)。"""
    import quality_check

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = quality_check.main([str(root), *args])
    output = buf.getvalue()
    rows = [(m.group(1), m.group(2)) for m in map(ROW.match, output.splitlines()) if m]
    return code, rows, output


def run_quality(root, *args):
    """跑 quality_check.main，捕获打印结果；返回 (退出码, [(标记, 检查项名)])。"""
    code, rows, _ = run_quality_full(root, *args)
    return code, rows


def marks(rows, name):
    """某检查项出现的所有标记，例如 ['✓'] 或 ['✗', '✗']。"""
    return [mark for mark, label in rows if label == name]


def names(rows):
    return [label for _, label in rows]


LEGACY_MD = """---
name: 旧骨架
description: 分析旧骨架的观点与方法。
---

# 旧骨架

## 心智模型

### 模型一

只看可验证的部分。

## 边界

- 局限：材料只到 2024 年。

调研时间：2026-11-20
"""


def build_legacy(root):
    """旧版骨架：没有 claims.jsonl，也没有「使用规则」节。"""
    root = Path(root)
    (root / "references").mkdir(parents=True, exist_ok=True)
    (root / "SKILL.md").write_text(LEGACY_MD, encoding="utf-8")
    (root / "FIDELITY.md").write_text(FIDELITY_MD, encoding="utf-8")
    return root
