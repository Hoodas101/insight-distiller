# 启发式与案例索引：定位，不替代判断

## 何时建立

在用户明确要求可复用运行时 Skill，或全面/多案例研究确实需要后续按问题检索时，建立轻量索引。一个一次性蒸馏报告、单条事实或没有稳定可复用条目的任务，不必创建索引。索引不是一份独立人物画像，也不是把每条材料重排一次。

按现有材料分别保存：重要主张在 `references/claims.jsonl`，判断方法/启发式正文在 `references/methods.md` 或 `references/core.md`，案例正文在 `references/casebook.md`。索引只存定位和检索元数据，使用 `references/heuristic-index.jsonl`、`references/case-index.jsonl`；不复制原始材料、整段引文或同一条主张。

索引条目必须有证据支撑、边界和有效范围。它遵循原来源的授权、撤回、外部处理、保留和删除限制；生成索引不会创造新的使用授权。不要把未证实人格标签、私密敏感特征或“对象独有风格”做成检索标签。

## 索引字段

每行一个 JSON 对象，UTF-8 编码；不同字段按实际证据填写，未知写空数组或 `unknown`，不得为了字段齐全补造信息。ID 必须稳定且唯一：启发式用 `M01` 等，案例用 `C01` 等。

### `heuristic-index.jsonl`

必需：`id`、`label`、`search_terms`。可选字段：

- `question_shapes`：这条方法适合的问题类型，如 `decision-trace`、`organizational-process`、`transfer`。
- `object_types`、`role_tags`：个人/组织/项目等单位与材料实际支持的角色。
- `situation_tags`：触发条件、目标、资源或风险情境。
- `boundary_tags`：不适用、反例、成本或失效信号。
- `case_refs`、`evidence_refs`：指向 `casebook.md` 的 C 编号及 `claims.jsonl` 的 CL 编号。

### `case-index.jsonl`

必需：`id`、`label`、`search_terms`。可选字段：

- `object_type`、`role_tags`、`question_shapes`、`situation_tags`：案例中实际观察的单位、角色和情境。
- `decision_point`、`outcome_tag`：关键选择与结果状态；把“未知/混合/失败”保留下来，不只索引成功案例。
- `boundary_tags`：可比性限制、未核实点、失败条件及时间范围。
- `heuristic_refs`、`evidence_refs`：关联 M 编号及 CL 编号。

`search_terms` 使用简短、可检索的中性词，也可写常见同义词或用户语言表达。字段应反映问题和证据，而不是套用另一个 Skill 的栏目、命名、标签或个性化包装；不要为了“独特”创造材料不支持的术语。

## 如何检索与调用

1. 将当前问题拆成对象单位、角色、问题形态、关键情境、时间和硬约束；只用当前获准范围里的索引。
2. 先用对象/角色/时间等硬条件排除明显不匹配项，再用 `search_terms`、情境和问题类型定位候选。搜索脚本执行的是字面关键词检索，不做语义判断，也不证明适用性。
3. 对每个候选，回到方法/案例正文和对应 `claim_id` 复核证据、来源谱系、反例、边界和时效。不得只凭词面相似、相同标签或排序靠前推断可迁移。
4. 若存在多个局部相似案例，分别呈现差异和冲突；若没有合适案例，明确说“当前索引无匹配”，不拿索引之外的记忆补造对象事实。
5. 迁移到当前现实问题时，仍执行情境对照：目标、参与者、权限、资源、风险、制度、时限和可逆性。检索命中只是候选，不是建议或对象的真实偏好。

使用脚本：

```text
python3 "<skill-dir>/scripts/search_distillation_index.py" <distilled-skill-dir> "审批流程 例外" --kind all
python3 "<skill-dir>/scripts/search_distillation_index.py" <distilled-skill-dir> --validate-only
```

可用 `--kind heuristic` 或 `--kind case` 限定类型，也可用 `--object-type`、`--role` 做元数据过滤。没有索引时不调用。脚本只检查 JSONL 结构、已写出的编号关联和字面检索字段；不验证来源真实性、授权有效性、语义相关性或迁移质量。返回后由研究者判断是否适用。

## 维护与失效

- 更新判断时保留 ID；若结论被推翻或证据撤回，更新正文和索引状态/边界，不静默覆盖历史记录。
- 新增案例前去重并检查来源谱系；同一原始材料的转载不能扩充“独立案例数”。
- 时间、角色、组织边界或来源白名单变化可能使索引过期；按当前任务范围重新核验，必要时移除失效引用并记录原因。
- 只有经过来源复核、条件适配和结果检查的迁移案例才可作为已验证条目；推断或待核内容应标为有限/未核，不与事实字段混合。

## 方法参考

案例推理的四步（检索、复用/适配、修订验证、保留）说明了为什么“找到相似项”之后还需要适配、验证和维护。文献中的检索权重、特征和准确率依赖具体领域，不构成人物/组织蒸馏的通用阈值。

- Aamodt & Plaza, [Case-based reasoning: Foundational Issues](https://www.iiia.csic.es/~enric/papers/AICom.pdf)
- Mantaras et al., [Retrieval, reuse, revision and retention in CBR](https://www.iiia.csic.es/~mantaras/RRRR.pdf)
- [A Review of the Development and Future Challenges of CBR](https://www.mdpi.com/2076-3417/14/16/7130)
