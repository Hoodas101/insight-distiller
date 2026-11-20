# 主张证据台账

把**会被运行时引用、影响判断，或涉及数字、身份、安全及易变现状**的重要主张，记录在目标 Skill 的 `references/claims.jsonl`；不是每句话都要入账。低影响背景可留在研究笔记中。结构校验不证明来源真实、授权有效或主张被来源支持。

## 必需字段

- `claim_id`：唯一编号，如 `CL001`。
- `claim`：单一、可核验或可评估的陈述。
- `claim_type`：`fact`（外部事实）、`statement`（对象表述）、`action`（行为）、`assessment`（评价）或 `inference`（研究者推断）。
- `sources`：非空数组。每项须有 `type`、`title`、`author`、`published_at`、`accessed_at`、`locator`、`relation`，并且仅提供 `url` 或相对档案根目录的 `local_path`。
- 来源 `type`：`primary`、`secondary`、`user_provided` 或 `local`。
- `relation`：`quote`、`paraphrase` 或 `inference`；引语须能在原文定位，推断不可伪装成引语。
- `confidence`：`A`、`B`、`C` 或 `D`，依 `integrity-playbook.md` 判定。描述证据强弱，不是概率或事实真伪保证。
- `status`：`supported`、`unverified` 或 `conflicted`。格式验证器不会决定真实状态。
- `as_of`：真实有效的 `YYYY-MM` 日期。
- `ttl`：只允许 `permanent`、`12m` 或 `3m`。`permanent` 仅用于已结束且定义清楚的历史事实；易变信息按风险选择 `12m` 或更短的 `3m`。
- `counterevidence`：数组；没有时写 `[]`。

## 当前任务来源关联

- `sources[]` 可选加入 `task_source_id`，关联任务工作目录中的 `task-input-scope.json`，例如 `SRC001`。它标识本轮获准使用的具体来源/范围，不替代私人来源的 `scope_id`。
- 对当前任务运行 `validate_claim_ledger.py <claims.jsonl> --task-scope <task-input-scope.json>` 时，每条来源都必须带 `task_source_id`，且该 ID 必须仍在清单 `current_allowlist` 中；撤回、排除或不在白名单的来源不能通过当前台账检查。也可用 `validate_task_input_scope.py <task-input-scope.json> --claims <claims.jsonl>` 做交叉检查。
- 为兼容旧台账，不传入 `--task-scope` 时，`task_source_id` 仍为可选；旧台账原有字段和既有 `scope_id` 用法不变。结构检查只核对登记值，不证明现实授权、来源内容或第三方处理状态。

## 来源范围与活动记录字段

以下字段按来源情况加入每个 `sources[]` 条目：

- `scope_class`：`public`、`self_private`、`third_party_private` 或 `organization_private`。新记录应标明；非公开个人/组织来源须填写。
- `scope_id`：非公开来源必填，关联任务工作目录中 `source-scope.json` 的 ID，例如 `SCP001`。范围记录不随最终可安装人物 Skill 打包；如需完整核对，运行 `validate_source_scope.py` 并传入台账。
- `signal_type`：来源为平台行为记录时使用，如 `view`、`watch`、`search`、`follow`、`like`、`bookmark`、`share` 或 `other`。这是观察到的事件类别，不表示赞同或稳定偏好。
- `observed_at`：活动事件发生日期 `YYYY-MM-DD`；若精确时间/时区重要，应在 `locator` 中注明。

## 来源谱系与本轮核查字段

新建或更新的关键主张须为每个来源填写以下三个字段；无法核实时用 `unknown` 或 `not_checked`，不要留空或把访问记录当作核查。旧台账不含这些字段仍可通过默认结构校验；它们是研究者记录，不是来源真实或独立性的自动证明。

- `source_family_id`：来源族 ID（`SF` 加至少三位数字），用于标明共享同一原始材料/数据或发布链的来源。确实无法判定时使用 `unknown`；不能为了凑出独立来源而人为拆分来源族。
- `source_lineage`：`original`（原始记录/直接产出）、`independent_observation`（有独立观察或核验过程）、`derived`（衍生/转述）、`shared_origin`（明确共享原始来源）或 `unknown`。
- `current_run_check`：`direct_location_checked`（本轮直接核对该来源定位）、`independent_cross_check`（本轮将此证据与不同来源族中的证据交叉核验）、`materials_agree_only`（材料说法相符但未证明独立）、`not_checked` 或 `unknown`。

