"""CLI 契约测试：退出码与关键输出是脚本对外承诺的行为。"""
import json
import tempfile
import unittest
from pathlib import Path

import testutil
from testutil import FIXTURES, ROOT, run_cli


class ReportCheckTest(unittest.TestCase):
    def test_example_report_passes_strict(self):
        result = run_cli("check_report.py", ROOT / "examples" / "example-report.md", "--strict")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("纪律全过", result.stdout)

    def test_missing_file_returns_2(self):
        result = run_cli("check_report.py", ROOT / "examples" / "missing.md")
        self.assertEqual(result.returncode, 2)

    def test_report_without_evidence_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "bad.md"
            report.write_text("# 人物\n\n一段没有锚点的结论。\n", encoding="utf-8")
            result = run_cli("check_report.py", report)
            self.assertEqual(result.returncode, 1)
            self.assertIn("证据映射", result.stdout)


class ScopeContractTest(unittest.TestCase):
    def test_task_scope_fixture_is_valid(self):
        result = run_cli("validate_task_input_scope.py", FIXTURES / "task-input-scope.json")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_task_scope_rejects_wrong_schema_version(self):
        data = json.loads((FIXTURES / "task-input-scope.json").read_text(encoding="utf-8"))
        data["schema_version"] = "2.0"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope.json"
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            result = run_cli("validate_task_input_scope.py", path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("schema_version", result.stdout)

    def test_source_scope_fixture_is_valid(self):
        result = run_cli("validate_source_scope.py", FIXTURES / "source-scope.json")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_source_scope_rejects_invalid_subject(self):
        data = json.loads((FIXTURES / "source-scope.json").read_text(encoding="utf-8"))
        data["scopes"][0]["subject_type"] = "stranger"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source-scope.json"
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            result = run_cli("validate_source_scope.py", path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("subject_type", result.stdout)

    def _scope_with_claims(self, tmp, claims):
        data = json.loads((FIXTURES / "source-scope.json").read_text(encoding="utf-8"))
        manifest = Path(tmp) / "source-scope.json"
        manifest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        claims_path = Path(tmp) / "claims.jsonl"
        claims_path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in claims), encoding="utf-8"
        )
        return manifest, claims_path

    def test_source_scope_claims_accepts_public_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest, claims = self._scope_with_claims(
                tmp, [{"claim_id": "C1", "sources": [{"scope_class": "public"}],
                       "task_source_id": "SRC001"}],
            )
            result = run_cli("validate_source_scope.py", manifest, "--claims", claims)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_source_scope_claims_reports_private_source_without_scope_id(self):
        # 回归：该分支曾因 Path/json 未导入直接抛 NameError，退出码 1 与“校验不通过”无法区分。
        with tempfile.TemporaryDirectory() as tmp:
            manifest, claims = self._scope_with_claims(
                tmp, [{"claim_id": "C2", "sources": [{"scope_class": "self_private"}]}],
            )
            result = run_cli("validate_source_scope.py", manifest, "--claims", claims)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("private source requires scope_id", result.stdout)

    def test_source_scope_empty_claims_is_reported(self):
        # 空台账不能静默通过：传 --claims 是「要核验这些主张」的显式声明，
        # 空文件等于声明与现实不符；此前只有缺失文件才报错，清空内容反而放过。
        with tempfile.TemporaryDirectory() as tmp:
            manifest, claims = self._scope_with_claims(tmp, [])
            result = run_cli("validate_source_scope.py", manifest, "--claims", claims)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("claims ledger is empty", result.stdout)

    def test_task_input_scope_empty_claims_is_reported(self):
        # 与上一条对称：两个 CLI 对同一份空台账给同一结论。
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "task-input-scope.json"
            manifest.write_bytes((FIXTURES / "task-input-scope.json").read_bytes())
            claims = Path(tmp) / "claims.jsonl"
            claims.write_text("", encoding="utf-8")
            result = run_cli("validate_task_input_scope.py", manifest, "--claims", claims)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("claims ledger is empty", result.stdout)


