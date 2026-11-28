"""Skill 目录机检内核：结构、证据、方法、边界四层与编排。

对外只暴露 `run_quality`。CLI 薄壳不直接引用子模块，检查分组以后再变
也不会牵动调用方。
"""
from __future__ import annotations

from insight_core.quality.pipeline import run_quality

__all__ = ["run_quality"]
