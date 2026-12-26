"""v0.1.8 升级回归与契约测试：覆盖报告机检补盲、字幕增强、升维对齐、研究工作区与多宿主安装。"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import testutil  # noqa: F401
from testutil import ROOT, run_cli

EXAMPLE = ROOT / "examples" / "example-report.md"


def _example_text() -> str:
    return EXAMPLE.read_text(encoding="utf-8")


class CheckReportV018Test(unittest.TestCase):
    def _check(self, text: str, *flags: str):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "report.md"
            p.write_text(text, encoding="utf-8")
            return run_cli("check_report.py", p, *flags)

    def test_appendix_prose_only_ecode_is_not_counted_as_indexed(self):
        text = _example_text().replace("行业均值。[E03]", "行业均值。[E03/E99]", 1)
        text += "\n注：背景材料 E99 未列入附录表。\n"
        res = self._check(text)
        self.assertEqual(res.returncode, 1)
        self.assertIn("E99", res.stdout)

    def test_english_inline_anchor_is_blocking(self):
        text = _example_text().replace("反着来。[E05]", "反着来。[E05] verified by team.", 1)
        res = self._check(text)
        self.assertEqual(res.returncode, 1)
        self.assertIn("段落内部行内锚点", res.stdout)

    def test_overlong_summary_and_pronoun_openers_warn(self):
        text = _example_text().replace(
            "**一句话总纲**：做决策的根子是先算退出成本，再算进场收益。",
            "**一句话总纲**：做决策的根子是先算退出成本再算进场收益，同时还要兼顾渠道溢价、供应链韧性与长期品牌信任的动态平衡机制。",
            1,
        )
        text = text.replace("1. 面对新品类", "1. 他面对新品类", 1).replace("2. SKU 上新", "2. 他把 SKU 上新", 1)
        res = self._check(text, "--strict")
        self.assertEqual(res.returncode, 1)
        self.assertIn("总纲与结论", res.stdout)
        self.assertIn("他/她", res.stdout)

    def test_unhedged_superlative_without_boundaries_warns(self):
        text = _example_text().replace("先算退出成本", "必然先算退出成本", 1)
        start = text.index("## 十三、使用边界")
        end = text.index("## 附录 A｜证据索引")
        stripped = text[:start] + "\n验证状态：本轮未做独立验证\n\n" + text[end:]
        res = self._check(stripped, "--strict")
        self.assertEqual(res.returncode, 1)
        self.assertIn("最高级词限定", res.stdout)

    def test_ai_cliche_density_warns(self):
        text = _example_text().replace(
            "## 四、关键发现",
            "## 四、关键发现\n\n此外，值得注意的是，这不是保守而是克制；总的来说，这不是运气而是方法；不仅如此，由此可见这不是偶然而是能力。",
            1,
        )
        res = self._check(text, "--strict")
        self.assertEqual(res.returncode, 1)
        self.assertIn("行文去AI味", res.stdout)

    def test_not_but_with_comma_is_detected(self):
        text = _example_text().replace(
            "## 四、关键发现",
            "## 四、关键发现\n\n这不是保守，而是克制；这不是运气，而是方法；这不是偶然，而是能力。",
            1,
        )
        res = self._check(text, "--strict")
        self.assertEqual(res.returncode, 1)
        self.assertIn("行文去AI味", res.stdout)

    def test_json_missing_file_returns_valid_json(self):
        res = run_cli("check_report.py", "/nonexistent/report.md", "--json")
        self.assertEqual(res.returncode, 2)
        data = json.loads(res.stdout)
        self.assertFalse(data["passed"])
        self.assertEqual(data["exit_code"], 2)
        self.assertIn("error", data)

    def test_json_output_is_valid_and_matches_exit_code(self):
        res = run_cli("check_report.py", EXAMPLE, "--strict", "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertTrue(data["passed"])
        self.assertEqual(data["exit_code"], 0)
        self.assertEqual(data["counts"]["bad"], 0)
        self.assertEqual(data["counts"]["warn"], 0)
        self.assertGreaterEqual(len(data["checks"]), 12)


class SrtTranscriptV018Test(unittest.TestCase):
    SAMPLE = (
        "1\n00:00:05,000 --> 00:00:12,000\n嗯，那个，就是说我们先算退出成本。\n\n"
        "2\n00:00:13,000 --> 00:00:25,000\n然后呢，对吧，如果算不清就不进这个品类。\n\n"
        "3\n00:01:40,000 --> 00:01:55,000\n啊，第二个原则是不给渠道独家授权，因为定价权不能交出去。\n"
    )

    def test_keep_timestamps_clean_fillers_and_chunking(self):
        with tempfile.TemporaryDirectory() as tmp:
            srt = Path(tmp) / "in.srt"
            out = Path(tmp) / "out.txt"
            srt.write_text(self.SAMPLE, encoding="utf-8")
            res = run_cli(
                "srt_to_transcript.py", srt, out,
                "--keep-timestamps", "--clean-fillers", "--chunk-size", "45",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            content = out.read_text(encoding="utf-8")
            self.assertIn("[00:00:05] 我们先算退出成本。", content)
            self.assertIn("[00:01:40]", content)
            self.assertIn("=== 分段 01/", content)
            self.assertNotIn("就是说", content)
            self.assertNotIn("然后呢", content)

    def test_clean_fillers_preserves_meaningful_compound_words(self):
        sample = "1\n00:00:01,000 --> 00:00:06,000\n那个方案其实很稳，就是说服团队花了三个月。\n"
        with tempfile.TemporaryDirectory() as tmp:
            srt = Path(tmp) / "in.srt"
            out = Path(tmp) / "out.txt"
            srt.write_text(sample, encoding="utf-8")
            res = run_cli("srt_to_transcript.py", srt, out, "--keep-timestamps", "--clean-fillers")
            self.assertEqual(res.returncode, 0, res.stderr)
            content = out.read_text(encoding="utf-8")
            self.assertIn("那个方案其实很稳，就是说服团队花了三个月。", content)

    def test_negative_chunk_size_returns_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            srt = Path(tmp) / "in.srt"
            srt.write_text(self.SAMPLE, encoding="utf-8")
            res = run_cli("srt_to_transcript.py", srt, "--chunk-size", "-10")
            self.assertEqual(res.returncode, 2)


class PromoteV018Test(unittest.TestCase):
    def test_promoted_draft_passes_claim_ledger_index_and_quality_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            rep = Path(tmp) / "report.md"
            # 给附录 A 第 2 列（出处与定位）补入可定位时间码，验证升维后可直接 0 阻断通过 quality_check
            text = _example_text()
            app_start = text.index("## 附录 A｜证据索引")
            body, app = text[:app_start], text[app_start:]
            fixed_lines = []
            for line in app.splitlines():
                if line.startswith("| [E") and line.endswith("|"):
                    parts = line.split("|")
                    if len(parts) >= 4:
                        parts[2] = parts[2].rstrip() + " 00:12:30 "
                        line = "|".join(parts)
                fixed_lines.append(line)
            rep.write_text(body + "\n".join(fixed_lines) + "\n", encoding="utf-8")

            out = Path(tmp) / "promoted"
            p_res = run_cli("promote_report_to_skill.py", rep, out, "--with-index")
            self.assertEqual(p_res.returncode, 0, p_res.stdout + p_res.stderr)

            c_res = run_cli("validate_claim_ledger.py", out / "references/claims.jsonl", "--require-provenance")
            self.assertEqual(c_res.returncode, 0, c_res.stdout + c_res.stderr)

            i_res = run_cli("search_distillation_index.py", out, "--validate-only")
            self.assertEqual(i_res.returncode, 0, i_res.stdout + i_res.stderr)

            q_res = run_cli("quality_check.py", out)
            self.assertEqual(q_res.returncode, 0, q_res.stdout + q_res.stderr)
            self.assertIn("状态：未验证", (out / "FIDELITY.md").read_text(encoding="utf-8"))


class ScaffoldResearchV018Test(unittest.TestCase):
    def test_research_mode_creates_valid_scope_and_prior(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            s_res = run_cli("scaffold.py", ws, "--person", "示例对象", "--mode", "research")
            self.assertEqual(s_res.returncode, 0, s_res.stdout + s_res.stderr)
            self.assertTrue((ws / "research/00-prior.md").is_file())
            self.assertTrue((ws / "notes").is_dir())
            self.assertTrue((ws / "sources").is_dir())
            v_res = run_cli("validate_task_input_scope.py", ws / "task-input-scope.json")
            self.assertEqual(v_res.returncode, 0, v_res.stdout + v_res.stderr)


class InstallScriptV018Test(unittest.TestCase):
    def test_install_then_drift_passes(self):
        with tempfile.TemporaryDirectory() as tmp_home:
            env = dict(os.environ, HOME=tmp_home)
            inst = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "--target", "claude"],
                capture_output=True, text=True, encoding="utf-8", env=env,
            )
            self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
            drft = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "--target", "claude", "--drift"],
                capture_output=True, text=True, encoding="utf-8", env=env,
            )
            self.assertEqual(drft.returncode, 0, drft.stdout + drft.stderr)


if __name__ == "__main__":
    unittest.main()
