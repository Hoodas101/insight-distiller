#!/usr/bin/env python3
"""Validate exact quote spans and gate factual source-status summaries."""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path
from insight_core.paths import write_text_new
from insight_core.checks import ensure_utf8_console

ensure_utf8_console()

CATEGORIES = ("factual_claims", "scope_statements", "process_statements", "non_claims")
FACT_STATUSES = {"supported", "partially_supported", "unverified", "contradicted"}


def validate_source_check(answer_text, source_check):
    """Validate exact contiguous spans using Python Unicode code-point indexes.

    No trimming, normalization, fuzzy matching, byte offsets, or grapheme offsets are used.
    Invalid factual claims are excluded from the eligible status counts.
    """
    errors = []
    checks = []
    excluded_claims = []
    eligible_statuses = collections.Counter()
    total = 0

    if not isinstance(answer_text, str):
        return {
            "status": "FAIL_STOP",
            "summary_status": "NOT_COMMITTED",
            "eligible_claim_status_counts_preview": {},
            "excluded_claims": [],
            "errors": ["answer_text must be a string"],
            "quote_method": "Python Unicode code-point indexes; zero-based start, exclusive end; exact substring; no normalization",
        }
    if not isinstance(source_check, dict):
        return {
            "status": "FAIL_STOP",
            "summary_status": "NOT_COMMITTED",
            "eligible_claim_status_counts_preview": {},
            "excluded_claims": [],
            "errors": ["source_check must be an object"],
            "quote_method": "Python Unicode code-point indexes; zero-based start, exclusive end; exact substring; no normalization",
        }

    for category in CATEGORIES:
        entries = source_check.get(category)
        if not isinstance(entries, list):
            errors.append(f"{category} must be an array")
            continue
        for index, item in enumerate(entries):
            total += 1
            item_id = f"{category}[{index}]"
            reasons = []
            if not isinstance(item, dict):
                reasons.append("item must be an object")
                item = {}

            quote = item.get("quote")
            start = item.get("start_cp")
            end = item.get("end_cp")
            if not isinstance(quote, str) or not quote:
                reasons.append("quote must be non-empty text")
            if not isinstance(start, int) or isinstance(start, bool):
                reasons.append("start_cp must be an integer Unicode code-point offset")
            if not isinstance(end, int) or isinstance(end, bool):
                reasons.append("end_cp must be an integer Unicode code-point offset")
            if isinstance(start, int) and not isinstance(start, bool) and isinstance(end, int) and not isinstance(end, bool):
                if not (0 <= start < end <= len(answer_text)):
                    reasons.append("offset range must satisfy 0 <= start_cp < end_cp <= len(answer_text)")
                elif isinstance(quote, str) and answer_text[start:end] != quote:
                    reasons.append("quote is not the exact contiguous substring at the supplied offsets")

            status = item.get("status") if category == "factual_claims" else None
            if category == "factual_claims":
                claim = item.get("claim")
                if not isinstance(claim, str) or not claim.strip():
                    reasons.append("factual claim must be non-empty text")
                if not isinstance(status, str) or status not in FACT_STATUSES:
                    reasons.append("factual status is missing or invalid")

            valid = not reasons
            checks.append({
                "item_id": item_id,
                "category": category,
                "valid": valid,
                "source_status_eligible": category == "factual_claims" and valid,
                "status": status,
                "reasons": reasons,
            })
            if category == "factual_claims":
                if valid:
                    eligible_statuses[status] += 1
                else:
                    excluded_claims.append({"item_id": item_id, "status": status, "reasons": reasons})
            if reasons:
                errors.extend(f"{item_id}: {reason}" for reason in reasons)

    passed = not errors
    return {
        "status": "PASS" if passed else "FAIL_STOP",
        "summary_status": "COMMITTED" if passed else "NOT_COMMITTED",
        "quote_method": "Python Unicode code-point indexes; zero-based start, exclusive end; exact substring; no normalization",
        "total_quote_items": total,
        "valid_quote_items": sum(row["valid"] for row in checks),
        "invalid_quote_items": sum(not row["valid"] for row in checks),
        "eligible_claim_status_counts_preview": dict(sorted(eligible_statuses.items())),
        "source_status_counts": dict(sorted(eligible_statuses.items())) if passed else None,
        "checks": checks,
        "excluded_claims": excluded_claims,
        "errors": errors,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answer_text", help="UTF-8 file containing the exact answer body checked by the source checker")
    parser.add_argument("source_check_json", help="UTF-8 JSON object with the four required claim/statement arrays")
    parser.add_argument("--output", help="Optional new JSON report path (must not exist or pass through a symlink); otherwise print to stdout")
    args = parser.parse_args(argv)
    try:
        answer_text = Path(args.answer_text).read_text(encoding="utf-8")
        source_check = json.loads(Path(args.source_check_json).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"cannot read quote-validation inputs: {type(exc).__name__}", file=sys.stderr)
        return 2
    report = validate_source_check(answer_text, source_check)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        try:
            write_text_new(args.output, text)
        except (OSError, ValueError) as exc:
            print(f"cannot write quote-validation report: {type(exc).__name__}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(text)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
