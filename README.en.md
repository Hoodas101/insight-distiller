<div align="center">

<img src="assets/banner.svg" alt="Insight Distiller" width="100%">

# Insight Distiller

**Hand it your materials; get back judgments you can trace to a source.**

[Read a sample report](examples/example-report.md) · [Install](#install) · [Usage](#usage) · [How it works](#how-it-works)

MIT · Agent Skill · v0.1.6 · [中文](README.md)

</div>

---

## What it does

Insight Distiller is a skill package for AI agents. Tell it who or what you want to study, hand it the materials you are allowed to use, and it writes an insight report on that person or organization.

Every judgment carries a reference code you can follow back to the original location. What is inference, where evidence is thin, and which common beliefs the materials actually overturn — all of that sits in the open instead of a footnote.

It deliberately does not do three things: ordinary summaries, psychological diagnosis, or imitating how someone talks.

## When it is useful

- You are writing a profile or an industry memo, have read a pile of material, and still cannot commit to a conclusion.
- You want to understand how an expert decides and ships, not memorize their quotes.
- A specialist in your company is leaving and you want their judgment pattern to stay.
- You want to know where "what you assumed" and "what the materials say" diverge.

## See a sample first

[examples/example-report.md](examples/example-report.md) is a complete sample (fictional person, format demonstration only).

It opens with conclusions, then a table of "what was assumed / what the materials show / which one stands", then breaks down how this person judges, works, and speaks, and closes with a table mapping every judgment to its source. Three minutes tells you what the output looks like.

## How it differs from asking an AI directly

| | Asking an AI directly | With Insight Distiller |
| --- | --- | --- |
| Traceable judgments | Whatever it says; no source to open | Every judgment carries a code, listed in the appendix |
| Where the new findings are | Buried in a long answer | A dedicated table: assumed X → materials say Y → which stands |
| Evidence quality | All flattened together | Graded primary / multi-source / single-source / doubtful; weak evidence stays out of conclusions |
| Pre-delivery check | A human rereads it | A bundled script runs 10 checks and fails when evidence is missing |

## Install

```bash
git clone https://github.com/Hoodas101/insight-distiller.git
cp -r insight-distiller ~/.claude/skills/       # Claude Code
# or: cp -r insight-distiller ~/.workbuddy/skills/  # WorkBuddy
```

Python 3.9+ only, no third-party packages. Subtitle download uses an already-installed `yt-dlp` if you need it.

## Usage

Say one sentence to the agent:

> Use Insight Distiller to study [a person or company]. The materials are [these articles / this folder]. I want to know how they make decisions.

Answer its follow-up questions, then wait for the report. Three common cases:

- **Public figures**: give a name and public links; you get a report with no extra paperwork.
- **Yourself or people close to you**: state which materials and which period first, and get consent before analysis.
- **Reuse over time**: after the report, say "turn this into a reusable skill"; you get a draft, and you review it before keeping it.

## How it works

1. **Clarify first**: who is being studied, from which materials, for which reader.
2. **Check against what you already believe**: compare your prior impressions with the materials item by item and record what got overturned.
3. **Extract patterns**: turn scattered judgment calls, working habits, and trade-offs into a few groups of rules.
4. **Write the report**: conclusions first, each judgment traceable through a code to its source.
5. **Check before delivery**: run the bundled script; broken evidence mappings, vague headings, and unmapped codes all get reported.

To run the check yourself:

```bash
python3 scripts/check_report.py <your-report.md> --strict
```

## Before you use it

- Get consent before analyzing other people; get authorization before using internal company material.
- The report keeps "what the source actually said" separate from "what the researcher inferred", and never speaks as the subject.
- The check scripts verify format only; they do not guarantee that facts are correct or that judgments are useful.
- For the full rules, read [SKILL.md](SKILL.md) and [references/](references/).

## FAQ

**Q: Can it work with very little material?**
A: Yes. The report states how thin the coverage is and downgrades what evidence cannot support, instead of padding.

**Q: Can I use a report to imitate how this person talks?**
A: No. Insight Distiller deliberately refuses that.

**Q: What is the "baseline and delta ledger" in a report?**
A: A table answering "what does this report add to what you already knew".

## Maintaining the project

```bash
make verify    # architecture check + tests + strict check on the sample report
make install   # install to ~/.cc-switch/skills/insight-distiller
make drift     # compare the repo with the installed copy
```

Engineering constraints and module boundaries: [docs/architecture.md](docs/architecture.md). Open items: [docs/task-pool.md](docs/task-pool.md).

## License

MIT, see [LICENSE](LICENSE).
