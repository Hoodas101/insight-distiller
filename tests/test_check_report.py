"""`check_report.py` 的边界用例：空报告、英文报告、超长锚点、表格内锚点。

正样本只有 `examples/example-report.md` 一份，负样本只有「无锚点」一份时，
机检本身容易在异常输入上崩掉或被绕过。这里补的正是那几处边界。
"""
import tempfile
import unittest
from pathlib import Path

import testutil  # noqa: F401  确保 scripts/ 在导入路径中
from testutil import ROOT, run_cli

EXAMPLE = ROOT / "examples" / "example-report.md"


def _report_in(tmp: str, text: str) -> Path:
    path = Path(tmp) / "report.md"
    path.write_text(text, encoding="utf-8")
    return path


def _example_text() -> str:
    return EXAMPLE.read_text(encoding="utf-8")


class EmptyReportTest(unittest.TestCase):
    def test_empty_file_reports_missing_parts_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("check_report.py", _report_in(tmp, ""))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "", "空报告不应抛栈")
        for label in ("证据映射", "增量账本", "验证状态"):
            self.assertIn(label, result.stdout, f"空报告应报出「{label}」")


class EnglishReportTest(unittest.TestCase):
    def test_english_report_degrades_to_warnings_not_traceback(self):
        text = (
            "# Distillation report\n\n"
            "## 1. Conclusion\n\n"
            "The subject starts from exit cost, not upside.[E01]\n\n"
            "## 2. Evidence index\n\n"
            "| ID | Locator |\n| --- | --- |\n| [E01] | interview, p.3 |\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("check_report.py", _report_in(tmp, text))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "", "英文报告不应抛栈")
        self.assertIn("分节编号", result.stdout)
        self.assertIn("增量账本", result.stdout)


class AnchorBoundaryTest(unittest.TestCase):
    """锚点的三种边界：超长链、表格行内、独占一行。"""

    def test_long_anchor_chain_at_paragraph_end_passes(self):
        chain = "[" + "/".join(f"E{i:02d}" for i in range(1, 11)) + "]"
        text = _example_text().replace("算不清就不进。[E01/E02]", f"算不清就不进。{chain}", 1)
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("check_report.py", _report_in(tmp, text), "--strict")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("锚点落位", result.stdout)
        self.assertIn("✓ 锚点落位", result.stdout)

    def test_anchor_followed_by_text_is_blocking(self):
        text = _example_text().replace(
            "算不清就不进。[E01/E02]",
            "算不清就不进。[E01/E02] 这是他的原话。",
            1,
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("check_report.py", _report_in(tmp, text))
        self.assertEqual(result.returncode, 1)
        self.assertIn("段落内部行内锚点", result.stdout)

    def test_anchor_on_its_own_line_is_blocking(self):
        text = _example_text().replace(
            "算不清就不进。[E01/E02]",
            "算不清就不进。\n[E01/E02]",
            1,
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("check_report.py", _report_in(tmp, text))
        self.assertEqual(result.returncode, 1)
        self.assertIn("锚点另起一行", result.stdout)

    def test_anchor_inside_table_row_is_allowed(self):
        text = _example_text().replace(
            "| 2024-04 原料涨价 17% |",
            "| 2024-07 品类收缩复盘 [E03] 缺失 |",
            1,
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("check_report.py", _report_in(tmp, text), "--strict")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("✓ 锚点落位", result.stdout)


class StrictModeTest(unittest.TestCase):
    def test_strict_promotes_warning_to_failure(self):
        text = _example_text()
        start = text.index("## 十、他人的评价与批评")
        end = text.index("## 十一、价值观与底线")
        with tempfile.TemporaryDirectory() as tmp:
            path = _report_in(tmp, text[:start] + text[end:])
            relaxed = run_cli("check_report.py", path)
            strict = run_cli("check_report.py", path, "--strict")
        self.assertEqual(relaxed.returncode, 0, relaxed.stdout)
        self.assertIn("批评专节", relaxed.stdout)
        self.assertIn("!", relaxed.stdout)
        self.assertEqual(strict.returncode, 1, strict.stdout)


class AppendixTableTest(unittest.TestCase):
    """附录表格的边界行：分隔行、空行、无 E 码行都不应影响结论证据判定。"""

    def _mutated(self, extra_row):
        text = _example_text()
        anchor = "| --- | --- | --- | --- |\n"
        start = text.index("## 附录 A｜证据索引")
        at = text.index(anchor, start) + len(anchor)
        return text[:at] + extra_row + text[at:]

    def test_extra_separator_and_non_e_rows_are_ignored(self):
        extra = "| --- | --- | --- | --- |\n| 备注 | 无编号行 | 二手 | 背景说明 |\n"
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("check_report.py", _report_in(tmp, self._mutated(extra)), "--strict")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("✓ 结论证据等级", result.stdout)


if __name__ == "__main__":
    unittest.main()
