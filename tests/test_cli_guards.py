"""四个此前零测试的 CLI 的基础行为：输入清洗与拒绝路径。

G-04。审计在无测试区域复现了两个崩溃（--claims 的 NameError、
畸形清单的 TypeError），说明“没测过的脚本”实际等于“没验证过的承诺”。
这里只锁住不依赖网络与外部程序的分支：字幕清洗、引文区间、下载前的拒绝路径。
`download_subtitles` 的真实下载需要 yt-dlp 与网络，不在此文件覆盖。
"""
import json
import tempfile
import unittest
from pathlib import Path

import testutil  # noqa: F401  确保 scripts/ 在导入路径中
from testutil import run_cli

SRT = (
    "1\n00:00:01,000 --> 00:00:03,000\n他先算退出成本。\n\n"
    "2\n00:00:03,000 --> 00:00:05,000\n<font color=\"#fff\">他先算退出成本。</font>\n\n"
    "3\n00:00:05,000 --> 00:00:07,000\n再谈上限。\n"
)


class SrtTranscriptTest(unittest.TestCase):
    """字幕清洗：去掉序号/时间码/标签/滚动重复行，且不覆盖原件。"""

    def test_cleans_srt_to_paragraphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.srt"
            src.write_text(SRT, encoding="utf-8")
            result = run_cli("srt_to_transcript.py", src)
            self.assertEqual(result.returncode, 0, result.stderr)
            out = Path(tmp) / "a_transcript.txt"
            text = out.read_text(encoding="utf-8")
        self.assertEqual(text, "他先算退出成本。\n\n再谈上限。")
        self.assertNotIn("-->", text)
        self.assertEqual(text.count("他先算退出成本"), 1, "滚动字幕的重复行应被去掉")

    def test_refuses_to_overwrite_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.srt"
            src.write_text(SRT, encoding="utf-8")
            out = Path(tmp) / "a_transcript.txt"
            out.write_text("旧内容\n", encoding="utf-8")
            result = run_cli("srt_to_transcript.py", src)
            self.assertEqual(result.returncode, 1)
            self.assertIn("未覆盖", result.stderr)
            self.assertEqual(out.read_text(encoding="utf-8"), "旧内容\n")

    def test_refuses_when_output_equals_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.srt"
            src.write_text(SRT, encoding="utf-8")
            result = run_cli("srt_to_transcript.py", src, src)
            self.assertEqual(result.returncode, 1)
            self.assertIn("拒绝覆盖字幕原件", result.stderr)
            self.assertEqual(src.read_text(encoding="utf-8"), SRT)

    def test_empty_subtitle_creates_no_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.srt"
            src.write_text("1\n00:00:01,000 --> 00:00:02,000\n\n", encoding="utf-8")
            result = run_cli("srt_to_transcript.py", src)
            self.assertEqual(result.returncode, 1)
            self.assertFalse((Path(tmp) / "a_transcript.txt").exists())


class QuoteEvidenceTest(unittest.TestCase):
    """引文区间：必须与正文完全一致（码点下标），非法区间不静默通过。"""

    ANSWER = "他先算退出成本，再谈上限。"

    def _check(self, tmp, quote=None, start=None, end=None):
        quote = self.ANSWER[2:8] if quote is None else quote
        start = self.ANSWER.index(quote) if start is None else start
        end = start + len(quote) if end is None else end
        answer = Path(tmp) / "answer.txt"
        answer.write_text(self.ANSWER, encoding="utf-8")
        source = Path(tmp) / "check.json"
        source.write_text(json.dumps({
            "factual_claims": [{"claim": "他先算退出成本", "quote": quote,
                                "start_cp": start, "end_cp": end, "status": "supported"}],
            "scope_statements": [], "process_statements": [], "non_claims": [],
        }, ensure_ascii=False), encoding="utf-8")
        return answer, source

    def test_exact_span_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            answer, source = self._check(tmp)
            result = run_cli("validate_quote_evidence.py", answer, source)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('"status": "PASS"', result.stdout)

    def test_mismatched_span_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 引文本身存在于正文，但下标指向另一段，不能算通过
            answer, source = self._check(tmp, quote="再谈上限。", start=0, end=4)
            result = run_cli("validate_quote_evidence.py", answer, source)
        self.assertEqual(result.returncode, 1)
        self.assertIn("exact contiguous substring", result.stdout)

    def test_out_of_range_offsets_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            answer, source = self._check(tmp, start=0, end=999)
            result = run_cli("validate_quote_evidence.py", answer, source)
        self.assertEqual(result.returncode, 1)
        self.assertIn("0 <= start_cp < end_cp", result.stdout)

    def test_output_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            answer, source = self._check(tmp)
            out = Path(tmp) / "report.json"
            first = run_cli("validate_quote_evidence.py", answer, source, "--output", out)
            self.assertEqual(first.returncode, 0, first.stderr)
            before = out.read_text(encoding="utf-8")
            second = run_cli("validate_quote_evidence.py", answer, source, "--output", out)
            after = out.read_text(encoding="utf-8")
        self.assertEqual(second.returncode, 2)
        self.assertEqual(after, before)


class SubtitleDownloadGuardTest(unittest.TestCase):
    """下载前的拒绝路径：只接受公开 YouTube 地址，不安装、不覆盖。"""

    def test_non_video_host_is_rejected_before_any_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("download_subtitles.py", "https://vimeo.com/1", tmp)
        self.assertEqual(result.returncode, 2)
        self.assertIn("YouTube", result.stderr)

    def test_local_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("download_subtitles.py", "file:///tmp/a.mp4", tmp)
        self.assertEqual(result.returncode, 2)
        self.assertIn("仅接受公开 YouTube", result.stderr)


if __name__ == "__main__":
    unittest.main()
