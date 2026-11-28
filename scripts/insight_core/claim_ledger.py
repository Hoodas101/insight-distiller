"""主张台账（claims.jsonl）结构校验：字段、来源、范围关联与独立交叉检查。

被 validate_claim_ledger.py 与 quality_check.py 共用；本模块不打印、不解析参数。
"""
from __future__ import annotations

import re
from pathlib import Path

from .jsonio import load_json, read_jsonl
from .paths import is_safe_relative
from .schema import is_iso_date, is_published_at
from .task_scope import load_manifest, validate_manifest
from .urls import is_public_http_url

CLAIM_TYPES = {"fact", "statement", "action", "assessment", "inference"}
SOURCE_TYPES = {"primary", "secondary", "user_provided", "local"}
RELATIONS = {"quote", "paraphrase", "inference"}
CONFIDENCE = {"A", "B", "C", "D"}
STATUSES = {"supported", "unverified", "conflicted"}
TTLS = {"permanent", "12m", "3m"}
SCOPE_CLASSES = {"public", "self_private", "third_party_private", "organization_private"}
PRIVATE_SCOPE_CLASSES = {"self_private", "third_party_private", "organization_private"}
SIGNAL_TYPES = {"statement", "action", "follow", "like", "bookmark", "view", "watch", "search", "share", "other"}
SOURCE_LINEAGE = {"original", "independent_observation", "derived", "shared_origin", "unknown"}
CURRENT_RUN_CHECKS = {"direct_location_checked", "independent_cross_check", "materials_agree_only", "not_checked", "unknown"}


def validate_speaker_attribution(source, prefix):
    """Validate an optional speaker label without attempting identification."""
    if "speaker_attribution" not in source:
        return []
    attribution = source.get("speaker_attribution")
    if not isinstance(attribution, dict):
        return [prefix + ": speaker_attribution must be an object"]
    errors = []
    speaker_id = attribution.get("speaker_id")
    label = attribution.get("speaker_label")
    basis = attribution.get("basis")
    if not isinstance(speaker_id, str) or (speaker_id != "unknown" and not re.fullmatch(r"SPK\d{3,}", speaker_id)):
        errors.append(prefix + ": speaker_id must be SPK followed by at least 3 digits or 'unknown'")
    if not isinstance(label, str) or not label.strip():
        errors.append(prefix + ": speaker_label must be non-empty text")
    if not isinstance(basis, str) or not basis.strip():
        errors.append(prefix + ": speaker attribution basis must be non-empty text")
    if speaker_id == "unknown" and label != "未知":
        errors.append(prefix + ": unknown speaker_id requires speaker_label '未知'")
    elif isinstance(speaker_id, str) and speaker_id != "unknown" and label == "未知":
        errors.append(prefix + ": use speaker_id 'unknown' when the speaker label is unknown")
    return errors


def validate_source_provenance(source, prefix, required=False):
    """Validate optional source-family and current-run-check metadata."""
    errors = []
    fields = ("source_family_id", "source_lineage", "current_run_check")
    for field in fields:
        if required and field not in source:
            errors.append(prefix + f": missing {field}; use 'unknown' or 'not_checked' when evidence is unavailable")

    family = source.get("source_family_id")
    if family is not None and (not isinstance(family, str) or
                               (family != "unknown" and not re.fullmatch(r"SF\d{3,}", family))):
        errors.append(prefix + ": source_family_id must match SF followed by at least 3 digits or be 'unknown'")
    lineage = source.get("source_lineage")
    if lineage is not None and (not isinstance(lineage, str) or lineage not in SOURCE_LINEAGE):
        errors.append(prefix + ": invalid source_lineage")
    check = source.get("current_run_check")
    if check is not None and (not isinstance(check, str) or check not in CURRENT_RUN_CHECKS):
        errors.append(prefix + ": invalid current_run_check")
    return errors


