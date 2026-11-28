# 重构进度与验证记录

- 基线提交：`e272b42`（v0.1.0）
- 本轮分支：`refactor/arch-governance`（worktree 隔离执行）
- 目标版本：v0.1.1

## 一、基线问题（扫描结果）

| 类别 | 发现 |
| --- | --- |
| 重复实现 | `Report` 类 2 份；表格解析 2 份；可定位判定 2 份近似重复；日期校验 3 份；JSONL 读取 4 份；CLI 错误输出 3 份；符号链接检查 2 份；相对路径校验 2 份 |
| 耦合 | `validate_claim_ledger` 顶层 import 另一个 CLI；`quality_check` 在函数内 import 台账校验器 |
| 死实体 | `path_safety.py`、`source_utils.py` 迁移后应删除；无测试、无 CI、无架构检查 |
| 文档漂移 | 脚本清单缺架构检查；无模块边界说明 |

## 二、已完成的批次

1. **内核抽取**：新建 `scripts/insight_core/`（9 个模块），每个模块 ≥2 个调用方。
2. **CLI 收敛**：13 个 CLI 改为薄壳；`validate_claim_ledger`、`validate_task_input_scope` 只保留参数与输出。
3. **删除旧实现**：`path_safety.py`、`source_utils.py` 删除；所有调用方同批迁移。
4. **测试**：33 项（内核单元 + CLI 契约 + 架构约束），覆盖退出码、拒绝路径、草稿生成、清单校验。
5. **防回归**：`scripts/arch_check.py` + CI（3.9/3.12）+ `make verify`。
6. **文档**：架构说明、3 份 ADR、任务池、README 维护段、CHANGELOG 0.1.1。

## 三、验证证据

| 检查 | 结果 |
| --- | --- |
| `python3 -m unittest discover -s tests` | 33 项通过 |
| `python3 scripts/arch_check.py` | 0 违规 |
| `check_report.py examples/example-report.md --strict` | 10/10 通过，退出码 0 |
| `check_report` 对旧版报告 | 仍如实报缺失（区分度未放水） |
| `quality_check.py <草稿目录>` | 正常输出 4✗3!，无异常栈 |
| 重复实现计数 | 上述 7 类各收敛为 1 处 |
| 规模 | 脚本 3,824 → 4,080 行（+7%，含 180 行架构检查与内核文档）；CLI 由 15 个减至 14 个 |

## 四、行为兼容

- 所有脚本名、参数、退出码不变。
- `check_report.py` 对示例报告输出逐行一致。
- `validate_*` 的错误信息措辞有少量细化（增加解析细节），退出码语义不变。
- 报告模板与 `SKILL.md` 规则未改，历史报告无需重写。

## 五、回滚

分支独立，合并前主干未动。回滚：`git checkout main`（worktree 内）或删除分支；已安装目录用 `make install` 从主干恢复。
