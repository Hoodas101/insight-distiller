# Changelog

## 0.1.8 — 2026-12-25

能力全面升级与工程补盲批次（融合 `nuwa-skill` 方法论优势 + 知微自身源码审计修复）。`SKILL.md` 体积压减 **64.4%**（44.7 KB → 15.9 KB），报告机检从 10 项扩展至 13 项并支持 `--json`，升维草稿与研究工作区全链路对齐校验器。

### 能力与文档升级
- **入口瘦身与按需路由**：`SKILL.md` 采用「放手走 / 照着走」+「12 条知微窄桥红线表」+「按需读取路由表」重构；行文与版式正典抽离至 `references/writing-craft.md`，消除多处重复漂移。
- **模糊需求诊断入口**：新增 `references/diagnose-playbook.md`（10 维需求映射、最多 2 轮追问、优先复用本地已有 Skill、推荐 2–3 个带局限说明的差异化候选）。
- **多对象横向对比**：新增 `references/comparison-playbook.md`（统一口径对照、分歧根因三拆：信息/激励/模型、共同盲区审计）。
- **特殊场景与受限降级**：新增 `references/special-cases.md`（主题框架蒸馏、蒸馏自己、非公众人物、冷门 <10 源、无子代理串行与小窗口分会话断点续跑）。
- **采集、双档模板与盲评强化**：`research-playbook.md` 补齐 6 路子代理任务书、中文信源黑白名单与增量 ≥8 条过关门；`report-template.md` 明确「轻量定向 7 节 / 全面 21 节」双档与「形状跟人走」；`validation-playbook.md` 补齐封存件反金句铁律、盲评去身份清洗三件套、两步任务盲评与 7 类故障诊断表；`skill-template.md` 补充可选领域检查脚本范式；`stability-playbook.md` 区分增量更新与跨版升级。

### 工具链与机检修复
- **`check_report.py` + `insight_core/checks.py`**：
  - 修复附录 A 映射误放行（仅采信附录 A 表格第一列 E 码，正文散落提及不再被误判为已定位）；
  - 修复英文行内锚点漏检；
  - 新增「一句话总纲与结论规范」「最高级词限定」「行文去 AI 味轻检」及 `--json` 机器可读输出。
- **`srt_to_transcript.py`**：向后兼容新增 `--keep-timestamps`（段首保留 `[HH:MM:SS]` 锚点）、`--clean-fillers`（口水词降噪与压缩率统计）、`--chunk-size N`（长访谈分段标记）。
- **`promote_report_to_skill.py`**：消除破坏性字符硬截断，补齐招式/启发式/张力抽取；`SKILL.md`（边界三格表/来源/交付申报）与 `claims.jsonl`（含 `--require-provenance`）直接对齐 `quality_check.py` 与 `claim_ledger.py`，新增 `--with-index` 生成合规索引草稿。
- **`scaffold.py`**：新增 `--mode research` 一键初始化研究工作区（`research/00-prior.md`、`task-input-scope.json`、`notes/`、`sources/`）。
- **`install.sh`**：新增多宿主一键安装与漂移检测脚本（支持 `cc-switch / claude / workbuddy / gemini / codex / all`，无 `rsync` 时自动回退纯 Python 标准库同步）。

### 测试
- 新增 `tests/test_v018_upgrades.py`（11 项端到端与契约测试），测试总数 **158 → 169**，`make verify` 全绿。

## 0.1.7 — 2026-12-05

清掉暂缓 7。**一处判定变严**：`validate_source_scope.py --claims` 指向空台账时由「✓ 通过」改为 ✗；其余输出与退出码不变，示例报告仍 10/10。