def validate_ledger(path, scope_manifest=None, task_scope=None, require_provenance=False):
    path = Path(path)
    if not path.is_file():
        return [f"ledger not found: {path}"]

    scope_ids = None
    task_source_ids = None
    errors = []
    rows = read_jsonl(path, "line", errors)
    if rows is None:
        return errors

    if scope_manifest is not None:
        manifest = load_json(scope_manifest, "scope manifest", errors)
        if manifest is None:
            return errors
        if not isinstance(manifest, dict) or not isinstance(manifest.get("scopes"), list):
            errors.append("scope manifest must be an object with a scopes array")
            return errors
        scope_ids = {s.get("scope_id") for s in manifest["scopes"]
                     if isinstance(s, dict) and isinstance(s.get("scope_id"), str)}

    if task_scope is not None:
        task_manifest, load_error = load_manifest(task_scope)
        if load_error:
            errors.append("task scope: " + load_error)
        else:
            scope_errors, task_source_ids = validate_manifest(task_manifest)
            errors.extend("task scope: " + error for error in scope_errors)

    seen = set()
    required = {"claim_id", "claim", "claim_type", "sources", "confidence", "status",
                "as_of", "ttl", "counterevidence"}
    for lineno, row in rows:
        prefix = f"line {lineno}"
        missing = sorted(required - row.keys())
        if missing:
            errors.append(prefix + ": missing " + ", ".join(missing))
            continue

        cid = row["claim_id"]
        if not isinstance(cid, str) or not re.fullmatch(r"CL\d{3,}", cid):
            errors.append(prefix + ": claim_id must match CL followed by at least 3 digits")
        elif cid in seen:
            errors.append(prefix + f": duplicate claim_id {cid}")
        else:
            seen.add(cid)
        if not isinstance(row["claim"], str) or not row["claim"].strip():
            errors.append(prefix + ": claim must be non-empty text")
        for field, choices, label in (
            ("claim_type", CLAIM_TYPES, "invalid claim_type"),
            ("confidence", CONFIDENCE, "confidence must be A/B/C/D"),
            ("status", STATUSES, "invalid status"),
            ("ttl", TTLS, "ttl must be permanent/12m/3m"),
        ):
            value = row[field]
            if not isinstance(value, str) or value not in choices:
                errors.append(prefix + ": " + label)
        if not is_iso_date(row["as_of"], "YYYY-MM"):
            errors.append(prefix + ": as_of must be a real YYYY-MM calendar date")
        if not isinstance(row["counterevidence"], list):
            errors.append(prefix + ": counterevidence must be an array")

        sources = row["sources"]
        if not isinstance(sources, list) or not sources:
            errors.append(prefix + ": sources must be a non-empty array")
            continue
        independent_cross_check_families = set()
        for index, src in enumerate(sources, 1):
            sp = f"{prefix} source {index}"
            if not isinstance(src, dict):
                errors.append(sp + ": must be an object")
                continue
            errors.extend(validate_speaker_attribution(src, sp))
            errors.extend(validate_source_provenance(src, sp, required=require_provenance))
            family = src.get("source_family_id")
            if (src.get("current_run_check") == "independent_cross_check" and
                    isinstance(family, str) and re.fullmatch(r"SF\d{3,}", family)):
                independent_cross_check_families.add(family)
            for field in ("type", "title", "author", "published_at", "accessed_at", "locator", "relation"):
                value = src.get(field)
                if not isinstance(value, str) or not value.strip():
                    errors.append(sp + f": missing/empty {field}")
            if not isinstance(src.get("type"), str) or src["type"] not in SOURCE_TYPES:
                errors.append(sp + ": invalid type")
            if not isinstance(src.get("relation"), str) or src["relation"] not in RELATIONS:
                errors.append(sp + ": invalid relation")

            published = src.get("published_at")
            if not is_published_at(published):
                errors.append(sp + ": published_at must be a real YYYY[-MM[-DD]] date or unknown")
            accessed = src.get("accessed_at")
            if not is_iso_date(accessed, "YYYY-MM-DD"):
                errors.append(sp + ": accessed_at must be a real YYYY-MM-DD date")

            scope_class = src.get("scope_class")
            scope_id = src.get("scope_id")
            if scope_class is not None and (not isinstance(scope_class, str) or scope_class not in SCOPE_CLASSES):
                errors.append(sp + ": invalid scope_class")
                scope_class = None
            if scope_class in PRIVATE_SCOPE_CLASSES and (not isinstance(scope_id, str) or not re.fullmatch(r"SCP\d{3,}", scope_id)):
                errors.append(sp + ": non-public source requires scope_id matching SCP followed by at least 3 digits")
            if scope_class == "public" and scope_id is not None:
                errors.append(sp + ": public source must not use a private scope_id")
            if scope_manifest is not None and scope_id is not None and (not isinstance(scope_id, str) or scope_id not in scope_ids):
                errors.append(sp + f": scope_id {scope_id!r} is absent from the supplied manifest")
            if isinstance(src.get("type"), str) and src.get("type") in {"local", "user_provided"} and scope_class is None and scope_manifest is not None:
                errors.append(sp + ": local/user_provided source needs scope_class when checking against a manifest")

            task_source_id = src.get("task_source_id")
            if task_source_id is not None and (not isinstance(task_source_id, str) or not re.fullmatch(r"SRC\d{3,}", task_source_id)):
                errors.append(sp + ": task_source_id must match SRC followed by at least 3 digits")
            elif task_scope is not None and task_source_id is None:
                errors.append(sp + ": task-scope checking requires task_source_id for every source")
            elif task_source_ids is not None and task_source_id is not None and task_source_id not in task_source_ids:
                errors.append(sp + f": task_source_id {task_source_id!r} is revoked or absent from the current task allowlist")

            signal_type = src.get("signal_type")
            if signal_type is not None and (not isinstance(signal_type, str) or signal_type not in SIGNAL_TYPES):
                errors.append(sp + ": invalid signal_type")
                signal_type = None
            if signal_type is not None and not is_iso_date(src.get("observed_at"), "YYYY-MM-DD"):
                errors.append(sp + ": activity source with signal_type requires a real observed_at date")
            elif "observed_at" in src and not is_iso_date(src["observed_at"], "YYYY-MM-DD"):
                errors.append(sp + ": observed_at must be a real YYYY-MM-DD date")

            url = src.get("url")
            local = src.get("local_path")
            has_url = isinstance(url, str) and bool(url.strip())
            has_local = isinstance(local, str) and bool(local.strip())
            if has_url == has_local:
                errors.append(sp + ": provide exactly one of url or local_path")
            if has_url and not is_public_http_url(url):
                errors.append(sp + ": URL must be public http(s) with a non-placeholder host; URL shape is not verification")
            if has_local and not is_safe_relative(local):
                errors.append(sp + ": local_path must be relative and must not contain .. or a drive prefix")

        if independent_cross_check_families and len(independent_cross_check_families) < 2:
            errors.append(prefix + ": independent_cross_check requires at least two distinct known source_family_id values")

    if not rows and not errors:
        errors.append("ledger is empty")
    return errors
