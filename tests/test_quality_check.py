"""quality_check 的逐项特征测试（characterization tests）。

目的：在拆分/重写 quality_check 之前，把**当前**每个检查项的触发条件固定下来。
每个用例只破坏一个条件，断言对应检查项出现、消失或换标记；判定一旦漂移就失败。

约定：
- 断言看「检查项名 + 标记」，不看提示文案，避免改措辞就红。
- 变异用 replace()，片段不存在会抛错——防止变异静默失效造成假绿。
- 基线只有一个 WARN（验证状态：未验证），零 BAD。
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import quality_fixture as qf


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = qf.build_skill(Path(self._tmp.name) / "skill")

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, *args):
        return qf.run_quality(self.root, *args)

    def assert_mark(self, rows, name, mark):
        got = qf.marks(rows, name)
        self.assertIn(mark, got, f"{name} 期望 {mark}，实际 {got}；全部检查项：{qf.names(rows)}")

    def assert_no_bad(self, rows):
        bad = [(m, n) for m, n in rows if m == "✗"]
        self.assertEqual(bad, [], f"基线不应有阻断项：{bad}")


class BaselineTest(Base):
    """基线契约：合格 Skill 必须零阻断。"""

    def test_baseline_passes_without_blocking(self):
        code, rows = self.check()
        self.assertEqual(code, 0)
        self.assert_no_bad(rows)

    def test_baseline_covers_all_current_checks(self):
        _, rows = self.check()
        expected = {
            "description", "篇幅", "绝对路径", "身份边界", "验证状态", "封存题隔离",
            "运行纪律", "表达材料语境", "案例库", "差异与冲突", "局限", "边界三格",
            "来源定位", "证据台账", "事实台账", "事实速查", "方法层", "交叉引用",
            "交付申报", "数值一致", "时效锚点", "置信度", "判断摘要", "待填占位",
        }
        missing = expected - set(qf.names(rows))
        self.assertEqual(missing, set(), f"基线缺少应有检查项：{missing}")

    def test_missing_skill_md_returns_2(self):
        (self.root / "SKILL.md").unlink()
        code, _ = self.check()
        self.assertEqual(code, 2)


class MetaTest(Base):
    """元信息：frontmatter、description、触发语、篇幅、绝对路径。"""

    def test_missing_frontmatter_is_blocking(self):
        body = qf.read(self.root, "SKILL.md").split("---", 2)[2]
        qf.write(self.root, "SKILL.md", body)
        _, rows = self.check()
        self.assert_mark(rows, "frontmatter", "✗")

    def test_description_over_hard_limit_is_blocking(self):
        qf.replace(self.root, "SKILL.md",
                   "description: 分析测试人物的观点与方法，第三人称归因；不在一般性问题上自动触发。",
                   "description: " + "长" * 1100 + "分析")
        _, rows = self.check()
        self.assert_mark(rows, "description", "✗")

    def test_description_over_soft_limit_warns(self):
        qf.replace(self.root, "SKILL.md",
                   "description: 分析测试人物的观点与方法，第三人称归因；不在一般性问题上自动触发。",
                   "description: " + "长" * 340 + "分析")
        _, rows = self.check()
        self.assert_mark(rows, "description", "!")

    def test_description_without_trigger_phrase_warns(self):
        qf.replace(self.root, "SKILL.md",
                   "description: 分析测试人物的观点与方法，第三人称归因；不在一般性问题上自动触发。",
                   "description: 测试人物档案，第三人称归因。")
        _, rows = self.check()
        self.assert_mark(rows, "触发语", "!")

    def test_skill_over_hard_line_limit_is_blocking(self):
        qf.write(self.root, "SKILL.md",
                 qf.read(self.root, "SKILL.md") + "\n" + "补白行\n" * 520)
        _, rows = self.check()
        self.assert_mark(rows, "篇幅", "✗")

    def test_skill_over_soft_line_limit_warns(self):
        qf.write(self.root, "SKILL.md",
                 qf.read(self.root, "SKILL.md") + "\n" + "补白行\n" * 330)
        _, rows = self.check()
        self.assert_mark(rows, "篇幅", "!")

    def test_local_absolute_path_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "## 内在张力",
                   "见 /Users/someone/notes.md。\n\n## 内在张力")
        _, rows = self.check()
        self.assert_mark(rows, "绝对路径", "✗")


class IdentityFidelityTest(Base):
    """身份边界、验证记录、封存题隔离。"""

    def test_impersonation_instruction_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "## 内在张力",
                   "不跳出角色，用他的口吻回答。\n\n## 内在张力")
        _, rows = self.check()
        self.assert_mark(rows, "身份边界", "✗")

    def test_missing_fidelity_is_blocking(self):
        (self.root / "FIDELITY.md").unlink()
        _, rows = self.check()
        self.assert_mark(rows, "验证记录", "✗")

    def test_fidelity_without_limitations_is_blocking(self):
        qf.write(self.root, "FIDELITY.md", "# FIDELITY\n\n- 验证状态：未验证\n")
        _, rows = self.check()
        self.assert_mark(rows, "验证记录", "✗")

    def test_unverified_fidelity_warns_but_passes(self):
        code, rows = self.check()
        self.assertEqual(code, 0)
        self.assert_mark(rows, "验证状态", "!")

    def test_holdout_file_in_runtime_dir_is_blocking(self):
        qf.write(self.root, "holdout-题目.md", "# 封存题\n")
        _, rows = self.check()
        self.assert_mark(rows, "封存题隔离", "✗")


class RuntimeRulesTest(Base):
    """运行纪律、行为模式、表达材料语境。"""

    def test_missing_usage_section_is_blocking(self):
        text = qf.read(self.root, "SKILL.md")
        start = text.index("## 使用规则")
        end = text.index("## 边界与使用范围")
        qf.write(self.root, "SKILL.md", text[:start] + text[end:])
        _, rows = self.check()
        self.assert_mark(rows, "运行纪律", "✗")

    def test_usage_section_missing_one_rule_is_blocking(self):
        qf.replace(self.root, "SKILL.md",
                   "- 涉及隐私或高风险话题时暂停并核查。",
                   "- 遇到不确定时说明。")
        _, rows = self.check()
        self.assert_mark(rows, "运行纪律", "✗")

    def test_move_without_locator_warns(self):
        qf.replace(self.root, "SKILL.md", "## 判断与排序", """## 招式