### 修复
- 空 `claims.jsonl` 在两个 CLI 里结论相反：`validate_task_input_scope` 报「claims ledger is empty」（rc=1），`validate_source_scope --claims` 静默通过（rc=0）。同一份台账，删掉文件会报错、清空内容反而放过。
- 两处的 `validate_claim_links` 不是重复实现：内核版查 `task_source_id` 是否仍在白名单，CLI 版查 `scope_class` / `scope_id` 是否与清单一致，字段不同、用途不同，不该合并。差异只在「空台账怎么算」这一条，补齐即可。
- 传 `--claims` 是「要核验这些主张」的显式声明，空文件等于声明与现实不符，按错误处理与缺文件时的行为对齐。

### 测试
- 对称契约 2 项：两个 CLI 对同一份空台账都 rc=1 且文案含 `claims ledger is empty`；有内容时仍 rc=0。
- 变异探针：删掉新增的空台账判定 → 对应用例变红，源码逐字节还原。测试总数 156 → 158。

## 0.1.6 — 2026-12-05

清掉 0.1.4 审计留下的暂缓 8 两项。**两处判定变严**：三格表数据行 < 3 时报缺格（原报 ✓）；分隔行不再被算成坏格（原报错文案里出现 `---`）。其余输出与退出码不变，示例报告仍 10/10。

### 修复
- **F2 三格表只写 2 行被放行**：`len(rows) < 4` 把「表头 + 2 行数据」当成「不是表格」回 `None`，交给关键词检查；三格关键词若在正文别处出现过就一路通过，报「✓ 齐」。现在先按表头识别三格表（含「话题 / 场景 / 领域 / 情境」），再返回真实数据行数，`check_boundary` 对「行数不足 → 缺列 → 内容不合格」三路分别报 ✗。非三格表（局限表、覆盖度表）仍回 `None`，保持原来的关键词兜底。
- **F3 分隔行被当数据行**：`| --- | --- | ---` 少尾竖线时 `split("|")` 恰好 3 格，绕过 `len(cells) < 3` 的缺列分支落进内容判定，`---` 不含动作词就进了 `bad`，报错文案变成「这些格子的回应方式不是动作：---、私人生活」。现在 `_is_separator` 提到所有判定之前，只要每格只由 `-` 与 `:` 组成就跳过，不再看它在第几行、有几格。
- 影响面：本地 **885** 个 Skill（三个安装根去重），新旧两版 `quality_check` 逐项差分，判定变化 **0 个**。

### 测试
- 单元 4 项：数据行 1 / 2 行回真实计数、非三格表回 `None`、3 格分隔行与多一列分隔行都不进 `bad`。
- 端到端 2 项：两行数据 rc=1 且文案含「只有 2 行数据」；分隔行少尾竖线时文案里的坏格只剩真实项。
- 变异探针 3 个全部变红：删「数据行 < 3」判定、删分隔行跳过、删三格表表头识别；探针后源码逐字节还原。测试总数 151 → 156。

## 0.1.5 — 2026-12-05

修复 0.1.4 审计记录的反例 F1。**只有一处判定变严**：边界表缺「回应方式」列时由「✓ 齐」改为「✗ 缺列」；其余判定与文案不变，示例报告仍 10/10。

### 修复
- `quality/boundary.boundary_actions` 对每行 `len(cells) < 3` 直接 `continue`：两列（无「回应方式」列）的边界表整行被跳过 → `bad` 为空 → 报「✓ 边界三格：齐，且每格有回应动作」。**一个空列表同时表示「表没问题」和「每行都被跳过」，两种含义挤在一个返回值里**，这是根因。
- 改返回 `(缺「回应方式」列的行, 第三列不合格的格子)`，两类问题分开；`check_boundary` 对缺列报 ✗ 并列出涉及的行。少尾竖线的分隔行仍按分隔行跳过，不会误报成缺列。
- 影响面：本地 90 个含「边界 + 表格」的 Skill，新旧两版 `quality_check` 逐项差分，判定变化 **0 个**。

### 测试
- 单元 2 项：缺列被标为 `(行名列表, [])`、畸形分隔行不被误算成缺列；端到端 1 项：rc=1 且文案含「缺「回应方式」列」。测试总数 149 → 151。

## 0.1.4 — 2026-12-05

