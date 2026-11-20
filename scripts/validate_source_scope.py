#!/usr/bin/env python3
"""Validate task-local Insight Distiller source-scope metadata and optional claim links.

This checks structure and internal consistency only. It cannot verify consent,
organizational authority, account permissions, or the truth of user assertions.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

SCOPE_ID = re.compile(r"^SCP\d{3,}$")
PRIVATE_CLASSES = {"self_private", "third_party_private", "organization_private"}
SCOPE_CLASSES = PRIVATE_CLASSES | {"public"}
FORBIDDEN_OPERATIONS = {"write", "delete", "post", "send", "message", "like", "follow", "share", "purchase"}


def is_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def load_json(path, label, errors):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: cannot read valid UTF-8 JSON ({type(exc).__name__})")
        return None


def validate_manifest(data):
    errors = []
    if not isinstance(data, dict):
        return ["manifest must be an object"], set()
    schema_version = data.get("schema_version")
    if not isinstance(schema_version, str) or schema_version not in {"1.0", "1.1"}:
        errors.append("schema_version must be '1.0' or '1.1'")
    scopes = data.get("scopes")
    if not isinstance(scopes, list) or not scopes:
        errors.append("scopes must be a non-empty array")
        return errors, set()

    ids = set()
    required = {
        "scope_id", "subject_type", "source_system", "source_alias", "material_types",
        "time_range", "task_purpose", "authorization", "allowed_operations",
        "excluded_materials", "bystander_policy", "sensitive_scope", "sensitive_data_authorized", "sensitive_categories",
        "external_processing", "retention", "continuity", "status"
    }
    for index, scope in enumerate(scopes, 1):
        p = f"scope {index}"
        if not isinstance(scope, dict):
            errors.append(f"{p} must be an object")
            continue
        missing = sorted(required - scope.keys())
        if missing:
            errors.append(f"{p} missing: {', '.join(missing)}")
            continue
        sid = scope["scope_id"]
        if not isinstance(sid, str) or not SCOPE_ID.fullmatch(sid):
            errors.append(f"{p} scope_id must match SCP followed by at least 3 digits")
        elif sid in ids:
            errors.append(f"{p} duplicate scope_id {sid}")
        else:
            ids.add(sid)

        subject = scope["subject_type"]
        if not isinstance(subject, str) or subject not in {"self", "third_party", "organization"}:
            errors.append(f"{p} invalid subject_type")
            subject = None
        if not isinstance(scope["source_system"], str) or scope["source_system"] not in {"wechat", "wecom", "feishu", "dingtalk", "local_files", "device_activity", "other"}:
            errors.append(f"{p} invalid source_system")
        for key in ("source_alias", "task_purpose"):
            if not isinstance(scope[key], str) or not scope[key].strip():
                errors.append(f"{p} {key} must be non-empty text")

        materials = scope["material_types"]
        allowed_materials = {"chat_messages", "documents", "files", "search_events", "view_events", "watch_events", "follow_events", "like_events", "bookmark_events", "share_events", "other"}
        if not isinstance(materials, list) or not materials or any(not isinstance(x, str) or x not in allowed_materials for x in materials):
            errors.append(f"{p} material_types must be a non-empty array of supported values")

        window = scope["time_range"]
        if not isinstance(window, dict) or not is_date(window.get("start")) or not is_date(window.get("end")):
            errors.append(f"{p} time_range.start/end must be real YYYY-MM-DD dates")
        elif window["start"] > window["end"]:
            errors.append(f"{p} time_range.start must not be after end")

        auth = scope["authorization"]
        if not isinstance(auth, dict):
            errors.append(f"{p} authorization must be an object")
        else:
            for key in ("self_confirmed", "subject_consent_confirmed", "organization_approval_confirmed", "identifiable_third_party_subjects"):
                if not isinstance(auth.get(key), bool):
                    errors.append(f"{p} authorization.{key} must be boolean")
            if not is_date(auth.get("confirmed_at")):
                errors.append(f"{p} authorization.confirmed_at must be a real YYYY-MM-DD date")
            if subject == "self" and auth.get("self_confirmed") is not True:
                errors.append(f"{p} self data requires explicit user confirmation")
            if subject == "third_party" and auth.get("subject_consent_confirmed") is not True:
                errors.append(f"{p} third-party data requires subject consent confirmation")
            if subject == "organization" and auth.get("organization_approval_confirmed") is not True:
                errors.append(f"{p} organization data requires organization approval confirmation")
            if subject == "organization" and auth.get("identifiable_third_party_subjects") is True and auth.get("subject_consent_confirmed") is not True:
                errors.append(f"{p} identifiable third-party targets in organization data require separate subject consent")

        operations = scope["allowed_operations"]
        if not isinstance(operations, list) or not operations or any(not isinstance(x, str) for x in operations):
            errors.append(f"{p} allowed_operations must be a non-empty string array")
        elif FORBIDDEN_OPERATIONS.intersection(x.casefold() for x in operations):
            errors.append(f"{p} allowed_operations includes a write or account action")
        elif not set(operations).issubset({"read", "summarize", "analyze", "quote_short_excerpt"}):
            errors.append(f"{p} allowed_operations contains an unsupported value")

        excluded = scope["excluded_materials"]
        if not isinstance(excluded, list) or any(not isinstance(x, str) for x in excluded):
            errors.append(f"{p} excluded_materials must be a string array")
        if not isinstance(scope["bystander_policy"], str) or scope["bystander_policy"] not in {"exclude", "redact", "separate_consent_only"}:
            errors.append(f"{p} invalid bystander_policy")
        if not isinstance(scope["sensitive_scope"], str) or scope["sensitive_scope"] not in {"none", "named_categories", "all_within_selected_sources"}:
            errors.append(f"{p} invalid sensitive_scope")
        if not isinstance(scope["sensitive_data_authorized"], bool):
            errors.append(f"{p} sensitive_data_authorized must be boolean")
        elif scope["sensitive_scope"] != "none" and scope["sensitive_data_authorized"] is not True:
            errors.append(f"{p} sensitive content requires explicit authorization")
        elif scope["sensitive_scope"] == "none" and scope["sensitive_data_authorized"] is True:
            errors.append(f"{p} sensitive_data_authorized must be false when sensitive_scope is none")
        categories = scope["sensitive_categories"]
        if not isinstance(categories, list) or any(not isinstance(x, str) for x in categories):
            errors.append(f"{p} sensitive_categories must be a string array")
        elif scope["sensitive_scope"] == "named_categories" and not categories:
            errors.append(f"{p} named_categories requires at least one category")
        elif scope["sensitive_scope"] == "all_within_selected_sources" and subject != "self":
            errors.append(f"{p} all_within_selected_sources is available only for explicitly authorized self data")
        elif scope["sensitive_scope"] == "none" and categories:
            errors.append(f"{p} sensitive_categories must be empty when sensitive_scope is none")

        ext = scope["external_processing"]
        if schema_version == "1.0":
            if not isinstance(ext, dict) or not isinstance(ext.get("approved"), bool) or not isinstance(ext.get("services"), list):
                errors.append(f"{p} legacy external_processing requires approved boolean and services array")
            elif ext["services"] and ext["approved"] is not True:
                errors.append(f"{p} external services require explicit approval")
            elif ext["approved"] is True:
                errors.append(f"{p} schema 1.0 cannot document task-scoped external consent details; upgrade to schema 1.1")
        elif not isinstance(ext, dict):
            errors.append(f"{p} external_processing must be an object")
        else:
            ext_required = {"approved", "services", "data_categories", "purpose", "retention_status", "retention_disclosure", "unknown_retention_accepted", "consent_confirmed_at"}
            missing_ext = sorted(ext_required - ext.keys())
            if missing_ext:
                errors.append(f"{p} external_processing missing: {', '.join(missing_ext)}")
            if not isinstance(ext.get("approved"), bool):
                errors.append(f"{p} external_processing.approved must be boolean")
            for field in ("services", "data_categories"):
                value = ext.get(field)
                if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
                    errors.append(f"{p} external_processing.{field} must be a string array")
            if not isinstance(ext.get("unknown_retention_accepted"), bool):
                errors.append(f"{p} external_processing.unknown_retention_accepted must be boolean")
            approved = ext.get("approved") is True
            if approved:
                if not ext.get("services"):
                    errors.append(f"{p} external approval must name at least one service/provider")
                if not ext.get("data_categories"):
                    errors.append(f"{p} external approval must name data categories")
                if not isinstance(ext.get("purpose"), str) or not ext["purpose"].strip():
                    errors.append(f"{p} external approval must disclose its purpose")
                if not isinstance(ext.get("retention_status"), str) or ext.get("retention_status") not in {"known", "unknown"}:
                    errors.append(f"{p} external approval must disclose whether retention is known")
                if not isinstance(ext.get("retention_disclosure"), str) or not ext["retention_disclosure"].strip():
                    errors.append(f"{p} external approval must record retention disclosure or state unknown")
                if not is_date(ext.get("consent_confirmed_at")):
                    errors.append(f"{p} external approval requires task-scoped consent_confirmed_at date")
                if ext.get("retention_status") == "unknown" and ext.get("unknown_retention_accepted") is not True:
                    errors.append(f"{p} unknown retention requires explicit user acceptance")
                if ext.get("retention_status") == "known" and ext.get("unknown_retention_accepted") is True:
                    errors.append(f"{p} unknown_retention_accepted must be false when retention is known")
            else:
                if ext.get("services") or ext.get("data_categories"):
                    errors.append(f"{p} unapproved external processing must not name active services or data categories")
                for field in ("purpose", "retention_status", "retention_disclosure", "consent_confirmed_at"):
                    if ext.get(field) is not None:
                        errors.append(f"{p} unapproved external processing must set {field} to null")
                if ext.get("unknown_retention_accepted") is not False:
                    errors.append(f"{p} unapproved external processing must not record acceptance")

        retention = scope["retention"]
        if not isinstance(retention, dict):
            errors.append(f"{p} retention must be an object")
        else:
            mode = retention.get("mode")
            if not isinstance(mode, str) or mode not in {"task_end", "explicit_expiry", "ongoing_user_requested"}:
                errors.append(f"{p} invalid retention.mode")
            if not isinstance(retention.get("keep_derived_summary"), bool):
                errors.append(f"{p} retention.keep_derived_summary must be boolean")
            expiry = retention.get("expires_on")
            if expiry is not None and not is_date(expiry):
                errors.append(f"{p} retention.expires_on must be null or a real YYYY-MM-DD date")
            if mode == "explicit_expiry" and expiry is None:
                errors.append(f"{p} explicit_expiry requires expires_on")

        continuity = scope["continuity"]
        if not isinstance(continuity, dict):
            errors.append(f"{p} continuity must be an object")
        else:
            mode = continuity.get("mode")
            requested = continuity.get("user_requested")
            cadence = continuity.get("cadence")
            if not isinstance(mode, str) or mode not in {"one_off", "user_requested_periodic"}:
                errors.append(f"{p} invalid continuity.mode")
            if not isinstance(requested, bool):
                errors.append(f"{p} continuity.user_requested must be boolean")
            if mode == "one_off" and (requested is not False or cadence not in (None, "")):
                errors.append(f"{p} one_off scope must not request cadence")
            if mode == "user_requested_periodic" and (requested is not True or not isinstance(cadence, str) or not cadence.strip()):
                errors.append(f"{p} periodic analysis requires explicit user request and cadence")
            if mode == "user_requested_periodic" and retention.get("mode") != "ongoing_user_requested":
                errors.append(f"{p} periodic analysis requires ongoing_user_requested retention")

        if not isinstance(scope["status"], str) or scope["status"] not in {"active", "revoked"}:
            errors.append(f"{p} invalid status")
    return errors, ids


def validate_claim_links(claims_path, scope_ids):
    errors = []
    try:
        lines = Path(claims_path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        return [f"claims: cannot read UTF-8 JSONL ({type(exc).__name__})"]
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"claims line {lineno}: invalid JSON")
            continue
        for idx, src in enumerate(row.get("sources", []) if isinstance(row, dict) else [], 1):
            if not isinstance(src, dict):
                continue
            scope_class = src.get("scope_class")
            source_type = src.get("type")
            if scope_class is not None and (not isinstance(scope_class, str) or scope_class not in SCOPE_CLASSES):
                errors.append(f"claims line {lineno} source {idx}: invalid scope_class")
                continue
            if scope_class is None and isinstance(source_type, str) and source_type in {"local", "user_provided"}:
                errors.append(f"claims line {lineno} source {idx}: local/user_provided source requires scope_class")
                continue
            private = scope_class in PRIVATE_CLASSES
            sid = src.get("scope_id")
            if private and (not isinstance(sid, str) or not sid):
                errors.append(f"claims line {lineno} source {idx}: private source requires scope_id")
            elif sid is not None and (not isinstance(sid, str) or sid not in scope_ids):
                errors.append(f"claims line {lineno} source {idx}: scope_id {sid!r} is absent from manifest")
            elif scope_class == "public" and sid is not None:
                errors.append(f"claims line {lineno} source {idx}: public source should not use a private scope_id")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="Task-local source-scope.json")
    parser.add_argument("--claims", help="Optional claims.jsonl to cross-check source scope IDs")
    args = parser.parse_args(argv)
    errors = []
    data = load_json(args.manifest, "manifest", errors)
    if data is not None:
        more, ids = validate_manifest(data)
        errors.extend(more)
        if args.claims:
            errors.extend(validate_claim_links(args.claims, ids))
    if errors:
        print("✗ Source-scope structure invalid:")
        for error in errors:
            print("  - " + error)
        print("Note: structural checks cannot verify consent, organizational approval, account permissions, or data handling by external services.")
        return 1
    print("✓ Source-scope structure valid. Authorization and real-world permissions still require human confirmation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
