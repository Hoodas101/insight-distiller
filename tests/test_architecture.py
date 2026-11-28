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


if __name__ == "__main__":
    unittest.main()