审计批次：一处性能缓存、一组属性测试、一份不变量清单。**判定未改**：报告机检与 Skill 机检的输出与退出码不变，示例报告仍 10/10。

### 性能
- `arch_check.py` 缓存导入解析与第三方判定：同一批 34 个文件此前被解析两遍（`_check_imports` 与 `_check_core_reuse` 各一遍），95.1 ms → 68.6 ms（1.39×）。输出与退出码逐字不变。
- 复核结论（`docs/invariants.md` 四）：单次 CLI 的时间下界是解释器启动 29.4 ms，报告机检 40 ms 里代码只占约 10 ms；800 个锚点 35.7 ms，斜率约 2.5 µs/锚点。**「快 100 倍」没有可作用的对象**，这条记下来是为了下次别再朝它使劲。

### 测试
- 新增 `tests/test_properties.py`（14 项）：把历次修复变成对整族输入的断言——时间码 1555 例穷举、200 份随机 JSONL、300 组锚点配对、240 组表格形态、4 组畸形输入退出码、cp1252 控制台。
- 3 个变异探针确认判别力：删 `ValueError` 防御、删控制台编码切换、坏行静默跳过 → 三项全部变红，探针后文件逐字节还原。

### 文档
- 新增 `docs/invariants.md`：11 条隐式不变量的依据、验证强度与结论；区分「有限域穷举（真值）」「随机未找到反例」「已知反例」三档，并写明为什么没做 Coq/TLA⁺ 级别的形式化。
- 记录本轮新发现的反例 F1：缺「回应方式」列的边界表被判「✓ 齐」。未修——改它会变更既有 Skill 的通过与否，与暂缓 8 同类，已登记并钉住现状。

## 0.1.3 — 2026-11-29

缺陷修复与测试补足。**交付报告机检（`check_report`）与 Skill 机检（`quality_check`）的判定未改**：示例报告 strict 仍 10/10。`validate_source_scope --claims` 是唯一判定会变的地方——它此前对任何输入都崩，现在合法输入通过、非法输入报错。

### 修复
- `validate_source_scope.py --claims` 此前**必崩**：函数用了 `Path` 与 `json` 却都没导入，任何带 `--claims` 的调用都抛 `NameError`，退出码 1 与"校验不通过"无法区分。改用 `read_jsonl`，删掉 13 行手写 JSONL 解析。
- `validate_eval_run.py` 类型检查晚于迭代：`context_manifests` 不是数组时抛 `TypeError`，现在退化为一条可读错误。`answers` 改为统一取 dict 视图，**语义不变**（原实现靠三元条件里的 `isinstance` 短路，本来就不会崩）。
- `insight_core/task_scope.py`：最后一条变更与 `current_allowlist` 不一致被判定两次、输出两条不同措辞；删除循环后的重复判定。原被删的那段在 `new_allowlist` 含 dict 列表时会抛 `TypeError`，一并消失。
- `parse_timecode` 去掉重复表达式。**保留**对 `ValueError` 的捕获：小时字段位数不限，超过 `sys.int_info.default_max_str_digits`（默认 4300）时 `int()` 会抛 `ValueError`，不接住就会变成"退出码 1 + 空 stdout + traceback"，与本版要修的另两处同型。

### 架构
- 表格解析部分归一：`check_report` 的附录扫描不再自己 `split("|")`，改用 `markdown.table_rows`。等价性有构造性依据——`table_rows` 只丢弃"整行仅含 ` -:|`"的行，而 `E_MARK` 需要数字，被丢的行不可能承载 E 号；另有一次性对照探针（含分隔行、空行、无 E 码行的合成报告）新旧输出相同。示例报告 `--strict` 输出逐字节一致。
- `quality/boundary` 的边界三格**没有**归一。试过一版后回退：它用"行数 ≥ 4"探测表格，而 `table_rows` 会连少一个尾竖线的分隔行一起丢掉，2 行数据表会被判成"不是表格"进而放行（假 OK）。已在该函数写明原因，并用一项夹具测试钉住这个形态。
- `validate_source_scope` / `task_scope` 的 JSONL 解析全部走 `jsonio.read_jsonl`，与"唯一实现"的声明一致。
- `arch_check.py` 新增版本一致性检查（硬约束 9）：`SKILL.md` 顶层 `version`、`metadata.version`、两份 README 的 `vX.Y.Z` 四处同一。起因是版本号此前只写在 `metadata` 里，而技能库台账扫描器读的是顶层 `version`，盘出来的版本是空字符串。