### 先读材料

先读一手材料，{url}

### 再下判断

读完再判断。

## 判断与排序""".format(url=qf.INTERVIEW_URL))
        _, rows = self.check()
        self.assert_mark(rows, "行为模式", "!")

    def test_expression_section_without_boundary_is_blocking(self):
        qf.replace(self.root, "SKILL.md",
                   "仅描述可观察到的表达特征，不复刻独特声音，也不把生成文本包装成本人发言。",
                   "媒体访谈显示，他语速偏慢，常用短句收尾。")
        _, rows = self.check()
        self.assert_mark(rows, "表达材料语境", "✗")


class CaseTest(Base):
    """案例索引、案例库、人物默认件、差异与冲突。"""

    def test_index_pointing_to_missing_card_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "- C03：连续三年只做一件事。",
                   "- C03：连续三年只做一件事。\n- C09：不存在的案例。")
        _, rows = self.check()
        self.assert_mark(rows, "案例索引", "✗")

    def test_card_missing_from_index_warns(self):
        qf.replace(self.root, "SKILL.md", "- C03：连续三年只做一件事。\n", "")
        _, rows = self.check()
        self.assert_mark(rows, "案例索引", "!")

    def test_card_without_source_is_blocking(self):
        qf.replace(self.root, "references/casebook.md",
                   "- 出处：人物特写，" + qf.PROFILE_URL, "- 来源不明。")
        _, rows = self.check()
        self.assert_mark(rows, "案例库", "✗")

    def test_missing_voice_warns(self):
        (self.root / "references" / "voice.md").unlink()
        _, rows = self.check()
        self.assert_mark(rows, "人物默认件", "!")

    def test_missing_casebook_warns_and_breaks_index(self):
        (self.root / "references" / "casebook.md").unlink()
        _, rows = self.check()
        self.assert_mark(rows, "人物默认件", "!")
        self.assert_mark(rows, "案例索引", "✗")

    def test_two_cards_warns(self):
        qf.replace(self.root, "SKILL.md", "- C03：连续三年只做一件事。\n", "")
        text = qf.read(self.root, "references/casebook.md")
        qf.write(self.root, "references/casebook.md", text.split("## C03")[0])
        _, rows = self.check()
        self.assert_mark(rows, "人物默认件", "!")

    def test_tension_section_is_optional(self):
        text = qf.read(self.root, "SKILL.md")
        qf.write(self.root, "SKILL.md", text.split("## 内在张力")[0])
        code, rows = self.check()
        self.assertEqual(code, 0)
        self.assertNotIn("差异与冲突", qf.names(rows))


