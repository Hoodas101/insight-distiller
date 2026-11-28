# ADR 0004：`quality_check` 拆为私有子包

- 状态：已采纳（2026-11-28）
- 背景：`quality_check.py` 786 行、20+ 检查项、46 个检查项标签集中在一个 CLI。改一项要通读全文，两处规则容易写得不一样。拆分前置条件是先冻结判定——63 项特征测试（`tests/test_quality_check.py` + `tests/quality_fixture.py`）已完成，并已用三个变异探针验证灵敏度。
- 决策：
  1. 判定按关注点分到 `scripts/insight_core/quality/`：`context`（读）、`structure`（必备件与安全底线）、`evidence`（证据在场）、`integrity`（证据自洽）、`method`（方法层）、`discipline`（运行纪律与表达）、`boundary`（边界与申报）、`pipeline`（编排）。
  2. CLI 只解析参数、调用 `run_quality`、返回退出码。
  3. 子包内部模块只允许同包导入；对外只暴露包入口 `run_quality`。
- 理由：每个文件 50–200 行，单次改动只需读一个模块；检查项顺序集中在 `pipeline.run_current`，不再散落在长函数里。
- 代价：新增检查要在 `pipeline` 登记一次；子包引入「私有」这一层概念，`arch_check.py` 需要额外规则（已实现：子包内部模块不得被同包外导入，且不得无同包调用方）。
- 证据：拆分前后对同一夹具输出逐字节一致（当前格式与 `--legacy` 两条路径），退出码一致，96 项测试全绿。