### 测试
- 新增 `tests/test_cli_guards.py`（10 项）：字幕清洗与拒绝覆盖、引文精确区间、下载前的拒绝路径。
- 新增契约测试 7 项：`--claims` 两条路径、范围链单次报错、评测清单类型边界 3 项；`check_report` 附录表格边界 1 项。
- 新增边界与时间码 4 项：畸形分隔行仍按表格检查、普通/非法时间码、超长小时字段不抛异常。
- 测试总数 113 → 135。

### 文档
- `architecture.md` 硬约束 5 补记 `download_subtitles.py` 的退出码 `3`（目标已存在、拒绝覆盖）：改代码属于对外行为变更，按"外部契约优先"记为既有约定。
- `refactor-progress.md` 加归档头注：该文件只记录 0.1.0 → 0.1.2，无人链、不进安装包，文中"113 项测试"是当时快照，避免被当成现状。同时删除已并入主干的 `refactor/arch-governance` 分支。

## 0.1.2 — 2026-11-28

维护性与可移植性版本。**交付行为不变**：报告机检与 Skill 机检的判定、输出文案、退出码与 0.1.1 逐字节一致（已用同一夹具比对当前格式与 `--legacy` 两条路径）。

### 架构
- 拆分 `quality_check.py`：CLI 只解析参数（786 → 33 行），判定进入 `scripts/insight_core/quality/`——`context`（读）、`structure`（必备件与安全底线）、`evidence`（证据在场）、`integrity`（证据自洽）、`method`（方法层）、`discipline`（运行纪律与表达）、`boundary`（边界与申报）、`pipeline`（编排）。
- `arch_check.py` 支持私有子包：内部模块只能被同包导入、必须有同包调用方；顶层内核模块仍要求 ≥2 个调用方。补齐相对导入解析与内核第三方依赖检查。
- 控制台 UTF-8 切换收进 `insight_core/checks.py`，`check_report.py` 与 `quality_check.py` 共用一处实现。

### 工具
- 新增 `check_install_drift.py`：比对仓库与已安装目录，报出未安装 / 多余 / 内容不同；`make drift` 一行调用。安装排除表由该脚本 `--print-excludes` 输出，与 `make install` 共用一份，避免"装了什么"与"查了什么"各写一套。
- `search_distillation_index.py` 的 `_read_claim_ids` 改用 `read_jsonl`，删除最后一段手写 JSONL 解析。

### 测试
- 新增 `tests/test_check_report.py`：空报告、英文报告、超长锚点链、锚点后接文字、锚点独占一行、表格行内锚点、`--strict` 语义，共 7 项。
- 新增索引校验 2 项、安装漂移 6 项、架构子包约束 2 项；测试总数 96 → 113。
- `tests/testutil.py` 显式以 UTF-8 读子进程输出：在 `LC_ALL=C` 下验证通过，Windows 不再因代码页解不了中文与 ✓/✗。

### 修复
- 15 个 CLI 全部补 `ensure_utf8_console()`：此前只有 2 个处理了控制台编码，其余在 Windows（cp1252 / GBK）下打印 ✓ 与中文会抛 `UnicodeEncodeError`。`arch_check.py` 增加对应规则，漏写即报错。
- CI 的 3.9 作业固定 `ubuntu-24.04`：`ubuntu-latest` 已切到 26.04，`setup-python` 在该镜像上取不到 3.9。

