<div align="center">

<img src="assets/banner.svg" alt="知微 Insight Distiller" width="100%">

# 知微 Insight Distiller

**给它一份材料，还你一份查得到出处的判断。**

[看一份示例报告](examples/example-report.md) · [安装与使用](#安装与使用) · [工作原理](#工作原理) · [English](README.en.md)

<!-- 徽章的 alt 文本写当前版本号：arch_check 要求 README 标注 vX.Y.Z（硬约束 9），
     可见版本由 badge 从 latest release 自动取，改版本时只改 alt 与 SKILL.md 两处。 -->
[![v0.1.7](https://img.shields.io/github/v/release/Hoodas101/insight-distiller?display_name=tag&sort=semver&label=release)](https://github.com/Hoodas101/insight-distiller/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

## 这是什么

知微是一个面向**人物研究、行业调研与专家方法论沉淀**的 AI Agent Skill。把研究对象和一批原始材料交给 AI，它会输出一份每条判断都可追溯到原文位置的洞察报告。

**它会把三件事写在明面上**：哪些是推断、哪些地方证据不足、哪些流传说法被材料推翻。  
**它刻意不做三件事**：泛泛摘要、心理诊断、模仿某个人说话。

> 想三分钟看懂成品长什么样？直接翻 [示例报告](examples/example-report.md)（虚构人物，仅演示格式）：结论先行 → 认知差对照表 → 判断与行事拆解 → 逐条溯源附录。

## 和直接问 AI 有什么不同

| 维度 | 直接问 AI | 使用知微 |
| --- | --- | --- |
| 结论出处 | 说了算，翻不到原文 | 正文每条判断挂编号，附录逐条定位原文 |
| 新发现在哪 | 混在长段文字里 | 单独列出「原以为 → 材料写 → 采纳哪个」对照表 |
| 证据分级 | 一律平铺 | 区分一手、多源、单源、存疑，弱证据不进结论 |
| 交付质检 | 靠人工通读 | 自带脚本跑 10 项机检，漏出处或格式错直接报错 |

**典型场景**：写深度人物稿 / 评估创始人 / 做行业研究时材料读了一堆却不敢下判断；或者团队核心专家即将离任，想把他的决策方法沉淀下来。

## 安装与使用

只需 Python 3.9+，零第三方依赖（字幕下载按需调用本机已安装的 `yt-dlp`）。

```bash
git clone https://github.com/Hoodas101/insight-distiller.git
cp -r insight-distiller ~/.claude/skills/       # Claude Code
# 或：cp -r insight-distiller ~/.workbuddy/skills/  # WorkBuddy
```

安装后直接对 AI 说：

> 用知微研究一下 [人名或公司]，材料是 [这几篇文章 / 这个文件夹]。我想知道他怎么做决定。

按追问补齐背景即可等待报告：
- **公开人物**：提供姓名与公开链接即可直接分析。
- **自己或身边人**：明确材料范围与时间段，并先获得本人同意。
- **长期复用**：报告完成后说「把这份变成可复用的 Skill」，会生成草稿供你审定。

## 工作原理

1. **先问清楚**：确认研究对象、材料范围和阅读受众。
2. **对照已知**：把原有印象与材料逐条比对，记下被推翻的认知（基线与增量账本）。
3. **提炼规律**：把散落的判断方式、取舍标准和行事习惯归拢成结构化框架。
4. **溯源成稿**：结论先行，每条判断带编号映射到原文位置。
5. **交付机检**：运行自带脚本校验结构与编号映射：
   ```bash
   python3 scripts/check_report.py <你的报告.md> --strict
   ```

## 使用边界与常见问题

- **合规与隐私**：分析他人需先征得同意，使用公司内部资料需先获得授权；报告严格区分「原话」与「推断」，不冒充本人。
- **机检边界**：`check_report.py` 只校验格式与溯源完整性，不保证事实本身绝对正确。
- **材料很少能用吗？** 能。报告会明确标出覆盖有限，证据不足之处降级处理，不硬凑结论。
- **想看完整规则？** 见 [SKILL.md](SKILL.md) 与 [references/](references/)。

## 开发与维护

```bash
make verify    # 架构检查 + 单元测试 + 示例报告机检
make install   # 安装到 ~/.cc-switch/skills/insight-distiller
make drift     # 比对仓库与已安装目录差异
```

架构约束见 [docs/architecture.md](docs/architecture.md)，待办事项见 [docs/task-pool.md](docs/task-pool.md)。

## License

[MIT](LICENSE)
