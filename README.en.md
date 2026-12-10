<div align="center">

<img src="assets/banner.svg" alt="Insight Distiller" width="100%">

# Insight Distiller

**Hand it your materials; get back judgments you can trace to a source.**

[Sample Report](examples/example-report.md) · [Install & Usage](#install--usage) · [How It Works](#how-it-works) · [中文](README.md)

<!-- The badge's alt text carries the version: arch_check requires each README to
     state vX.Y.Z (constraint 9). The visible version comes from the latest release,
     so a version bump touches only this alt and SKILL.md. -->
[![v0.1.7](https://img.shields.io/github/v/release/Hoodas101/insight-distiller?display_name=tag&sort=semver&label=release)](https://github.com/Hoodas101/insight-distiller/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

## What It Does

Insight Distiller is an AI Agent Skill for **founder/expert research, industry memos, and capturing decision patterns**. Hand it a subject and raw materials, and it produces an insight report where every judgment carries a code linked to its exact source location in the appendix.

**Three things stay in the open**: what is inference, where evidence is thin, and which common assumptions the materials overturn.  
**Three things it refuses to do**: ordinary summaries, psychological diagnosis, or imitating how someone talks.

> Want to see what the output looks like in 3 minutes? Read the [sample report](examples/example-report.md) (fictional subject, format demo only).

## How It Differs from Asking an AI Directly

| Dimension | Asking an AI directly | With Insight Distiller |
| --- | --- | --- |
| Traceability | Claims without sources | Every judgment carries a code mapped to its source in the appendix |
| What's new | Buried in long prose | Dedicated delta table: assumed X → materials say Y → which stands |
| Evidence grading | Everything treated equally | Graded primary / multi-source / single-source / doubtful; weak claims stay out |
| Quality check | Manual rereading | Bundled script runs 10 strict checks and fails on missing evidence |

**Best for**: writing deep profiles, evaluating founders, doing industry research without guessing, or documenting a departing specialist's judgment framework.

## Install & Usage

Requires Python 3.9+ with zero third-party dependencies (optional subtitle download uses an installed `yt-dlp`).

```bash
git clone https://github.com/Hoodas101/insight-distiller.git
cp -r insight-distiller ~/.claude/skills/       # Claude Code
# or: cp -r insight-distiller ~/.workbuddy/skills/  # WorkBuddy
```

Then ask your agent:

> Use Insight Distiller to study [person or company]. The materials are [these links / this folder]. I want to know how they make decisions.

Answer its scoping questions and wait for the report:
- **Public figures**: provide a name and public links to start immediately.
- **Yourself or colleagues**: define the material scope/timeframe and obtain consent first.
- **Ongoing reuse**: after the report, say "turn this into a reusable skill" to generate a draft for your review.

## How It Works

1. **Clarify scope**: subject, source materials, and target reader.
2. **Baseline vs. delta**: compare prior assumptions against the materials and log what gets overturned.
3. **Extract patterns**: synthesize scattered judgment calls, trade-offs, and habits into structured rules.
4. **Write with citations**: conclusions first, every claim linked via code to its source.
5. **Run pre-delivery check**:
   ```bash
   python3 scripts/check_report.py <your-report.md> --strict
   ```

## Boundaries & FAQ

- **Consent & attribution**: get consent before analyzing individuals and authorization for internal company files. Reports strictly separate direct quotes from researcher inference.
- **What the checker covers**: `check_report.py` verifies structure and citation mapping, not real-world factual truth.
- **Works with limited material?** Yes—thin coverage is explicitly disclosed and unsupported claims are downgraded instead of padded.
- **Full specification**: see [SKILL.md](SKILL.md) and [references/](references/).

## Maintaining the Project

```bash
make verify    # architecture check + unit tests + strict sample report check
make install   # install to ~/.cc-switch/skills/insight-distiller
make drift     # compare repo against installed copy
```

See [docs/architecture.md](docs/architecture.md) for constraints and [docs/task-pool.md](docs/task-pool.md) for open items.

## License

[MIT](LICENSE)
