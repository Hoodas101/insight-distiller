# 优化任务池

按"价值 ÷ 风险"排序。做完的留结论，没做的写清为什么暂缓，避免下一轮重复调研。

## 待确认（需产品决策）

| # | 事项 | 价值 | 风险/成本 | 现状 |
| --- | --- | --- | --- | --- |
| 1 | 报告模板 21 节是否为全面蒸馏的最优结构（或按任务类型给"最小版/全面版"两档） | 中：直接影响读者负担 | 高：属产品决策，需真实用户反馈 | 未定；上一轮已提出，本轮不擅自改 |
| 2 | 是否公开一份真实对象的示范报告 | 中：可信度 | 高：涉及对象授权与隐私 | 未定 |
| 3 | 两份报告模板是否抽公共块（锚点、基线与增量账本、审校、证据索引四处规则重复） | 中：改规则要同步改两处 | 高：两类任务本就该分化，合并会稀释各自重点；需先确认哪些规则真正共用 | 未定；不给决策时保持现状 |

## 暂缓（有触发条件再做）

触发条件一列写成**可观测信号**，不写理由——理由写在"为什么"，信号决定"什么时候动手"。判据不明的条目不列入，避免下一轮又从头调研。

| # | 事项 | 触发条件（可观测信号） | 成本 | 需拍板 |
| --- | --- | --- | --- | --- |
| 1 | `core-extraction.md` 与 `extraction-framework.md` 合并 | 有使用者反馈「读两份太累」，或两份内容矛盾已导致蒸馏结果的读法分歧。理由见 ADR 0005：两者读取时机不同，合并会让常态路径多载入只在多源综合时才用的规则 | 中（改常态加载路径） | 是 |
| 2 | 报告模板瘦身成「最小版 / 全面版」两档 | 与 #1 同一个决策，不单独触发；见「待确认 1」 | 中 | 是 |
| 3 | CI 矩阵补 3.10 / 3.11 | 出现与特定小版本相关的失败（如某版本的 `re` 语义或 `Decimal` 上下文差异）。当前矩阵为 3.9 / 3.12 / windows | 低（改一行矩阵） | 否 |
| 4 | 升级 CI 的 action 版本（`checkout@v4` / `setup-python@v5` → v7） | GitHub 真的停掉 v4/v5，或某批次顺带升级时一并处理。现在只有 Node 20 弃用警告，强制以 Node 24 运行仍绿，不为消警告单独改 CI | 低 | 否 |
| 5 | `srt_to_transcript.py` 接入 `paths.write_text_new` | 要改这个脚本时一并定。卡点：脚本自带一套「符号链接检查 + 临时文件 + hard link」，与 `paths.py` 重复；但 `--force` 要「原子替换」而 `write_text_new` 只做「不覆盖」——要么给内核加替换变体（增实体），要么在 force 分支保留 `os.replace` | 中（可能增实体） | 是 |
| 6 | `download_subtitles.py` 的真实下载分支测试 | 该分支出现真实故障，或要改下载策略。需要 yt-dlp 与网络，当前只覆盖拒绝路径 | 中 | 否 |

**分组**：#3 / #4 / #6 等外部信号，不主动动；#1 / #2 / #5 要产品判断才能动，且三者改动都会让常态路径变重——没有真实痛点支撑就是净增成本。**当前结论：六条一条都不用动。**

## 已完成