class TaskScopeChainTest(unittest.TestCase):
    """范围变更链：同一条允许清单一致性规则只应报一次错（G-02）。"""

    SOURCE = {
        "source_id": "SRC001", "source_type": "public_web", "label": "a",
        "current_status": "allowlisted", "authorized_operations": ["read"], "media": None,
        "external_processing": {
            "approval_status": "not_required", "service": None, "purpose": None,
            "data_categories": [], "retention_status": "not_used", "retention_disclosure": None,
            "unknown_retention_accepted": False, "consent_recorded_on": None, "actual_submissions": [],
        },
    }

    def _manifest(self, change_new, current=None):
        second = json.loads(json.dumps(self.SOURCE))
        second["source_id"] = "SRC002"
        return {
            "schema_version": "1.0", "task_id": "TASK-dup-001",
            "current_allowlist": current or ["SRC001"],
            "sources": [json.loads(json.dumps(self.SOURCE)), second],
            "processing_log": [],
            "scope_changes": [{
                "change_id": "CHG001", "changed_on": "2026-01-01", "change_type": "expanded",
                "previous_allowlist": [], "new_allowlist": change_new,
                "inventory_complete": True, "affected_work_item_ids": [],
                "local_cleanup_status": "not_applicable", "evidence_invalidation_status": "complete",
                "resume_status": "paused", "resume_allowlist": None, "unresolved_limits": [],
            }],
        }

    def test_allowlist_mismatch_is_reported_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope.json"
            path.write_text(json.dumps(self._manifest(["SRC002"]), ensure_ascii=False), encoding="utf-8")
            result = run_cli("validate_task_input_scope.py", path)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("latest scope change"), 1, result.stdout)

    def test_matching_allowlist_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope.json"
            both = ["SRC001", "SRC002"]
            path.write_text(json.dumps(self._manifest(both, both), ensure_ascii=False), encoding="utf-8")
            result = run_cli("validate_task_input_scope.py", path)
        self.assertEqual(result.returncode, 0, result.stdout)