class BoundaryTest(Base):
    """边界、局限、调研时间、边界三格、交付申报。"""

    def test_missing_boundary_section_is_blocking(self):
        text = qf.read(self.root, "SKILL.md")
        start = text.index("## 边界与使用范围")
        end = text.index("## 来源")
        qf.write(self.root, "SKILL.md", text[:start] + text[end:])
        _, rows = self.check()
        self.assert_mark(rows, "边界", "✗")

    def test_boundary_without_list_warns(self):
        for line in ("- 局限：材料集中在 2018–2024 年的公开访谈，之后的变化没有覆盖。\n",
                     "- 覆盖范围：事实、方法与案例三层都有条目，早期经历未覆盖。\n",
                     "- 材料代表性：公开材料以媒体访谈为主，存在自我叙述偏差。\n"):
            qf.replace(self.root, "SKILL.md", line, "")
        qf.replace(self.root, "SKILL.md", "使用禁区：不做心理诊断，不代替本人表态。",
                   "覆盖范围见下表；材料代表性有限。使用禁区：不做心理诊断。")
        _, rows = self.check()
        self.assert_mark(rows, "局限", "!")

    def test_missing_research_date_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "调研时间：2026-11-20\n", "")
        _, rows = self.check()
        self.assert_mark(rows, "调研时间", "✗")

    def test_missing_boundary_grid_cell_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "| 私人生活 | 资料空白 | 说不谈，不硬答 |\n", "")
        _, rows = self.check()
        self.assert_mark(rows, "边界三格", "✗")

    def test_grid_with_non_action_response_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "| 私人生活 | 资料空白 | 说不谈，不硬答 |",
                   "| 私人生活 | 资料空白 | 注意局限 |")
        _, rows = self.check()
        self.assert_mark(rows, "边界三格", "✗")

    def test_malformed_separator_row_still_checked(self):
        # 分隔行少一个尾竖线时，这张表仍应被当作表格检查。
        # 若改用 markdown.table_rows（按"整行只含 -:|"过滤，会连这种行一起丢掉），
        # 只剩 header + 2 行数据，会被判成"不是表格"而放行——即假 OK。
        qf.replace(
            self.root, "SKILL.md",
            "| 话题 | 证据情况 | 回应方式 |\n| --- | --- | --- |\n"
            "| 熟悉的专业领域 | 证据充分 | 直接答，引 C01 |\n"
            "| 相邻领域 | 只能推断 | 答并说明是推断 |\n"
            "| 私人生活 | 资料空白 | 说不谈，不硬答 |\n",
            "熟悉的专业领域与只能推断的情形，以及资料空白，见下表说明。\n\n"
            "| 话题 | 证据情况 | 回应方式 |\n| --- | ---\n"
            "| 熟悉 | 证据充分 | 注意局限 |\n"
            "| 推断 | 只能推断 | 注意局限 |\n"
            "| 空白 | 资料空白 | 注意局限 |\n",
        )
        _, rows, out = qf.run_quality_full(self.root)
        self.assert_mark(rows, "边界三格", "✗")
        # 必须走到「回应方式不是动作」这条判定，而不是被「缺：资料空白」之类的关键词检查短路
        self.assertIn("回应方式不是动作", out)

    def test_missing_action_column_is_blocking(self):
        # 两列表没有「回应方式」列：每行不足三格，曾因整行跳过而报「✓ 齐」。
        qf.replace(
            self.root, "SKILL.md",
            "| 话题 | 证据情况 | 回应方式 |\n| --- | --- | --- |\n"
            "| 熟悉的专业领域 | 证据充分 | 直接答，引 C01 |\n"
            "| 相邻领域 | 只能推断 | 答并说明是推断 |\n"
            "| 私人生活 | 资料空白 | 说不谈，不硬答 |\n",
            "| 话题 | 证据情况 |\n| --- | --- |\n"
            "| 熟悉的专业领域 | 证据充分 |\n"
            "| 相邻领域 | 只能推断 |\n"
            "| 私人生活 | 资料空白 |\n",
        )
        code, rows, out = qf.run_quality_full(self.root)
        self.assertEqual(code, 1)
        self.assert_mark(rows, "边界三格", "✗")
        self.assertIn("缺「回应方式」列", out)

    def test_short_grid_table_is_blocking(self):
        # 表头 + 2 行数据：三格只写了两格。曾因 len(rows) < 4 被判「不是表格」→ 报 ✓。
        qf.replace(
            self.root, "SKILL.md",
            "| 话题 | 证据情况 | 回应方式 |\n| --- | --- | --- |\n"
            "| 熟悉的专业领域 | 证据充分 | 直接答，引 C01 |\n"
            "| 相邻领域 | 只能推断 | 答并说明是推断 |\n"
            "| 私人生活 | 资料空白 | 说不谈，不硬答 |\n",
            "三个话题：熟悉的专业领域（证据充分）、相邻领域（只能推断）、资料空白。\n\n"
            "| 话题 | 证据情况 | 回应方式 |\n| --- | --- | --- |\n"
            "| 熟悉的专业领域 | 证据充分 | 直接答，引 C01 |\n"
            "| 相邻领域 | 只能推断 | 答并说明是推断 |\n",
        )
        code, rows, out = qf.run_quality_full(self.root)
        self.assertEqual(code, 1)
        self.assert_mark(rows, "边界三格", "✗")
        self.assertIn("只有 2 行数据", out)

    def test_separator_row_never_appears_in_bad_cells(self):
        # 三格分隔行少尾竖线时 cells 恰好 3 个，旧实现把它当数据行送进 bad。
        qf.replace(
            self.root, "SKILL.md",
            "| 私人生活 | 资料空白 | 说不谈，不硬答 |",
            "| 私人生活 | 资料空白 | 注意局限 |",
        )
        qf.replace(self.root, "SKILL.md", "| --- | --- | --- |", "| --- | --- | ---")
        code, rows, out = qf.run_quality_full(self.root)
        self.assertEqual(code, 1)
        self.assert_mark(rows, "边界三格", "✗")
        self.assertIn("回应方式不是动作：私人生活", out)

    def test_missing_usage_ban_warns(self):
        qf.replace(self.root, "SKILL.md", "使用禁区：不做心理诊断，不代替本人表态。", "")
        _, rows = self.check()
        self.assert_mark(rows, "交付申报", "!")


