<div align="center">

<img src="assets/banner.svg" alt="Insight Distiller" width="100%">

# Insight Distiller

**Hand it your materials; get back judgments you can trace to a source.**

[Sample Report](examples/example-report.md) · [Install & Usage](#install--usage) · [How It Works](#how-it-works) · [中文](README.md)

<!-- The badge's alt text carries the version: arch_check requires each README to
     state vX.Y.Z (constraint 9). The visible version comes from the latest release,
     so a version bump touches only this alt and SKILL.md. -->
[![v0.1.8](https://img.shields.io/github/v/release/Hoodas101/insight-distiller?display_name=tag&sort=semver&label=release)](https://github.com/Hoodas101/insight-distiller/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

## What It Does

Insight Distiller is an AI Agent Skill for **founder/expert research, organizational analysis, thematic framework distillation, and multi-subject comparison**. Hand it a subject and raw materials—or start from an open question to diagnose and pick candidates—and get a traceable insight report mapped to exact source locations in the appendix.

**Three things stay in the open**: what is inference, where evidence is thin, and which common assumptions the materials overturn.  
**Three things it refuses to do**: ordinary summaries, psychological diagnosis, or imitating how someone talks.

> Want to see what the output looks like in 3 minutes? Read the [sample report](examples/example-report.md) (fictional subject, format demo only).

## How It Differs from Asking an AI Directly

| Dimension | Asking an AI directly | With Insight Distiller |
| --- | --- | --- |
| Traceability | Claims without sources | Every judgment carries a code mapped to its row in the appendix table |
| What's new | Buried in long prose | Dedicated delta table: assumed X → materials say Y → which stands |
| Evidence grading | Everything treated equally | Graded primary / multi-source / single-source / doubtful; weak claims stay out |
| Quality check | Manual rereading | Bundled script runs 13 automated checks (plus `--json` for agent self-repair) |

**Best for**: writing deep profiles, evaluating founders, comparing two companies' operating playbooks, synthesizing domain schools of thought, or documenting a departing specialist's decision framework.

## Install & Usage

Requires Python 3.9+ with zero third-party dependencies (optional subtitle download uses an installed `yt-dlp`).

```bash
git clone https://github.com/Hoodas101/insight-distiller.git
cd insight-distiller
bash install.sh --target claude      # also supports workbuddy | cc-switch | gemini | codex | all
```

Then ask your agent:

> Use Insight Distiller to study [person or company]. The materials are [these links / this folder]. I want to know how they make decisions.

Additional entry points:
- **Open-ended problem**: say "I struggle with analysis paralysis on product bets"—Insight Distiller asks up to 2 clarifying questions and recommends 2–3 distinct candidates (or reusable local skills).
- **Multi-subject comparison**: say "compare A vs. B on pricing decisions" for a unified criteria table and 3-factor divergence breakdown.
- **Ongoing reuse**: after the report, say "turn this into a reusable skill" to run `promote_report_to_skill.py` and generate a schema-aligned draft for review.

## How It Works

1. **Scope & tier**: pick subject mode (person / org / topic / comparison), tier (quick 3-track / standard 6-track / deep), and consent scope.
2. **Prior & collect**: record a prior snapshot, collect across tracks, and pause once before synthesis to review deltas and gaps.
3. **Dual-engine synthesis**: extract moves, triple-tested mental models, heuristics, case cards, misconceptions, and tensions, plus optional external mental-model lenses.
4. **Write with citations**: choose Focused (7 sections) or Comprehensive (up to 21 sections), conclusions first, every anchor mapped to the appendix table.
5. **Run pre-delivery check**:
   ```bash
   python3 scripts/check_report.py <your-report.md> --strict
   python3 scripts/check_report.py <your-report.md> --json
   ```

## Boundaries & FAQ

- **Consent & attribution**: get consent before analyzing individuals and authorization for internal company files. Reports strictly separate direct quotes from researcher inference.
- **What the checker covers**: `check_report.py` verifies structure, writing craft, and citation mapping, not real-world factual truth.
- **Works with limited material or constrained runtimes?** Yes—includes explicit degradation rules for sparse sources (<10) and non-subagent / small-window environments with on-disk checkpoints.
- **Full specification**: see [SKILL.md](SKILL.md) and [references/](references/).

## Maintaining the Project

```bash
make verify                     # architecture check + unit tests + strict sample report check
bash install.sh --target all    # install across supported agent hosts
bash install.sh --drift         # compare repo against installed copy
```

See [docs/architecture.md](docs/architecture.md) for constraints and [docs/task-pool.md](docs/task-pool.md) for open items.

## License

[MIT](LICENSE)