### 文档
- `README.en.md`：英文版，与中文版同结构、双向链接。
- `docs/architecture.md`：子包边界、模块职责、硬约束第 3 条。
- ADR 0004（quality_check 拆为私有子包）、ADR 0005（references 按读取时机而非主题合并）。
- `references/research-routing-playbook.md` 并入 `research-playbook.md`（第 1–3 节路线与对象单位，第 4–7 节覆盖、核验、字幕与停止条件）。**本地若有引用需改指向。**
- `core-extraction.md` 与 `extraction-framework.md` 评估后不合并：读取时机不同，合并会让常态路径多载入只在多源综合时才用的规则。

## 0.1.1 — 2026-11-28

架构治理版本，对外行为不变：全部脚本的参数、输出契约与退出码保持原样。

### 架构
- 新增 `scripts/insight_core/` 共用内核（9 个模块）：结果模型、Markdown 解析、定位符、URL、路径、日期与字段校验、JSON 读取、任务范围、主张台账。
- 删除 `path_safety.py`、`source_utils.py`，能力迁入内核；不留兼容壳。
- 解除 `validate_claim_ledger → validate_task_input_scope`、`quality_check → validate_claim_ledger` 两处 CLI 互相依赖。

### 防回归
- `scripts/arch_check.py`：导入边界、内核复用下限、CLI 契约、文档链接与脚本登记。
- `tests/`：96 项测试（内核单元、CLI 契约、架构检查、`quality_check` 逐项特征测试）；`make verify` 一次跑完。
- `quality_check.py` 的每个检查项都有独立触发用例（`tests/quality_fixture.py` 提供零阻断基线 + 单点变异），判定漂移即失败；已用三个变异探针验证灵敏度。
- GitHub Actions：Python 3.9 / 3.12 双版本，架构检查 + 测试 + 示例报告 strict 机检。

### 文档
- `docs/architecture.md`（工程约束权威来源）、`docs/adr/`（3 份决策记录）、`docs/task-pool.md`（未完成事项）。

## 0.1.0 — 2026-11-20

首个 GitHub 公开版本。

### 能力
- **证据纪律**：`[E##]` 锚点 → 附录证据表 1:1 映射；A/B/C/D 四级证据分级（C/D 不进结论节）；四类表述（事实／本人表述／第三方评价／研究者推断）。
- **基线与增量账本**：强制对照简报/旧报告/先验，逐项"基线说 X → 一手显示 Y → 判定"，推翻/加深/新增外化到报告。
- **思维操作系统**：招式、三重验证心智模型、启发式、案例卡（含"可类比到"栏）、常见误读、原话段落、未调和张力、三条申报。
- **顶级思维模型透镜**：25 个经典模型作为外部分析镜头（4–6 个按需调用），与对象自身模型严格分开，禁止冒充对象自述。
- **行文工艺**：锚点段末同行、标题明确化、去 AI 味、五侧面写鲜活、版式层次（首屏定位块/中文数字分节/组件卡片化）。
- **机检**：`scripts/check_report.py` 10 项交付纪律检查，`--strict` 模式；`quality_check.py` 运行时 Skill 目录检查。
- **授权与隐私**：公开材料轻量通道；非公开个人/第三方/组织材料逐项授权闸门；范围变更停机—盘点—失效—恢复流程。

### 精简（如无必要勿增实体）
- 行文工艺、基线勘误闸门等 6 组重复规则收敛为单一正典 + 引用。
- 删除零引用脚本与模板冗余节；validation-playbook 版本化回归节合并为统一回归清单。
- 附录证据表读者列瘦身（六列 → 四列），复核细节移入 claims.jsonl。
- 组件数量门槛标注适用模式（全面蒸馏参考区间，定向分析按问题给足，不足不凑）。

### 自进化机制
- 自我瘦身义务：新增规则先问既有文件能否承载，改后跑机检回归。
- 纠错回写：用户纠错核实后回写台账与下一版账本。
- `promote_report_to_skill.py`：报告升维为运行时 Skill 草稿（FIDELITY 固定"未验证"，强制人工审校）。