class EvalRunContractTest(unittest.TestCase):
    """评测清单：非法类型要退化为可读错误，不能抛栈（G-03）。"""

    def _run(self, tmp, **extra):
        data = {
            "planned_call_ids": ["c1"],
            "calls": [{
                "logical_call_id": "c1", "submitted": True, "returned": True, "attempt_count": 1,
                "single_attempt_guaranteed": True, "schema_valid": True, "semantic_valid": True,
                "raw_output_present": True,
            }],
            "single_attempt_guaranteed": True,
        }
        data.update(extra)
        path = Path(tmp) / "run.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return run_cli("validate_eval_run.py", path)

    def test_valid_run_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_non_array_context_manifests_reports_instead_of_crashing(self):
        # 回归：类型检查曾晚于迭代，`context_manifests: 5` 直接抛 TypeError。
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(tmp, context_manifests=5)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("context_manifests must be an array", result.stdout)

    def test_answers_non_object_is_ignored(self):
        # answers 不是对象时按"没有答案"处理：不参与逐题比对，也不阻断审计。
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run(tmp, answers=[1, 2])
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class ClaimLedgerTest(unittest.TestCase):
    def test_claim_fixture_is_valid(self):
        result = run_cli("validate_claim_ledger.py", FIXTURES / "claims.jsonl")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_rejects_bad_confidence(self):
        row = json.loads((FIXTURES / "claims.jsonl").read_text(encoding="utf-8").strip())
        row["confidence"] = "E"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "claims.jsonl"
            path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
            result = run_cli("validate_claim_ledger.py", path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("confidence", result.stdout)

    def test_task_scope_requires_source_link(self):
        result = run_cli(
            "validate_claim_ledger.py", FIXTURES / "claims.jsonl",
            "--task-scope", FIXTURES / "task-input-scope.json",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("task_source_id", result.stdout)


class ProduceContractTest(unittest.TestCase):
    def test_promote_creates_draft_without_claiming_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "draft"
            result = run_cli(
                "promote_report_to_skill.py",
                ROOT / "examples" / "example-report.md", out,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertTrue((out / "SKILL.md").is_file())
            fidelity = (out / "FIDELITY.md").read_text(encoding="utf-8")
            self.assertIn("未验证", fidelity)
            self.assertTrue((out / "references" / "claims.jsonl").is_file())

    def test_scaffold_then_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "skill"
            scaffold = run_cli("scaffold.py", out, "--person", "测试对象")
            self.assertEqual(scaffold.returncode, 0, scaffold.stderr)
            self.assertTrue((out / "SKILL.md").is_file())
            merged = run_cli("merge_research.py", out)
            self.assertEqual(merged.returncode, 0, merged.stderr)
            self.assertIn("研究摘要", merged.stdout)

    def test_quality_check_missing_dir_returns_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("quality_check.py", Path(tmp) / "empty" / "missing")
        self.assertEqual(result.returncode, 2)


class IndexContractTest(unittest.TestCase):
    """搜索索引校验：evidence_refs 必须能在 claims.jsonl 里找到。"""

    def _build(self, tmp, evidence_refs):
        root = Path(tmp) / "skill"
        (root / "references").mkdir(parents=True)
        (root / "SKILL.md").write_text("# 测试\n\n## M01 选题\n\n先选题。\n", encoding="utf-8")
        (root / "references" / "claims.jsonl").write_text(
            json.dumps({"claim_id": "C1", "text": "选题先于动笔"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (root / "references" / "heuristic-index.jsonl").write_text(
            json.dumps({"id": "M01", "label": "选题", "search_terms": ["选题"],
                        "evidence_refs": evidence_refs}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return root

    def test_valid_index_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._build(tmp, ["C1"])
            result = run_cli("search_distillation_index.py", root, "--validate-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"status": "valid"', result.stdout)

    def test_dangling_evidence_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._build(tmp, ["C9"])
            result = run_cli("search_distillation_index.py", root, "--validate-only")
        self.assertEqual(result.returncode, 2)
        self.assertIn("dangling evidence id C9", result.stderr)


class InstallDriftTest(unittest.TestCase):
    """安装漂移检查：仓库与已安装目录的差异要能报出来，且排除规则与安装共用一份。"""

    def _pair(self, tmp):
        repo = Path(tmp) / "repo"
        target = Path(tmp) / "installed"
        for root in (repo, target):
            (root / "scripts").mkdir(parents=True)
            (root / "SKILL.md").write_text("# 测试\n", encoding="utf-8")
            (root / "scripts" / "a.py").write_text("print(1)\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "only-in-repo.py").write_text("x = 1\n", encoding="utf-8")
        return repo, target

    def test_identical_tree_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, target = self._pair(tmp)
            result = run_cli("check_install_drift.py", "--repo", repo, "--target", target)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_missing_file_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, target = self._pair(tmp)
            (repo / "scripts" / "b.py").write_text("print(2)\n", encoding="utf-8")
            result = run_cli("check_install_drift.py", "--repo", repo, "--target", target)
        self.assertEqual(result.returncode, 1)
        self.assertIn("未安装：scripts/b.py", result.stdout)

    def test_changed_file_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, target = self._pair(tmp)
            (target / "scripts" / "a.py").write_text("print(9)\n", encoding="utf-8")
            result = run_cli("check_install_drift.py", "--repo", repo, "--target", target)
        self.assertEqual(result.returncode, 1)
        self.assertIn("内容不同：scripts/a.py", result.stdout)

    def test_extra_file_in_target_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, target = self._pair(tmp)
            (target / "STALE.md").write_text("旧文件\n", encoding="utf-8")
            result = run_cli("check_install_drift.py", "--repo", repo, "--target", target)
        self.assertEqual(result.returncode, 1)
        self.assertIn("多余：STALE.md", result.stdout)

    def test_missing_target_returns_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, target = self._pair(tmp)
            result = run_cli("check_install_drift.py", "--repo", repo, "--target", target / "nope")
        self.assertEqual(result.returncode, 2)

    def test_print_excludes_lists_install_patterns(self):
        result = run_cli("check_install_drift.py", "--print-excludes")
        self.assertEqual(result.returncode, 0)
        for pattern in ("tests/", "docs/", ".github/"):
            self.assertIn(pattern, result.stdout.split())


if __name__ == "__main__":
    unittest.main()