class EvidenceTest(Base):
    """来源、证据台账、事实台账、事实速查。"""

    def test_missing_sources_section_is_blocking(self):
        text = qf.read(self.root, "SKILL.md")
        start = text.index("## 来源")
        end = text.index("## 硬事实速查")
        qf.write(self.root, "SKILL.md", text[:start] + text[end:])
        _, rows = self.check()
        self.assert_mark(rows, "来源", "✗")

    def test_sources_without_locator_are_blocking(self):
        qf.replace(self.root, "SKILL.md",
                   "- 一手：访谈实录，见 {url}（2024-05）".format(url=qf.INTERVIEW_URL),
                   "- 一手：访谈实录（2024）")
        qf.replace(self.root, "SKILL.md",
                   "- 二手：人物特写，见 {url}（2023-08）".format(url=qf.PROFILE_URL),
                   "- 二手：人物特写（2023）")
        _, rows = self.check()
        self.assert_mark(rows, "来源", "✗")

    def test_one_unlocatable_source_entry_warns(self):
        qf.replace(self.root, "SKILL.md",
                   "- 二手：人物特写，见 {url}（2023-08）".format(url=qf.PROFILE_URL),
                   "- 二手：人物特写（2023）")
        _, rows = self.check()
        self.assert_mark(rows, "来源定位缺失", "!")
        self.assert_mark(rows, "来源定位", "✓")

    def test_missing_claim_ledger_is_blocking(self):
        (self.root / "references" / "claims.jsonl").unlink()
        _, rows = self.check()
        self.assert_mark(rows, "证据台账", "✗")

    def test_usage_section_alone_keeps_current_format(self):
        """claims.jsonl 缺失但仍有「使用规则」节时，不能降级成旧版路径。"""
        (self.root / "references" / "claims.jsonl").unlink()
        code, rows, out = qf.run_quality_full(self.root)
        self.assertNotIn("旧版骨架", out)
        self.assert_mark(rows, "运行纪律", "✓")
        self.assertEqual(code, 1)  # 只因证据台账缺失而阻断

    def test_broken_claim_ledger_is_blocking(self):
        qf.write(self.root, "references/claims.jsonl", "{not json}\n")
        _, rows = self.check()
        self.assert_mark(rows, "证据台账", "✗")

    def test_inline_facts_without_ledger_is_blocking(self):
        (self.root / "references" / "facts.md").unlink()
        _, rows = self.check()
        self.assert_mark(rows, "事实台账", "✗")

    def test_facts_ledger_without_entries_is_blocking(self):
        qf.write(self.root, "references/facts.md", "# 事实台账\n\n暂无。\n")
        _, rows = self.check()
        self.assert_mark(rows, "事实台账", "✗")

    def test_fact_entry_missing_field_is_blocking(self):
        qf.replace(self.root, "references/facts.md", "- 口径：公开资料\n", "")
        _, rows = self.check()
        self.assert_mark(rows, "事实台账", "✗")

    def test_majority_unknown_caliber_warns(self):
        qf.replace(self.root, "references/facts.md", "- 口径：公开资料", "- 口径：口径不明")
        qf.replace(self.root, "references/facts.md", "- 口径：出版社记录", "- 口径：口径不明")
        _, rows = self.check()
        self.assert_mark(rows, "事实台账", "!")


