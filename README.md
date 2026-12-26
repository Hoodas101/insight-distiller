<div align="center">

<img src="assets/banner.svg" alt="知微 Insight Distiller" width="100%">

# 知微 Insight Distiller

**给它一份材料，还你一份查得到出处的判断。**

[看一份示例报告](examples/example-report.md) · [安装与使用](#安装与使用) · [工作原理](#工作原理) · [English](README.en.md)

<!-- 徽章的 alt 文本写当前版本号：arch_check 要求 README 标注 vX.Y.Z（硬约束 9），
     可见版本由 badge 从 latest release 自动取，改版本时只改 alt 与 SKILL.md 两处。 -->
[![v0.1.8](https://img.shields.io/github/v/release/Hoodas101/insight-distiller?display_name=tag&sort=semver&label=release)](https://github.com/Hoodas101/insight-distiller/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

## 这是什么

知微是一个面向**人物研究、组织分析、主题流派梳理与多对象横向对比**的 AI Agent Skill。既支持直接给出对象与原始材料产出可逐条溯源的洞察报告，也支持带着模糊困惑先做诊断推荐，再按档位启动调研。

**它会把三件事写在明面上**：哪些是推断、哪些地方证据不足、哪些流传说法被材料推翻。  
**它刻意不做三件事**：泛泛摘要、心理诊断、模仿某个人说话。

> 想三分钟看懂成品长什么样？直接翻 [示例报告](examples/example-report.md)（虚构人物，仅演示格式）：结论先行 → 认知差对照表 → 判断与行事拆解 → 逐条溯源附录。

## 和直接问 AI 有什么不同

| 维度 | 直接问 AI | 使用知微 |
| --- | --- | --- |
| 结论出处 | 说了算，翻不到原文 | 正文每条判断挂编号，附录表格逐条定位原文 |
| 新发现在哪 | 混在长段文字里 | 单独列出「原以为 → 材料写 → 采纳哪个」对照表 |
| 证据分级 | 一律平铺 | 区分一手、多源、单源、存疑，弱证据不进结论 |
| 交付质检 | 靠人工通读 | 自带脚本跑 13 项机检（支持 `--json` 自修闭环），漏出处或格式错直接报错 |

**典型场景**：写深度人物稿 / 评估创始人 / 横向对比两家公司打法 / 梳理领域方法论流派；或者团队核心专家即将离任，想把他的决策方法沉淀为可复核报告与运行时 Skill。

## 安装与使用

只需 Python 3.9+，零第三方依赖（字幕下载按需调用本机已安装的 `yt-dlp`）。

```bash
git clone https://github.com/Hoodas101/insight-distiller.git
cd insight-distiller
bash install.sh --target claude      # 也支持 workbuddy | cc-switch | gemini | codex | all
```

安装后直接对 AI 说：

> 用知微研究一下 [人名或公司]，材料是 [这几篇文章 / 这个文件夹]。我想知道他怎么做决定。

也可以直接带困惑或对比需求：
- **模糊困惑**：说「我做商业决策总分析瘫痪」，知微会最多追问 2 轮并推荐 2–3 个候选对象或已有 Skill。
- **多对象对比**：说「用知微对比 A 与 B 的产品决策机制」，输出同一口径下的分歧根因三拆与选择判据。
- **长期复用**：报告完成后说「把这份变成可复用的 Skill」，运行 `promote_report_to_skill.py` 生成结构对齐质检标准的草稿供你审定。

## 工作原理

1. **定题与分流**：确认对象（人物 / 组织 / 主题 / 对比）、档位（快速 3 路 / 标准 6 路 / 深度）与授权边界。
2. **先验与采集**：先写先验快照，六路采集并核对基线与增量；多路调研采完停一次展示摘要与缺口，纠偏后再提炼。
3. **双引擎提炼**：提炼招式、三重验证心智模型、启发式、案例卡、误读与张力，按需叠加外部经典思维模型透镜。
4. **溯源成稿**：支持「轻量定向版（7 节）」与「全面蒸馏版（按需 21 节）」，结论先行，每条判断带编号映射到附录表格。
5. **交付机检**：运行自带脚本校验结构、锚点映射与行文工艺：
   ```bash
   python3 scripts/check_report.py <你的报告.md> --strict
   python3 scripts/check_report.py <你的报告.md> --json
   ```

## 使用边界与常见问题

- **合规与隐私**：分析他人需先征得同意，使用公司内部资料需先获得授权；报告严格区分「原话」与「推断」，不冒充本人。
- **机检边界**：`check_report.py` 只校验格式、行文工艺与溯源完整性，不保证事实本身绝对正确。
- **材料很少或环境受限能用吗？** 能。内置冷门对象与无子代理/小窗口降级策略，底稿落盘即断点，证据不足之处降级披露、不硬凑结论。
- **想看完整规则？** 见 [SKILL.md](SKILL.md) 与 [references/](references/)。

## 开发与维护

```bash
make verify                     # 架构检查 + 单元测试 + 示例报告 strict 机检
bash install.sh --target all    # 多宿主同步安装
bash install.sh --drift         # 比对仓库与已安装目录差异
```

架构约束见 [docs/architecture.md](docs/architecture.md)，待办事项见 [docs/task-pool.md](docs/task-pool.md)。

## License

[MIT](LICENSE)
