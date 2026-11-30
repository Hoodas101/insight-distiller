# 重构进度与验证记录

> **已归档：记录 0.1.0 → 0.1.2 的过程，不再随版本更新。**
> 文中「113 项测试」等数字是该批次当时的快照；当前状态见 [`task-pool.md`](task-pool.md)，
> 逐版变更见 [`CHANGELOG.md`](../CHANGELOG.md)。文内 `refactor/arch-governance` 分支已于 2026-11-29 合并后删除，
> 查历史用 `git log 373d3b6`。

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

## 六、0.1.2 批次（任务池收尾）

| 批次 | 内容 | 验证 |
| --- | --- | --- |
| 拆分 `quality_check` | CLI 786 → 33 行；判定进 `insight_core/quality/` 8 个模块；`arch_check.py` 加子包规则 | 同夹具输出与拆分前逐字节一致（当前格式 + `--legacy`），退出码一致 |
| 报告机检边界 | `tests/test_check_report.py` 7 项 | 空报告/英文报告不抛栈；超长锚点链、表格行内锚点按规则放行；`--strict` 语义正确 |
| references 合并 | 研究类两件合并为 `research-playbook.md`；提炼类两件按 ADR 0005 不合并 | `arch_check.py` 死实体检查通过；无残留指向已删文件名 |
| 安装漂移 | `check_install_drift.py` + `make drift`；排除表与 `make install` 共用 | 6 项契约测试；真实安装目录比对 |
| Windows 可移植 | CI 加 `windows-latest`；`testutil.run_cli` 显式 UTF-8 | `LC_ALL=C` 下 113 项全绿（模拟非 UTF-8 控制台） |
| 索引解析复用 | `_read_claim_ids` 改用 `read_jsonl` | 新增 2 项索引契约测试 |

验证快照：`make verify` → 架构 0 违规、113 项测试通过、示例报告 strict 10/10。
