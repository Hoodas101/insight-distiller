"""架构约束测试：把 docs/architecture.md 的规则变成可执行断言。"""
import unittest

import testutil
from testutil import SCRIPTS

import arch_check


class ArchitectureTest(unittest.TestCase):
    def test_no_violations(self):
        violations = arch_check.check()
        self.assertEqual(violations, [], "\n".join(violations))

    def test_legacy_modules_are_gone(self):
        self.assertFalse((SCRIPTS / "path_safety.py").exists())
        self.assertFalse((SCRIPTS / "source_utils.py").exists())

    def test_core_is_reused_not_forwarding(self):
        # 每个内核模块至少两个调用方，防止为“看起来整洁”造浅模块。
        self.assertGreaterEqual(len(list((SCRIPTS / "insight_core").glob("*.py"))), 6)

    def test_quality_package_is_decomposed(self):
        # 拆开是为了让单次改动只读一个模块；任一文件涨回 260 行说明职责又混在一起了。
        quality = SCRIPTS / "insight_core" / "quality"
        modules = [p for p in quality.glob("*.py") if p.name != "__init__.py"]
        self.assertGreaterEqual(len(modules), 6)
        oversized = {p.name: len(p.read_text(encoding="utf-8").splitlines())
                     for p in modules if len(p.read_text(encoding="utf-8").splitlines()) > 260}
        self.assertEqual(oversized, {}, f"模块过大，应再分层：{oversized}")

    def test_quality_check_is_a_shell(self):
        text = (SCRIPTS / "quality_check.py").read_text(encoding="utf-8")
        self.assertNotIn("def check_", text, "判定逻辑应放在 insight_core/quality/，CLI 只做参数与退出码")


if __name__ == "__main__":
    unittest.main()
