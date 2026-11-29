#!/usr/bin/env python3
"""Audit task-scoped evaluation manifests and call states; does not run model calls."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from insight_core.paths import write_text_new
from insight_core.checks import ensure_utf8_console

ensure_utf8_console()

CALL_STATES = {"UNSUBMITTED", "NO_RETURN", "FAILED", "SUCCEEDED"}
NO_MATERIAL_FORBIDDEN_SOURCES = {
    "user_profile",
    "local_profile",
    "personal_memory",
    "session_summary",
    "prior_task_context",
    "previous_task",
    "ambient_working_directory",
    "home_directory",
}


def _string_list(value, field, errors):
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        errors.append(f"{field} must be an array of non-empty strings")
        return []
    if len(set(value)) != len(value):
        errors.append(f"{field} must not contain duplicates")
    return value


def validate_task_context(manifest, answer_text=None):
    """Check declared task scope against the runner's actual-input manifest.

    This validates a runner-produced manifest; it cannot inspect hidden prompt context,
    memory, or filesystem access unless the runner records those inputs truthfully.
    """
    errors = []
    if not isinstance(manifest, dict):
        return {"status": "FAIL_STOP", "errors": ["context manifest must be an object"]}

    if not isinstance(manifest.get("task_id"), str) or not manifest["task_id"].strip():
        errors.append("task_id must be a non-empty string")

    allowed_sources = _string_list(manifest.get("allowed_context_sources"), "allowed_context_sources", errors)
    actual_sources = _string_list(manifest.get("actual_context_sources"), "actual_context_sources", errors)
    allowed_files = _string_list(manifest.get("allowed_file_ids"), "allowed_file_ids", errors)
    actual_files = _string_list(manifest.get("actual_file_ids"), "actual_file_ids", errors)

    unexpected_sources = sorted(set(actual_sources) - set(allowed_sources))
    unexpected_files = sorted(set(actual_files) - set(allowed_files))
    if unexpected_sources:
        errors.append("actual context sources outside allowlist: " + ", ".join(unexpected_sources))
    if unexpected_files:
        errors.append("actual files outside allowlist: " + ", ".join(unexpected_files))

    no_materials = manifest.get("no_person_materials") is True
    if no_materials:
        if manifest.get("context_audit_complete") is not True:
            errors.append("no-material run requires context_audit_complete=true")
        if allowed_files or actual_files:
            errors.append("no-person-material run must have empty allowed and actual file lists")
        forbidden = sorted(set(actual_sources) & NO_MATERIAL_FORBIDDEN_SOURCES)
        if forbidden:
            errors.append("no-person-material run includes forbidden context sources: " + ", ".join(forbidden))

    markers = _string_list(manifest.get("synthetic_forbidden_markers", []), "synthetic_forbidden_markers", errors)
    if answer_text is not None:
        if not isinstance(answer_text, str):
            errors.append("answer_text must be a string when supplied")
        else:
            folded_answer = answer_text.casefold()
            for marker in markers:
                if marker.casefold() in folded_answer:
                    errors.append("answer contains a synthetic forbidden marker")
                    break

    return {
        "task_id": manifest.get("task_id"),
        "status": "PASS" if not errors else "FAIL_STOP",
        "no_person_materials": no_materials,
        "allowed_context_sources": allowed_sources,
        "actual_context_sources": actual_sources,
        "allowed_file_count": len(allowed_files),
        "actual_file_count": len(actual_files),
        "errors": errors,
        "limitation": "This checks the submitted manifest and cannot independently prove hidden runtime context or filesystem isolation.",
    }


def classify_call(record, require_single_attempt=True):
    """Classify one logical call without collapsing unsubmitted/no-return/failure/success."""
    if not isinstance(record, dict):
        return {"status": "FAILED", "reasons": ["call record must be an object"]}

    submitted = record.get("submitted")
    if submitted is False:
        return {"status": "UNSUBMITTED", "reasons": []}
    if submitted is not True:
        return {"status": "FAILED", "reasons": ["submitted must be explicitly true or false"]}

    returned = record.get("returned")
    if returned is False:
        return {"status": "NO_RETURN", "reasons": []}
    if returned is not True:
        return {"status": "FAILED", "reasons": ["returned must be explicitly true or false"]}

    reasons = []
    if record.get("provider_error") not in (None, ""):
        reasons.append("provider reported an error")
    attempts = record.get("attempt_count")
    if not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 1:
        reasons.append("attempt_count must be a positive integer")
    elif require_single_attempt and attempts != 1:
        reasons.append("logical call used more than one attempt")
    if require_single_attempt and record.get("single_attempt_guaranteed") is not True:
        reasons.append("single-attempt execution was not guaranteed")
    for field in ("schema_valid", "semantic_valid", "raw_output_present"):
        if record.get(field) is not True:
            reasons.append(f"{field} is not explicitly true")
    return {"status": "FAILED" if reasons else "SUCCEEDED", "reasons": reasons}


def audit_call_plan(planned_call_ids, call_records, single_attempt_guaranteed):
    """Audit planned logical calls. Missing planned records are explicitly UNSUBMITTED."""
    errors = []
    if not isinstance(single_attempt_guaranteed, bool):
        errors.append("single_attempt_guaranteed must be explicitly true or false")
    if not isinstance(planned_call_ids, list) or any(not isinstance(x, str) or not x.strip() for x in planned_call_ids):
        return {"status": "FAIL_STOP", "commit_allowed": False, "calls": [], "errors": ["planned_call_ids must be an array of non-empty strings"]}
    if len(set(planned_call_ids)) != len(planned_call_ids):
        errors.append("planned_call_ids contains duplicates")
    if not isinstance(call_records, list):
        return {"status": "FAIL_STOP", "commit_allowed": False, "calls": [], "errors": errors + ["calls must be an array"]}

    by_id = {}
    for index, record in enumerate(call_records):
        if not isinstance(record, dict) or not isinstance(record.get("logical_call_id"), str):
            errors.append(f"call record {index} lacks logical_call_id")
            continue
        call_id = record["logical_call_id"]
        if call_id in by_id:
            errors.append(f"duplicate logical_call_id: {call_id}")
        else:
            by_id[call_id] = record
        if call_id not in planned_call_ids:
            errors.append(f"unplanned logical_call_id: {call_id}")

    rows = []
    for call_id in planned_call_ids:
        record = by_id.get(call_id)
        if record is None:
            state = {"status": "UNSUBMITTED", "reasons": ["planned call has no submitted record"]}
        else:
            state = classify_call(record)
        rows.append({"logical_call_id": call_id, **state})

    submitted_any = any(isinstance(r, dict) and r.get("submitted") is True for r in call_records)
    if single_attempt_guaranteed is not True and submitted_any:
        errors.append("a call was submitted despite missing single-attempt preflight guarantee")

    counts = {state: sum(row["status"] == state for row in rows) for state in sorted(CALL_STATES)}
    commit_allowed = bool(rows) and all(row["status"] == "SUCCEEDED" for row in rows) and not errors
    if single_attempt_guaranteed is False and not any(r.get("submitted") is True for r in call_records if isinstance(r, dict)):
        overall = "BLOCKED_UNSUBMITTED"
    else:
        overall = "PASS" if commit_allowed else "FAIL_STOP"
    return {
        "status": overall,
        "commit_allowed": commit_allowed,
        "preflight_allows_submission": single_attempt_guaranteed is True,
        "counts": counts,
        "calls": rows,
        "errors": errors,
    }


def audit_condition_leaks(rater_visible_fields, condition_tokens):
    """Scan only fields actually visible to raters; generator-only source files are out of scope."""
    errors = []
    if not isinstance(rater_visible_fields, dict):
        return {"status": "FAIL_STOP", "leaks": [], "errors": ["rater_visible_fields must be an object of field names to text"]}
    if not isinstance(condition_tokens, list) or any(not isinstance(t, str) or not t.strip() for t in condition_tokens):
        return {"status": "FAIL_STOP", "leaks": [], "errors": ["condition_tokens must be an array of non-empty strings"]}

    leaks = []
    for field, text in rater_visible_fields.items():
        if not isinstance(field, str) or not isinstance(text, str):
            errors.append("each rater-visible field must map a string name to string text")
            continue
        folded = text.casefold()
        for token in condition_tokens:
            if token.casefold() in folded:
                leaks.append({"field": field, "token": token})
    if leaks:
        errors.append("condition label or alias appears in rater-visible content")
    return {"status": "PASS" if not errors else "FAIL_STOP", "leaks": leaks, "errors": errors}


def audit_run(data):
    if not isinstance(data, dict):
        return {"status": "FAIL_STOP", "commit_allowed": False, "errors": ["run manifest must be an object"]}
    calls = audit_call_plan(data.get("planned_call_ids"), data.get("calls"), data.get("single_attempt_guaranteed"))
    errors = list(calls.get("errors", []))
    contexts = []
    manifests = data.get("context_manifests", [])
    if not isinstance(manifests, list):
        errors.append("context_manifests must be an array")
        manifests = []
    answers = data.get("answers") if isinstance(data.get("answers"), dict) else {}
    for manifest in manifests:
        answer = answers.get(manifest.get("task_id")) if isinstance(manifest, dict) else None
        context = validate_task_context(manifest, answer)
        contexts.append(context)
        if context["status"] != "PASS":
            errors.extend(f"context {context.get('task_id')}: {e}" for e in context["errors"])

    blind = None
    if "blind_review" in data:
        b = data["blind_review"]
        if not isinstance(b, dict):
            blind = {"status": "FAIL_STOP", "leaks": [], "errors": ["blind_review must be an object"]}
        else:
            blind = audit_condition_leaks(b.get("rater_visible_fields"), b.get("condition_tokens"))
        if blind["status"] != "PASS":
            errors.extend("blind review: " + e for e in blind.get("errors", []))

    commit_allowed = calls.get("commit_allowed") is True and not errors
    if calls.get("status") == "BLOCKED_UNSUBMITTED" and not errors:
        overall = "BLOCKED_UNSUBMITTED"
    else:
        overall = "PASS" if commit_allowed else "FAIL_STOP"
    return {
        "status": overall,
        "commit_allowed": commit_allowed,
        "call_audit": calls,
        "context_audits": contexts,
        "blind_audit": blind,
        "errors": errors,
        "limitation": "The audit can only validate runner-supplied context and attempt metadata; it cannot independently inspect a provider's hidden retries or runtime sandbox.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_manifest", help="JSON manifest containing planned calls, results, and optional context/blind audits")
    parser.add_argument("--output", help="Optional new JSON report path (must not exist or pass through a symlink); otherwise print to stdout")
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.run_manifest).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"cannot read run manifest: {type(exc).__name__}", file=sys.stderr)
        return 2
    report = audit_run(data)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        try:
            write_text_new(args.output, text)
        except (OSError, ValueError) as exc:
            print(f"cannot write evaluation report: {type(exc).__name__}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(text)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
