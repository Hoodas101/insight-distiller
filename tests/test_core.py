"""内核单元测试：解析、结果模型、定位符、日期与路径。"""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

import testutil  # noqa: F401  确保 scripts/ 在导入路径中

from insight_core.checks import BAD, WARN, CheckReport
from insight_core.locators import has_locator
from insight_core.markdown import (numbered_section, sections, split_appendix,
                                   split_frontmatter, table_rows)
from insight_core.paths import is_safe_relative, write_text_new
from insight_core.schema import is_iso_date, is_published_at
from insight_core.task_scope import parse_timecode
from insight_core.urls import is_public_http_url


class MarkdownTest(unittest.TestCase):
    def test_sections_ignores_headings_inside_fence(self):
        body = "## 一、甲\n内容\n```\n## 不是标题\n```\n## 二、乙\n内容二\n"
        titles = [title for title, _ in sections(body)]
        self.assertEqual(titles, ["一、甲", "二、乙"])

    def test_table_rows_skips_separator(self):
        rows = table_rows("| 基线说法 | 材料显示 |\n| --- | --- |\n| 简报说 A | 实为 B |")
        self.assertEqual(rows, [["基线说法", "材料显示"], ["简报说 A", "实为 B"]])

    def test_numbered_section_stops_at_next_section(self):
        text = "## 一、基线与增量账本\n| a | b |\n| --- | --- |\n\n## 二、别的\n内容"
        section = numbered_section(text, r"基线与增量账本")
        self.assertIn("| a | b |", section)
        self.assertNotIn("内容", section)

    def test_split_appendix(self):
        body, appendix = split_appendix("# 报告\n正文\n## 附录 A｜证据索引\n| E01 |")
        self.assertNotIn("附录", body)
        self.assertIn("E01", appendix)

    def test_split_frontmatter(self):
        data, body = split_frontmatter('---\nname: x\ndescription: |\n  多行\n---\n# 标题\n')
        self.assertEqual(data["name"], "x")
        self.assertEqual(data["description"], "多行")
        self.assertTrue(body.startswith("# 标题"))


class CheckReportTest(unittest.TestCase):
    def _dump(self, report, **kwargs):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = report.dump(**kwargs)
        return code, buffer.getvalue()

    def test_bad_always_fails(self):
        report = CheckReport()
        report.add(BAD, "项", "坏了", "修法")
        code, output = self._dump(report)
        self.assertEqual(code, 1)
        self.assertIn("→ 修法", output)

    def test_strict_turns_warning_into_failure(self):
        report = CheckReport()
        report.add(WARN, "项", "提醒")
        self.assertEqual(self._dump(report)[0], 0)
        self.assertEqual(self._dump(report, strict=True)[0], 1)

    def test_all_ok(self):
        report = CheckReport()
        report.add("✓", "项", "通过")
        code, _ = self._dump(report)
        self.assertEqual(code, 0)


class LocatorTest(unittest.TestCase):
    def test_placeholder_is_not_locator(self):
        self.assertFalse(has_locator("[待填] 第 3 页"))

    def test_structured_locator(self):
        self.assertTrue(has_locator("见第 12 页第三段"))

    def test_public_url_locator(self):
        self.assertTrue(has_locator("https://www.nature.com/articles/d41586-026-00001-1"))

    def test_reserved_host_is_not_public(self):
        self.assertFalse(is_public_http_url("https://example.com/a"))
        self.assertFalse(is_public_http_url("http://localhost:8000/a"))
        self.assertFalse(is_public_http_url("https://user:pass@example.org/a"))


class SchemaTest(unittest.TestCase):
    def test_rejects_impossible_date(self):
        self.assertFalse(is_iso_date("2026-02-30"))
        self.assertTrue(is_iso_date("2026-02-28"))

    def test_month_and_year_formats(self):
        self.assertTrue(is_iso_date("2026-02", "YYYY-MM"))
        self.assertFalse(is_iso_date("2026-13", "YYYY-MM"))
        self.assertTrue(is_iso_date("2026", "YYYY"))

    def test_published_at_allows_unknown(self):
        self.assertTrue(is_published_at("unknown"))
        self.assertTrue(is_published_at("2026-02"))
        self.assertFalse(is_published_at("去年"))


class PathTest(unittest.TestCase):
    def test_relative_paths(self):
        self.assertTrue(is_safe_relative("references/claims.jsonl"))
        self.assertFalse(is_safe_relative("../secret"))
        self.assertFalse(is_safe_relative("/etc/passwd"))
        self.assertFalse(is_safe_relative("C:\\x"))
        self.assertFalse(is_safe_relative(""))

    def test_write_text_new_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "a.txt"
            write_text_new(target, "第一版")
            self.assertEqual(target.read_text(encoding="utf-8"), "第一版")
            with self.assertRaises(FileExistsError):
                write_text_new(target, "第二版")


class TimecodeTest(unittest.TestCase):
    """时间码解析：非法输入一律返回 None，不把异常抛给 CLI。"""

    def test_normal_timecode_parses(self):
        self.assertEqual(parse_timecode("01:02:03"), Decimal(3723))
        self.assertEqual(parse_timecode("00:00:01.5"), Decimal("1.5"))

    def test_malformed_timecodes_return_none(self):
        for value in ("00:60:00", "00:00:60", "00:00:00,500", "1:00:00", "", None, 5):
            with self.subTest(value=value):
                self.assertIsNone(parse_timecode(value))

    def test_absurdly_long_hour_field_does_not_raise(self):
        # int() 对超过 sys.int_info.default_max_str_digits（默认 4300）的数字串抛 ValueError。
        # 小时字段位数不限，这个异常不能冒到 CLI（否则是"退出码 1 + 空 stdout + traceback"）。
        # 不断言必须返回 None：该上限可被 PYTHONINTMAXSTRDIGITS 调高或关闭，
        # 那种环境下解析出一个巨大的 Decimal 也是安全结果。
        try:
            result = parse_timecode("9" * 5000 + ":00:00")
        except ValueError as exc:  # pragma: no cover - 只有回归时才会走到
            self.fail(f"超长数字串不应把 ValueError 冒给调用方：{exc}")
        self.assertTrue(result is None or isinstance(result, Decimal), result)


if __name__ == "__main__":
    unittest.main()
