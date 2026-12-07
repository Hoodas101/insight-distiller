<div align="center">

<img src="assets/banner.svg" alt="知微 Insight Distiller" width="100%">

# 知微

**给它一份材料，还你一份查得到出处的判断。**

[看一份报告](examples/example-report.md) · [安装](#安装) · [怎么用](#怎么用) · [它怎么工作](#它怎么工作)

MIT 开源 · Agent Skill · [English](README.en.md)

<!-- 徽章的 alt 文本写当前版本号：arch_check 要求 README 标注 vX.Y.Z（硬约束 9），
     可见版本由 badge 从 latest release 自动取，改版本时只改 alt 与 SKILL.md 两处。 -->
[![v0.1.7](https://img.shields.io/github/v/release/Hoodas101/insight-distiller?display_name=tag&sort=semver&label=release)](https://github.com/Hoodas101/insight-distiller/releases/latest)

</div>

---

## 知微是做什么的

给 AI 一个研究对象和一批材料，它写回一份判断能逐条追溯的洞察报告：正文每条判断挂编号，附录按编号列出原文位置。

三件事写在明面上——哪些是推断、哪几处证据不够、哪些流传的说法被材料推翻。不藏进脚注，也不留给读者自己分辨。

它不做三件事：普通摘要、心理诊断、模仿某个人说话。

## 什么时候用得上

- 要写人物稿、做行研、评估一个创始人：材料读了一堆，还是不敢下结论。
- 想弄清某位高手怎么判断、怎么取舍，而不只是记住几句金句。
- 团队里的专家要离开，想把他的判断方式留下来。
- 想核对"我原以为的"和"材料里真正写的"差在哪。

## 先看一份报告

[examples/example-report.md](examples/example-report.md) 是一份完整示例（虚构人物，只演示格式）。

开头几句话给结论；接着一张表写清"原来以为 / 材料里实际写的 / 采纳哪个"；中间拆开这个人的判断方式、做事习惯、说话方式；结尾把每条判断的出处列成一张表。看三分钟就知道成品长什么样。

## 和直接问 AI 有什么不同

| | 直接问 AI | 用知微 |
| --- | --- | --- |
| 判断有没有出处 | 说了算，找不到原文 | 每条挂编号，附录里能翻到原文位置 |
| 新发现在哪 | 混在长文里 | 单独一张表：原以为 X → 材料写 Y → 采纳哪个 |
| 证据可不可信 | 一律平铺 | 分一手、多源、单源、存疑；弱的不进结论 |
| 交付前检查 | 靠人读一遍 | 自带脚本跑 10 项检查，缺证据会报错 |

## 安装

```bash
git clone https://github.com/Hoodas101/insight-distiller.git
cp -r insight-distiller ~/.claude/skills/       # Claude Code
# 或：cp -r insight-distiller ~/.workbuddy/skills/  # WorkBuddy
```

只需要 Python 3.9+，不用装第三方库。字幕下载功能按需使用已安装的 yt-dlp。

## 怎么用

对 AI 说一句就行：

> 用知微研究一下 [人名或公司]，材料是 [这几篇文章 / 这个文件夹]。我想知道他怎么做决定。

按它追问的补齐信息，然后等报告。三种常见情况：

- **公开人物**：给名字和公开链接，直接出报告，不用额外登记。
- **自己或身边人**：先说清用哪些材料、哪段时间，拿到本人同意再分析。
- **想反复用**：报告写完后说"把这份变成可复用的 Skill"，会生成草稿，你审过再留下。

## 它怎么工作

1. **先问清楚**：研究谁、用什么材料、给谁看。
2. **对照已知**：把你原来的印象和材料里的写法逐条比，记下哪些被推翻。
3. **提炼方法**：把散在各处的判断方式、做事习惯、取舍整理成几组规律。
4. **写成报告**：结论先行，每条判断能顺着编号查到原文。
5. **交付前检查**：跑一遍自带脚本，证据对不上、标题含糊、编号漏映射都会报出来。

想自己跑检查：

```bash
python3 scripts/check_report.py <你的报告.md> --strict
```

## 用之前要知道的

- 分析别人先拿到同意；用公司内部材料先拿到授权。
- 报告里分得清"材料里的原话"和"研究者的推断"，不冒充本人。
- 检查脚本只查格式，不保证事实正确，也不保证判断有用。
- 想深入看规则，读 [SKILL.md](SKILL.md) 和 [references/](references/)。

## 常见问题

**Q：材料很少能用吗？**
A：能。报告会写明覆盖有限，证据不够的地方降级处理，不硬凑。

**Q：能拿报告直接模仿这个人说话吗？**
A：不能。知微刻意不做这件事。

**Q：报告里的"基线与增量账本"是什么？**
A：一张表，回答"这份报告比你原本知道的多了什么"。

## 维护本项目

```bash
make verify    # 架构检查 + 测试 + 示例报告机检
make install   # 安装到 ~/.cc-switch/skills/insight-distiller
make drift     # 比对仓库与已安装目录，看有没有「改了没装」
```

工程约束与模块边界见 [docs/architecture.md](docs/architecture.md)，未完成事项见 [docs/task-pool.md](docs/task-pool.md)。

## License

MIT，见 [LICENSE](LICENSE)。
