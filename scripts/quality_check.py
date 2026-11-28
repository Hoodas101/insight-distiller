#!/usr/bin/env python3
"""
机检一个人物 Skill 的必备件：结构在不在、证据带没带、有没有会出事故的东西。
它查的是「有没有」，不是「好不好」——能力边界由独立验证回答；静态检查不证明事实或效果。

用法:
    python3 quality_check.py <人物Skill目录 或 SKILL.md 路径>

每一项输出 ✓ / ! / ✗ 和原因；✗ 是结构、安全或可追溯性阻断，! 是待关注项。
仅在产物包含相应事实、方法、案例或判据模块时检查对应字段；资料不足可以不提炼，
但必须避免把空白说成已验证。静态检查不证明来源真实性、分析质量或任务效果。

判定分布在 insight_core/quality/：结构、证据、方法、边界四层，加一个编排层。
本文件只解析参数、调用编排、返回退出码。
"""
import argparse

from insight_core.checks import ensure_utf8_console
from insight_core.quality import run_quality

ensure_utf8_console()


def main(argv=None):
    ap = argparse.ArgumentParser(description="检查分析 Skill 的结构、证据台账与边界；不执行外网事实核验。")
    ap.add_argument("target", help="人物 Skill 目录或其中的 SKILL.md")
    ap.add_argument("--legacy", action="store_true", help="仅审阅旧版结构；结果不可作为当前发布通过")
    args = ap.parse_args(argv)
    return run_quality(args.target, legacy=args.legacy)


if __name__ == "__main__":
    raise SystemExit(main())
