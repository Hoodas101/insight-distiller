"""属性测试：把历次修复的缺陷变成对整族输入的断言。

每个用例对应 CHANGELOG 里一条真实修复，断言的是「这类输入永远满足 X」，
不是「这个例子等于 Y」。输入来自两处：

- **有限域穷举**：字母表小、长度受限的输入全部跑一遍。这是真值证明，不是抽样。
- **固定种子随机**：无限域里的形状搜索。找不到反例只说明「没找到」，不是证明。

失败时 `assert` 会带上最小反例，可直接拿去写回归用例。
"""
import itertools
import json
import random
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import testutil
from testutil import SCRIPTS, run_cli

import check_report
from insight_core import jsonio
from insight_core.checks import BAD, CheckReport
from insight_core.markdown import table_rows
from insight_core.quality.boundary import boundary_actions
from insight_core.task_scope import parse_timecode

SEED = 20261205


def _run_with_env(script, env_extra, *args):
    """带环境变量跑 CLI；testutil.run_cli 不传 env，这里直接起子进程。"""
    import os

    env = dict(os.environ, **env_extra)
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=testutil.ROOT, env=env, check=False,
    )


class TimecodePropertyTest(unittest.TestCase):
    """缺陷：`int()` 对超长数字串抛 ValueError；重复表达式让清理时误删防御。"""

    ALPHABET = "0123456789:."

    def test_small_domain_is_total(self):
        """长度 ≤ 3 的全组合：`parse_timecode` 只能返回 None 或非负数，绝不抛异常。"""
        seen = 0
        for length in range(4):
            for chars in itertools.product(self.ALPHABET, repeat=length):
                sample = "".join(chars)
                result = parse_timecode(sample)   # 抛异常即用例失败
                if result is not None:
                    self.assertGreaterEqual(result, 0, sample)
                seen += 1
        self.assertGreater(seen, 1700, "穷举规模异常，字母表或长度被改小了")

    def test_non_string_inputs_are_total(self):
        """JSON 里的时间码可以是任何类型；非字符串一律 None，不抛 AttributeError。"""
        for value in (None, 0, 1.5, [], {}, ["00:00:01"], True):
            self.assertIsNone(parse_timecode(value), repr(value))

    def test_arithmetic_matches_definition(self):
        """随机 500 例：解析结果必须精确等于 h*3600+m*60+s+ms/1000，无浮点误差。"""
        rng = random.Random(SEED)
        for _ in range(500):
            h, m, s = rng.randrange(0, 1000), rng.randrange(60), rng.randrange(60)
            ms = rng.choice([None, rng.randrange(0, 1000)])
            text = f"{h:02d}:{m:02d}:{s:02d}" + (f".{ms:03d}" if ms is not None else "")
            expected = Decimal(h * 3600 + m * 60 + s) + (Decimal(ms) / 1000 if ms else Decimal(0))
            self.assertEqual(parse_timecode(text), expected, text)

    def test_huge_hour_field_returns_none(self):
        """4300 位以上小时字段触发 `int()` 上限；契约是「格式不合法」，不是崩。"""
        self.assertIsNone(parse_timecode("9" * 5000 + ":00:00"))


class JsonlPropertyTest(unittest.TestCase):
    """缺陷：手写 JSONL 解析在四处各有一份，坏行处理不一致。"""

    def _write(self, lines):
        handle = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
        with handle as fh:
            fh.write("\n".join(lines))
        self.addCleanup(Path(handle.name).unlink)
        return handle.name

    def test_rows_and_errors_partition_the_input(self):
        """随机 200 份 JSONL：好行数 + 坏行数 == 非空行数，且从不抛异常。"""
        rng = random.Random(SEED)
        pool = ['{"a": 1}', '[1, 2]', 'null', '{"a":', '', '   ', '{"b": "中"}', 'not json']

        def oracle(line):
            if not line.strip():
                return None
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                return False
            return isinstance(value, dict)

        for _ in range(200):
            lines = [rng.choice(pool) for _ in range(rng.randrange(0, 7))]
            path = self._write(lines)
            errors = []
            rows = jsonio.read_jsonl(path, "t", errors)
            self.assertIsNotNone(rows)
            verdicts = [oracle(line) for line in lines]
            self.assertEqual(len(rows), sum(1 for v in verdicts if v is True), lines)
            self.assertEqual(len(rows) + len(errors), sum(1 for v in verdicts if v is not None), lines)

    def test_bom_is_reported_not_swallowed(self):
        """带 BOM 的文件必须报错：静默跳过会让台账少一条而不自知。"""
        path = self._write(["\ufeff{\"a\": 1}"])
        errors = []
        jsonio.read_jsonl(path, "t", errors)
        self.assertEqual(len(errors), 1, errors)


