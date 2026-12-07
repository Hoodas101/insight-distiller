# 架构说明

本文件是工程约束的权威来源。`scripts/arch_check.py` 与 `tests/test_architecture.py` 把这里的规则变成可执行检查；规则变了先改这里，再改检查。

## 一、系统是什么

知微是一个 **SKILL.md 规范下的分析技能包**，不是服务。它有三层：

| 层 | 位置 | 职责 | 谁在读 |
| --- | --- | --- | --- |
| 规则层 | `SKILL.md` + `references/*.md` | 流程、证据纪律、报告格式、授权边界 | 执行任务的模型 |
| 工具层 | `scripts/*.py` | 结构校验、报告机检、草稿生成 | 模型或人 |
| 验证层 | `tests/` + `scripts/arch_check.py` + CI | 防止行为与结构回退 | 维护者 |

数据流只有一条：**材料 → 报告（markdown）→ 可选的运行时 Skill 草稿**。工具不互相调用，也不共享可变状态。

## 二、模块边界

- `scripts/` 顶层只放 **CLI 薄壳**：解析参数、调用内核、打印结果、返回退出码。
- `scripts/insight_core/` 放 **共用内核**：不解析参数、不依赖任何 CLI、可被任意 CLI 或测试导入。
- `scripts/insight_core/<pkg>/` 放 **单 CLI 的私有子包**：只被同包导入，对外只暴露包入口（目前的唯一实例是 `quality/`）。
- 依赖方向固定为 `CLI → insight_core`，禁止反向，也禁止 CLI 之间互相 import。

| 内核模块 | 唯一职责 | 主要调用方 |
| --- | --- | --- |
| `checks.py` | ✓/!/✗ 记录、汇总、退出码、错误清单输出、控制台编码 | 全部 CLI |
| `markdown.py` | frontmatter、分节、表格、附录、中文数字节 | check_report、quality_check、promote |
| `locators.py` | 占位符、URL 提取、可定位性判定 | quality_check、merge_research |
| `urls.py` | 公开 http(s) 地址形状校验 | claim_ledger、locators、download_subtitles |
| `paths.py` | 符号链接检查、原子写入、相对路径校验 | scaffold、claim_ledger、download、srt、eval |
| `schema.py` | 日期、字段、ID、字符串数组校验原语 | 三个清单校验器 |
| `jsonio.py` | JSON / JSONL 读取与坏行记录 | 三个清单校验器、搜索索引 |
| `task_scope.py` | `task-input-scope.json` 结构与范围变更链 | 任务范围 CLI、claim_ledger |
| `claim_ledger.py` | `claims.jsonl` 结构与跨清单关联 | 台账 CLI、quality |

`quality/` 子包内部（只对 `quality_check.py` 服务）：

| 模块 | 唯一职责 |
| --- | --- |
| `context.py` | 读 SKILL.md 与 references/，给出前件、正文、二级分节 |
| `structure.py` | frontmatter、篇幅、绝对路径、身份边界、验证记录、封存隔离、待填占位 |
| `evidence.py` | 来源定位、主张台账结构、事实字段、调研底稿 |
| `integrity.py` | 编号映射与重号、速查/台账数值一致、时效锚点、置信度档次 |
| `method.py` | 方法块、判断内核、判据 |
| `discipline.py` | 使用规则、招式、表达语境、案例库、内在张力 |
| `boundary.py` | 边界三格、局限与调研时间、禁区/覆盖度申报 |
| `pipeline.py` | 判定新旧骨架、固定检查顺序、汇总与退出码 |

## 三、硬约束

1. **单一权威来源**：同一语义只有一处实现。日期判定在 `schema.py`，表格解析在 `markdown.py`，退出码在 `checks.py`。
2. **两个调用方才抽模块**：少于两个真实调用方的共享内核应内联，`arch_check.py` 会报错。
3. **子包只对内开放**：`insight_core/<pkg>/` 是单 CLI 的分解，内部模块只能被同包导入，对外只暴露包入口；同包内每个模块都必须有调用方。共享内核（顶层模块）仍按第 2 条执行。
4. **只依赖标准库**：技能要能在任意宿主直接运行；第三方依赖由 `arch_check.py` 拒绝。
5. **CLI 契约稳定**：脚本名、参数、退出码是对外承诺，重构不得改动。通用取值：`0` 通过 / `1` 未通过 / `2` 无法执行；`download_subtitles.py` 另有 `3`，表示目标文件已存在、拒绝覆盖——它与「未通过」区分开，因为重跑不会改变结果，调用方应改目录或手动处理，而不是重试校验。
6. **新增脚本必须登记**：`SKILL.md` 的工具清单是调用方的唯一索引，未登记的脚本视为死实体。
7. **删除优先**：替代实现上线后，同一批内迁移调用方并删除旧实现，不保留兼容层。
8. **输出编码统一**：每个 CLI 导入后调用一次 `ensure_utf8_console()`。Windows 的 GBK/cp1252 控制台打不出 ✓/✗ 与中文，缺这一行在 CI 的 Windows 作业上直接崩。
9. **版本号两处同源**：`SKILL.md` frontmatter 顶层 `version` 与 `metadata.version` 必须同时写、且相同，两份 README 标同一个 `vX.Y.Z`，由 `arch_check.py` 校验。顶层那处是技能库台账的唯一读取处（`fm.get("version")`），只写 `metadata` 时台账里的版本是空字符串——盘点看得见技能，看不见版本。README 里的 `vX.Y.Z` 写在 releases 徽章的 alt 文本上：可见版本由 badge 从 latest release 自动取，alt 那处是机检锚点，改版本只需改 alt 与 `SKILL.md`。

## 四、改动落点

| 想改什么 | 只改这里 |
| --- | --- |
| 报告必须包含什么、怎么判定 | `scripts/check_report.py`（判定）+ `references/report-template.md`（格式） |
| 运行时 Skill 目录查什么 | `scripts/insight_core/quality/<关注点>.py`（判定）+ 该模块对应的 references 手册 |
| 授权/范围清单字段 | `scripts/insight_core/task_scope.py` 或 `validate_source_scope.py` + `references/*-schema.json` |
| 台账字段 | `scripts/insight_core/claim_ledger.py` + `references/claim-ledger-schema.md` |
| 报告解析规则 | `scripts/insight_core/markdown.py`（所有消费者自动跟随） |
| 结果输出样式与退出码 | `scripts/insight_core/checks.py` |
| 新的架构约束 | 本文件 + `scripts/arch_check.py` + `tests/test_architecture.py` |

## 五、验证

```bash
make verify   # 架构检查 + 单元/契约测试 + 示例报告 strict 机检
make drift    # 仓库与已安装目录是否一致（装了才算数）
```

CI 在 Linux（Python 3.9 / 3.12）与 Windows（3.12）上跑同一组命令。测试失败即视为架构或契约被破坏，不允许只改测试放行。