class CrossReferenceTest(Base):
    """方法层、编号重复、速查表断链、交叉引用、数值一致性。"""

    def test_method_missing_failure_condition_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "- 失效条件：题材本身没有材料时别用。\n", "")
        _, rows = self.check()
        self.assert_mark(rows, "方法层", "✗")

    def test_method_without_visible_order_is_blocking(self):
        qf.replace(self.root, "SKILL.md",
                   "- 步骤：\n  1. 列出三个候选选题；\n  2. 按可验证性排序后取第一个。",
                   "- 步骤：列出候选，然后排序。")
        _, rows = self.check()
        self.assert_mark(rows, "方法层", "✗")

    def test_duplicate_fact_id_is_blocking(self):
        qf.write(self.root, "references/facts.md",
                 qf.read(self.root, "references/facts.md")
                 + "\n## F01 重复条目\n\n- 主张：重复。\n")
        _, rows = self.check()
        self.assert_mark(rows, "编号重复", "✗")

    def test_quick_table_row_without_ledger_entry_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "| F02 | 首部作品出版 | 2010 | 出版社记录 |",
                   "| F02 | 首部作品出版 | 2010 | 出版社记录 |\n| F09 | 未入账 | 2001 | 无 |")
        _, rows = self.check()
        self.assert_mark(rows, "速查表断链", "✗")

    def test_reference_to_missing_case_is_blocking(self):
        qf.replace(self.root, "SKILL.md", "## 内在张力", "另见 C07。\n\n## 内在张力")
        _, rows = self.check()
        self.assert_mark(rows, "交叉引用", "✗")

    def test_number_mismatch_between_table_and_ledger_warns(self):
        qf.replace(self.root, "SKILL.md", "| F01 | 出生年份 | 1985 | 公开资料 |",
                   "| F01 | 出生年份 | 1990 | 公开资料 |")
        _, rows = self.check()
        self.assert_mark(rows, "数值一致性复核", "!")