class TablePropertyTest(unittest.TestCase):
    """缺陷：`table_rows` 与「行数 ≥ 4 才当表格」的判据混用，畸形分隔行被丢导致假 OK。"""

    SEPARATORS = ("| --- | --- |", "|---|---|", "| :--- | ---: |", "| - | - |")

    def test_content_rows_are_never_dropped(self):
        """任意分隔行写法下，含实义字符的数据行都必须出现在结果里。"""
        rng = random.Random(SEED)
        cells = ["育儿", "收入", "12", "答并说明是推断", "沉默"]
        for sep in self.SEPARATORS:
            for _ in range(60):
                data = [[rng.choice(cells) for _ in range(rng.randrange(1, 4))]
                        for _ in range(rng.randrange(1, 5))]
                text = "\n".join(["| 话题 | 边界 | 回应 |", sep] +
                                 ["| " + " | ".join(row) + " |" for row in data])
                got = table_rows(text)
                for row in data:
                    joined = [cell.strip() for cell in row]
                    self.assertIn(joined, got, f"分隔行 {sep!r} 下丢了数据行 {row}")

    def test_short_table_reports_row_count_instead_of_none(self):
        """不足三行数据的三格表要回真实行数，不能回 None。

        task-pool 暂缓 8 ①（0.1.6 已修）：`len(rows) < 4` 把「表头 + 2 行数据」判成「不是表格」，
        交给关键词检查后报 ✓——表格只写了两格却报「齐」。现在返回真实行数，
        由 `check_boundary` 报缺格。
        """
        text = "\n".join([
            "## 边界", "",
            "| 话题 | 边界 | 回应 |", "| --- | --- | --- |",
            "| 育儿 | 熟悉 | 直接答 |",
        ])
        self.assertEqual(boundary_actions(text), ([], [], 1))

    def test_table_with_non_grid_header_is_not_treated_as_boundary(self):
        """局限表之类不是三格表，仍返回 None，由关键词检查兜底。"""
        text = "\n".join([
            "## 边界", "",
            "| 局限 | 说明 |", "| --- | --- |",
            "| 材料 | 只有 2024 年后 |",
            "| 时间 | 截至 2026-01 |",
            "| 地域 | 只看公开报道 |",
        ])
        self.assertIsNone(boundary_actions(text))

    def test_two_column_table_is_flagged_as_missing_column(self):
        """缺「回应方式」列必须报结构问题，不能因为每行被跳过就判「齐」。

        这是 F1：`len(cells) < 3` 原本是 `continue`，`bad` 为空 → 报 ✓。修完返回
        (缺列的行, 不合格的格子, 数据行数)，三类问题分开，不再混成一个空列表。
        """
        text = "\n".join([
            "## 边界", "",
            "| 话题 | 证据情况 |", "| --- | --- |",
            "| 熟悉的专业领域 | 证据充分 |",
            "| 相邻领域 | 只能推断 |",
            "| 私人生活 | 资料空白 |",
        ])
        self.assertEqual(boundary_actions(text),
                         (["熟悉的专业领域", "相邻领域", "私人生活"], [], 3))

    def test_malformed_separator_is_not_mistaken_for_missing_column(self):
        """少尾竖线的分隔行仍按分隔行处理：不能被算成「缺列的行」。"""
        text = "\n".join([
            "## 边界", "",
            "| 话题 | 证据情况 | 回应方式 |", "| --- | ---",
            "| 熟悉的专业领域 | 证据充分 | 直接答 |",
            "| 相邻领域 | 只能推断 | 答并说明是推断 |",
            "| 私人生活 | 资料空白 | 说不谈，不硬答 |",
        ])
        self.assertEqual(boundary_actions(text), ([], [], 3))

    def test_three_cell_separator_never_becomes_a_bad_row(self):
        """三格分隔行少尾竖线时 cells 恰好 3 个，旧实现把它当数据行进 bad。

        暂缓 8 ②（0.1.6 已修）：`bad[:3]` 截断时这个 `---` 会挤掉真实项，报错文案里出现
        「这些格子的回应方式不是动作：---、…」。分隔行必须在进出 bad 之前就被认出来。
        """
        text = "\n".join([
            "## 边界", "",
            "| 话题 | 证据情况 | 回应方式 |", "| --- | --- | ---",
            "| 熟悉的专业领域 | 证据充分 | 直接答 |",
            "| 相邻领域 | 只能推断 | 答并说明是推断 |",
            "| 私人生活 | 资料空白 | 注意局限 |",
        ])
        self.assertEqual(boundary_actions(text), ([], ["私人生活"], 3))

    def test_extra_column_separator_never_becomes_a_bad_row(self):
        """分隔行比数据行多一列时，同样不能被当成数据。"""
        text = "\n".join([
            "## 边界", "",
            "| 话题 | 证据情况 | 回应方式 |", "| --- | --- | --- | --- |",
            "| 熟悉的专业领域 | 证据充分 | 直接答 |",
            "| 相邻领域 | 只能推断 | 答并说明是推断 |",
            "| 私人生活 | 资料空白 | 说不谈，不硬答 |",
        ])
        self.assertEqual(boundary_actions(text), ([], [], 3))


