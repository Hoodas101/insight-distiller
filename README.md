# 知微 · Insight Distiller

**把一个人或组织"怎么想、怎么做事"蒸馏成可复核、可迁移的洞察报告。**

知微是一个 SKILL.md 标准的人物/组织洞察蒸馏 skill：从你有权使用的材料（访谈、播客、著作、公开报道、指定的本地资料）中提炼对象的判断方式、方法、价值取舍与适用边界，并把每条结论挂回证据锚点，交付一份读者可以逐条复核的蒸馏报告；需要时再把洞察迁移到你当前的现实问题上。

它不做的事：普通摘要、心理诊断、冒充真人或仿写独特声音。

## 为什么不是一句提示词

| | 裸提示词蒸馏 | 知微 |
| --- | --- | --- |
| 结论可复核 | 靠模型自觉 | 每条判断挂 `[E##]` 锚点 → 附录证据表 1:1 映射 |
| 增量可见 | 无 | 「基线与增量账本」：基线说 X → 一手显示 Y → 判定 |
| 证据分级 | 无 | A 一手 / B 多源交叉 / C 单一来源 / D 存疑，C/D 不进结论 |
| 可迁移 | 观点罗列 | 招式 / 心智模型 / 启发式 / 案例卡 + 顶级思维模型透镜 |
| 交付纪律 | 无 | 内置 10 项机检脚本，交付前强制跑 |
| 授权边界 | 口头说说 | 非公开材料/第三方/组织授权闸门内建 |

## 安装

把本目录放进你的 skill 目录即可（支持 SKILL.md 规范的宿主，如 Claude Code、WorkBuddy 等）：

```bash
git clone https://github.com/<你的用户名>/insight-distiller.git
# Claude Code
cp -r insight-distiller ~/.claude/skills/
# 或 WorkBuddy
cp -r insight-distiller ~/.workbuddy/skills/
```

依赖：Python 3.9+（仅标准库，无第三方依赖；字幕下载功能按需使用已安装的 yt-dlp，不会自动安装）。

## 快速开始

```text
你：用知微蒸馏一下 [对象]，材料是 [这几篇文章/这个文件夹/这个播客]，
    我想知道他 [怎么做决策 / 怎么做产品 / 怎么思考]。
```

三条常用路径：

1. **公开人物蒸馏**（最简）：给对象名 + 公开材料（文章/视频/书籍），拿回蒸馏报告。公开材料走轻量通道，无需授权台账。
2. **本人 / 组织资料蒸馏**：指定本地资料范围与时间窗，skill 会先过授权闸门（本人明确授权 / 第三方同意 / 组织授权）再研究。
3. **报告升维为运行时 Skill**：对已交付报告说"把这份报告升维成 Skill"，用 `scripts/promote_report_to_skill.py` 生成草稿（人工审校后才发布）。

## 交付物

- **蒸馏报告**（默认）：结论先行 + 基线账本 + 思维操作系统 + 证据附录。示例见 [`examples/example-report.md`](examples/example-report.md)（合成示例，虚构人物）。
- **深度研究、分析与洞察报告**（明确要求时）：更详尽的多维分析版本。
- **运行时分析 Skill**（明确要求时）：可复用的人物/主题分析 Skill 包。

## 内置质量门

```bash
python3 scripts/check_report.py <报告.md> --strict
```

10 项机检：证据映射、锚点落位、元信息零残留、标题明确化、分节连续、增量账本、批评专节、验证状态、首屏归属、结论证据等级。旧报告缺失会如实报错——这把尺子有区分度，不是摆设。

其余脚本：`quality_check.py`（运行时 Skill 目录检查）、`validate_claim_ledger.py` / `validate_task_input_scope.py` / `validate_source_scope.py`（台账与授权范围核对）、`scaffold.py` / `merge_research.py`（研究脚手架）、`promote_report_to_skill.py`（报告升维）、`validate_eval_run.py` / `validate_quote_evidence.py`（独立评测闭环，按需）。

## 目录结构

```text
insight-distiller/
├── SKILL.md                  # 主流程：授权闸门→盘点→提炼→迁移→成文→验证
├── references/
│   ├── report-template.md    # 默认报告模板（写作者指令 + 审校清单）
│   ├── deep-research-report-template.md
│   ├── operating-system-playbook.md   # 思维操作系统：招式/心智模型/启发式/案例卡
│   ├── mental-models-lens.md          # 25 个顶级思维模型透镜库
│   ├── evidence-calibration-playbook.md / integrity-playbook.md  # 证据纪律
│   ├── safety-governance.md           # 授权、同意、隐私与外传边界
│   └── …                    # 其余专项手册
├── scripts/                  # 机检与工具脚本（Python 标准库）
└── examples/
    └── example-report.md     # 合成示例报告
```

## 使用边界与伦理

- 非公众人物须本人知情同意；组织资料须组织授权；隐私最小化。
- 不冒充真人、不仿写独特声音、不作心理诊断；分析者推断与对象自述严格分开。
- 报告如实标注"验证状态"；机检通过 ≠ 事实真实，也 ≠ 洞见有效。
- 公开发布、商业使用前请自行核实版权与合规（见 `references/safety-governance.md`）。

## FAQ

**Q：和"把 XX 蒸馏成 AI 分身"的玩法有什么区别？**
A：那些做的是人设复刻（让 AI 模仿说话）；知微做的是方法萃取（把对象的判断方式写成可复核的报告），且刻意禁止冒充与仿写。

**Q：材料很少能用吗？**
A：能。基线账本和覆盖状态会如实写"先验几乎为空/覆盖有限"，结论强度随证据降级，不为完整感补写。

**Q：为什么我的报告里有"基线与增量账本"这样的章节？**
A：它回答"这份报告比你已知的多给了什么"——推翻/加深/新增逐条对照，是知微的核心价值主张。

## License

MIT（见 [LICENSE](LICENSE)）。方法论谱系致谢 nuwa-skill 与 insight-distiller 早期设计。