class FreshnessTest(Base):
    """时效锚点、过期事实、置信度、待填占位。"""

    def test_missing_as_of_warns(self):
        qf.replace(self.root, "references/facts.md", "- as_of: 2026-11\n- ttl: 12m\n", "- ttl: 12m\n")
        _, rows = self.check()
        self.assert_mark(rows, "时效锚点", "!")

    def test_unparsable_as_of_warns(self):
        qf.replace(self.root, "references/facts.md", "- as_of: 2026-11\n- ttl: 12m",
                   "- as_of: 1200-05\n- ttl: 12m")
        _, rows = self.check()
        self.assert_mark(rows, "时效锚点", "!")

    def test_stale_fact_warns(self):
        qf.replace(self.root, "references/facts.md", "- as_of: 2026-11\n- ttl: 12m",
                   "- as_of: 2019-01\n- ttl: 3m")
        _, rows = self.check()
        self.assert_mark(rows, "过期事实", "!")

    def test_confidence_outside_four_levels_is_blocking(self):
        qf.replace(self.root, "references/facts.md", "- 置信度：B", "- 置信度：E")
        _, rows = self.check()
        self.assert_mark(rows, "置信度", "✗")

    def test_placeholder_in_reference_file_is_blocking(self):
        qf.write(self.root, "references/voice.md",
                 qf.read(self.root, "references/voice.md") + "\n- [待填]\n")
        _, rows = self.check()
        self.assert_mark(rows, "待填占位", "✗")


class OptionalLayerTest(Base):
    """判断内核、判据层、判断摘要、调研底稿：可选层的三种状态。"""

    def test_core_without_entries_warns(self):
        qf.write(self.root, "references/core.md", "# 判断内核\n\n待补充。\n")
        _, rows = self.check()
        self.assert_mark(rows, "判断内核", "!")

    def test_core_entry_missing_fields_warns(self):
        qf.write(self.root, "references/core.md",
                 "# 判断内核\n\n## K1 选题判断\n\n- 命题：先选题再动笔。\n")
        _, rows = self.check()
        self.assert_mark(rows, "判断内核", "!")

    def test_core_explicitly_not_extracted_passes(self):
        qf.write(self.root, "references/core.md", "# 判断内核\n\n证据不足，未提炼。\n")
        _, rows = self.check()
        self.assert_mark(rows, "判断内核", "✓")

    def test_judgment_without_entries_warns(self):
        qf.write(self.root, "references/judgment.md", "# 判据\n\n待补充。\n")
        _, rows = self.check()
        self.assert_mark(rows, "判据层", "!")

    def test_judgment_explicitly_not_extracted_passes(self):
        qf.write(self.root, "references/judgment.md", "# 判据\n\n资料不足，未提炼。\n")
        _, rows = self.check()
        self.assert_mark(rows, "判据层", "✓")

    def test_judgment_summary_without_boundary_warns(self):
        qf.replace(self.root, "SKILL.md",
                   "判断依据来自访谈实录（来源见上）；未知部分标为推断，不外推。",
                   "判断依据充分，可以放心采用。")
        _, rows = self.check()
        self.assert_mark(rows, "判断摘要", "!")

    def test_research_notes_reported_when_present(self):
        qf.write(self.root, "references/research/01-interview.md",
                 "# 访谈笔记\n\n- 见 " + qf.INTERVIEW_URL + "\n")
        _, rows = self.check()
        self.assert_mark(rows, "调研底稿", "✓")


class LegacyPathTest(unittest.TestCase):
    """旧版骨架：默认拒绝，--legacy 才降级审阅，且永不作为发布通过。"""

    def _build(self, delete_models=False):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = qf.build_legacy(Path(tmp.name) / "legacy")
        if delete_models:
            text = qf.read(root, "SKILL.md")
            qf.write(root, "SKILL.md", text[:text.index("## 心智模型")] + text[text.index("## 边界"):])
        return root

    def test_current_markers_absent_rejects_without_legacy_flag(self):
        root = self._build()
        code, _, out = qf.run_quality_full(root)
        self.assertEqual(code, 1)
        self.assertIn("旧版骨架", out)

    def test_legacy_mode_reports_v1_blockers(self):
        root = self._build()
        code, rows, out = qf.run_quality_full(root, "--legacy")
        self.assertEqual(code, 1)
        self.assertIn("旧版审阅模式", out)
        for name in ("模型局限", "表达", "内在张力", "发布标准"):
            self.assertIn("✗", qf.marks(rows, name), f"{name} 应为阻断；实际 {qf.marks(rows, name)}")

    def test_legacy_mode_warns_when_no_mental_model_section(self):
        root = self._build(delete_models=True)
        _, rows, _ = qf.run_quality_full(root, "--legacy")
        self.assertIn("!", qf.marks(rows, "解释框架"))


if __name__ == "__main__":
    unittest.main()