class ReportCheckPropertyTest(unittest.TestCase):
    """缺陷：附录扫描曾手写 `split("|")`，与锚点正则的判据可能不一致。"""

    def _xref_rows(self, body, appendix):
        rep = CheckReport()
        check_report.check_xref(rep, body, appendix)
        return rep.rows

    def test_missing_anchor_verdict_equals_set_difference(self):
        """随机 300 组：报 BAD 当且仅当 正文锚点 − 附录锚点 非空，且消息列出全部缺失码。"""
        rng = random.Random(SEED)
        for _ in range(300):
            body_codes = rng.sample(range(1, 40), rng.randrange(0, 6))
            app_codes = rng.sample(range(1, 40), rng.randrange(0, 8))
            body = "".join(f"段。[E{code}]\n" for code in body_codes)
            appendix = "| 编号 | 来源 |\n| --- | --- |\n" + "".join(
                f"| E{code} | x |\n" for code in app_codes)
            rows = self._xref_rows(body, appendix)
            bad = [row for row in rows if row[0] == BAD and row[1] == "证据映射"]
            missing = sorted(set(body_codes) - set(app_codes))
            if missing:
                self.assertTrue(bad, (body_codes, app_codes))
                for code in missing:
                    self.assertIn(f"E{code}", bad[0][2], (body_codes, app_codes))
            else:
                self.assertFalse(bad, (body_codes, app_codes))

    def test_verdict_is_permutation_invariant(self):
        """段落顺序不影响判定集合：重排正文与附录，结论必须逐条相同。"""
        rng = random.Random(SEED)
        base = ("".join(f"段。[E{i}]\n" for i in (1, 2, 5)),
                "| 编号 | 来源 |\n| --- | --- |\n| E1 | a |\n| E2 | b |\n| E9 | c |\n")
        expected = self._xref_rows(*base)
        for _ in range(20):
            body_lines = base[0].splitlines()
            app_lines = base[1].splitlines()
            rng.shuffle(body_lines)
            head, rest = app_lines[:2], app_lines[2:]
            rng.shuffle(rest)
            rows = self._xref_rows("\n".join(body_lines), "\n".join(head + rest))
            self.assertEqual(rows, expected)


class CliContractPropertyTest(unittest.TestCase):
    """缺陷：四个 CLI 曾因未导入的名字、类型检查顺序、重复判定而崩或重复报错。"""

    def test_malformed_inputs_never_traceback(self):
        """四个解析器喂畸形文件：退出码落在 0/1/2/3，stderr 不得出现 Traceback。"""
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.md"
            empty.write_text("", encoding="utf-8")
            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text("{", encoding="utf-8")
            bad_jsonl = Path(tmp) / "bad.jsonl"
            bad_jsonl.write_text('{"a": 1}\nnot json\n', encoding="utf-8")
            cases = [
                ("check_report.py", [empty]),
                ("check_report.py", [Path(tmp) / "missing.md"]),
                ("validate_source_scope.py", [tmp, "--claims", bad_jsonl]),
                ("validate_eval_run.py", [bad_json]),
            ]
            for script, args in cases:
                proc = run_cli(script, *args)
                self.assertIn(proc.returncode, (0, 1, 2, 3),
                              f"{script} {args} → rc={proc.returncode}\n{proc.stderr}")
                self.assertNotIn("Traceback", proc.stderr, f"{script} {args}")

    def test_output_is_deterministic(self):
        """同一输入连跑两次，stdout 必须逐字节相同：报告机检不带时间戳或哈希序。"""
        report = testutil.ROOT / "examples" / "example-report.md"
        first = run_cli("check_report.py", report, "--strict")
        second = run_cli("check_report.py", report, "--strict")
        self.assertEqual(first.stdout, second.stdout)

    def test_non_utf8_console_does_not_crash(self):
        """cp1252 控制台下仍要跑完：✓/✗ 与中文不得抛 UnicodeEncodeError。"""
        report = testutil.ROOT / "examples" / "example-report.md"
        for script, args in (("check_report.py", [report]),
                             ("arch_check.py", []),
                             ("quality_check.py", [testutil.ROOT])):
            proc = _run_with_env(script, {"PYTHONIOENCODING": "cp1252"}, *args)
            self.assertIn(proc.returncode, (0, 1, 2, 3), f"{script} rc={proc.returncode}")
            self.assertNotIn("UnicodeEncodeError", proc.stderr, f"{script}")


if __name__ == "__main__":
    unittest.main()