| 事项 | 结果 |
| --- | --- |
| 空 `claims.jsonl` 两个 CLI 判定不同 | `validate_task_input_scope` 报「claims ledger is empty」，`validate_source_scope --claims` 静默通过（rc=0）。根因不是「重复实现」而是两处各查不同字段、只有一处做了空台账判定。补上后两处同结论；有内容时仍 rc=0。本地无第三方调用，影响面 0；新增对称契约测试 2 项（0.1.7） |
| `boundary_actions` 缺「回应方式」列被判「齐」 (F1) | 两列表每行 `len(cells) < 3` 被跳过、`bad` 为空 → 报 ✓。改为返回 `(缺列的行, 不合格的格子, 数据行数)`，缺列报 ✗ 并列出涉及行；本地 90 个含边界表的 Skill 修复前后差分 0 处变化；新增单元 + 端到端各 1 项（0.1.5） |
| `boundary_actions` 三格表只写 2 行被判「不是表格」 (F2) | `len(rows) < 4` 把「表头 + 2 行」当成「不是表格」→ 关键词在正文别处出现就报 ✓。改为按表头识别三格表并回真实数据行数，`check_boundary` 对行数 < 3 报 ✗；非三格表仍回 `None`（0.1.6） |
| `boundary_actions` 三格分隔行少尾竖线被当数据行 (F3) | `\| --- \| --- \| ---` 少尾竖线时 cells 恰好 3 格，绕过缺列分支落进内容判定，报错文案出现「---、私人生活」并占掉 `bad[:3]` 名额。分隔行判定提前到所有分支之前（0.1.6） |
| `validate_source_scope.py --claims` 崩溃 | `Path`/`json` 未导入，必抛 `NameError`；改用 `read_jsonl`，新增 2 项契约测试，探针确认旧实现下变红（0.1.3） |
| `validate_eval_run.py` 类型检查顺序 | `context_manifests` 非数组时抛 `TypeError`；检查提到迭代之前，新增 3 项契约测试（0.1.3） |
| `task_scope.py` 重复判定 | 允许清单不一致报两次错；删掉后置重复块，新增 2 项契约测试（0.1.3） |
| 表格解析部分归一 | `check_report` 附录扫描改用 `markdown.table_rows`，新旧输出逐字节一致；`quality/boundary` 试过后回退——它靠行数探测表格，`table_rows` 会丢掉畸形分隔行，导致 2 行数据表被放行（假 OK）。已加测试钉住该形态（0.1.3） |
| 四个零测试 CLI 的特征测试 | 新增 `tests/test_cli_guards.py` 10 项；真实下载分支见暂缓 6（0.1.3） |
| `parse_timecode` 清理 | 去掉重复表达式；保留对超长数字串的 `ValueError` 捕获（`int()` 4300 位上限），并加 3 项测试（0.1.3） |
| `download_subtitles` 退出码 3 | 记为文档既有约定，不改代码（`architecture.md` 硬约束 5） |
| 拆分 `quality_check.py`（786 行 → CLI 33 行 + `insight_core/quality/` 8 个模块） | 拆分前后对同一夹具输出逐字节一致（当前格式与 `--legacy`），63 项特征测试全绿；`arch_check.py` 增加子包规则。见 ADR 0004 |
| 补 `check_report` 边界用例 | `tests/test_check_report.py` 7 项：空报告、英文报告、超长锚点链、锚点后接文字、锚点独占一行、表格行内锚点、`--strict` 语义 |
| 合并研究类 references | `research-routing-playbook.md` 并入 `research-playbook.md`；重复的"不扩大授权/不按数量"声明收敛。见 ADR 0005 |
| Windows CI | `windows-latest` + Python 3.12；`tests/testutil.py` 显式以 UTF-8 读子进程输出，已在 `LC_ALL=C` 下验证 |
| 安装漂移检测 | `scripts/check_install_drift.py` + `make drift`；安装排除表由脚本 `--print-excludes` 提供，`make install` 与漂移检查共用一份 |
| `search_distillation_index._read_claim_ids` 复用 `read_jsonl` | 手写解析删除；新增 2 项契约测试（合法索引、悬空 evidence id） |
| 英文 README | `README.en.md`，与中文版同结构；两版互链 |

## 现状规模

- 脚本 15 个 CLI + 17 个内核模块（含 `quality/` 子包 8 个）；测试 158 项。
- `make verify`：架构 0 违规 + 158 项测试 + 示例报告 strict 10/10。