同一主张若有来源标记 `independent_cross_check`，本轮台账至少应有两个不同且已知的 `source_family_id` 标为该状态；校验器只检查字段形状和登记的一致性，不能确认来源族划分或实际核查。材料相符不是独立核验，定位已打开也不等于事实已被交叉验证。

新建或更新关键主张后，运行 `validate_claim_ledger.py <claims.jsonl> --require-provenance` 检查字段和值；只有旧台账沿用默认兼容模式。严格检查仍只验证记录是否完整、一致，不会访问来源或确认事实。

旧台账可继续使用原字段；新建或更新非公开来源时必须使用范围字段。对 `local` / `user_provided` 来源，需显式标为 `scope_class`，不能由文件在本地或用户转发推定公开/获准。

## 多说话人材料中的可选归属

当一条重要主张依据多说话人材料中的某段发言时，可在对应 `sources[]` 条目加入 `speaker_attribution` 对象：

```json
{"speaker_id":"SPK001","speaker_label":"P","basis":"转录稿在该段明确标注 SPK001 为 P"}
```

`speaker_id` 使用来源内稳定编号 `SPK` 加至少三位数字；若无法可靠识别，写 `{"speaker_id":"unknown","speaker_label":"未知","basis":"材料未提供可区分该发言者的标记"}`。`speaker_label` 是材料支持的标签，不是对身份的推断；`basis` 简述材料中可核对的归属依据。字段为可选，旧台账不受影响。校验器只验证对象字段、编号形状和“未知”写法，不会识别、推断或确认说话人。

## 日期、路径与隐私

来源日期 `published_at` 用真实的 `YYYY`、`YYYY-MM`、`YYYY-MM-DD` 或 `unknown`；`accessed_at` 用真实 `YYYY-MM-DD`。相对路径不得离开档案根目录。台账只记录解释主张所需的最少定位信息；不要放长篇受版权保护原文、私人聊天原文、敏感个人信息、账号凭证、令牌、完整授权文件或可逆身份映射。任务授权范围记录按需留在工作目录。

对转成 Markdown 的本地文档，`locator` 必须优先指出原文件别名/相对路径及原始页码、段落、标题层级/段落序号、工作表/单元格范围或其他稳定定位；可同时给转换文件中的稳定锚点。没有可靠页码时不得编造。若解析或 OCR 可能有损，定位后注明相应的不确定性，并在转换映射中记录工具与异常。

## 示例：公开来源

```json
{"claim_id":"CL001","claim":"某人在某年采取了某项行动。","claim_type":"action","sources":[{"type":"primary","title":"访谈原片","author":"X","published_at":"2024-03-01","accessed_at":"2026-11-15","locator":"00:12:30–00:13:10","relation":"paraphrase","scope_class":"public","url":"https://publisher.example.org/interview"}],"confidence":"C","status":"unverified","as_of":"2026-11","ttl":"permanent","counterevidence":[]}
```

## 示例：用户本人授权的活动记录

```json
{"claim_id":"CL002","claim":"在指定窗口中，该账号出现了数次收藏行为；收藏目的未知。","claim_type":"action","sources":[{"type":"local","title":"获准导出的收藏事件摘要","author":"本人账号记录","published_at":"unknown","accessed_at":"2026-11-16","locator":"活动摘要第 4 项；事件日 2026-02-08","relation":"paraphrase","scope_class":"self_private","scope_id":"SCP001","signal_type":"bookmark","observed_at":"2026-02-08","local_path":"research/activity-summary.json"}],"confidence":"C","status":"supported","as_of":"2026-11","ttl":"3m","counterevidence":[]}
```

示例只说明字段形状。活动事实即便可靠，也不自动支持偏好、态度或人格解释；范围结构校验不证明用户授权或外部记录完整。
