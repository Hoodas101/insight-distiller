#!/usr/bin/env python3
"""Validate a task-local source allowlist and recorded execution metadata.

This checks only the supplied records and their internal consistency. It cannot
verify that authorization is genuine, stop/cancel network or provider work, or
prove what a third party actually received, retained, or deleted.
"""
import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

SOURCE_ID = re.compile(r"^SRC\d{3,}$")
WORK_ID = re.compile(r"^WK\d{3,}$")
CHANGE_ID = re.compile(r"^CHG\d{3,}$")
TIMECODE = re.compile(r"^(\d{2,}):([0-5]\d):([0-5]\d)(?:\.(\d{1,3}))?$")
SOURCE_TYPES = {"public_web", "public_media", "local_file", "user_provided", "other"}
SOURCE_STATES = {"allowlisted", "revoked", "excluded", "superseded"}
OPERATIONS = {"read", "request", "extract", "transcribe", "analyze", "quote_short_excerpt"}
WORK_TYPES = {"request", "download", "transcription", "research_note", "claim", "report_output", "other"}
ACTIVITY_STATES = {"planned", "in_progress", "completed", "cancelled", "unknown"}
LOCAL_STATES = {"not_applicable", "present", "deleted", "retained_authorized", "not_controllable", "unknown"}
EVIDENCE_STATES = {"current", "invalidated", "historical_output_uncontrolled", "not_applicable"}


def is_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def parse_timecode(value):
    if not isinstance(value, str):
        return None
    match = TIMECODE.fullmatch(value)
    if not match:
        return None
    hours, minutes, seconds, fraction = match.groups()
    try:
        return Decimal(int(hours) * 3600 + int(minutes) * 60 + int(seconds)) + Decimal("0." + fraction) if fraction else Decimal(int(hours) * 3600 + int(minutes) * 60 + int(seconds))
    except (InvalidOperation, ValueError):
        return None


def check_fields(value, required, allowed, prefix, errors):
    if not isinstance(value, dict):
        errors.append(prefix + " must be an object")
        return
    missing = sorted(set(required) - value.keys())
    extra = sorted(value.keys() - set(allowed))
    if missing:
        errors.append(prefix + " missing: " + ", ".join(missing))
    if extra:
        errors.append(prefix + " has unsupported fields: " + ", ".join(extra))


def check_interval(value, prefix, errors):
    if not isinstance(value, dict):
        errors.append(prefix + " must be an object with start/end timecodes")
        return None
    check_fields(value, {"start", "end"}, {"start", "end"}, prefix, errors)
    start = parse_timecode(value.get("start"))
    end = parse_timecode(value.get("end"))
    if start is None or end is None:
        errors.append(prefix + " start/end must use HH:MM:SS[.mmm]")
        return None
    if start >= end:
        errors.append(prefix + " start must be earlier than end")
        return None
    return (start, end)


def contained_in_any(interval, allowed):
    return interval is not None and any(interval[0] >= start and interval[1] <= end for start, end in allowed)


def string_array(value, prefix, errors, *, nonempty=False):
    if not isinstance(value, list) or (nonempty and not value) or any(not isinstance(item, str) or not item.strip() for item in value):
        errors.append(prefix + (" must be a non-empty" if nonempty else " must be a") + " array of non-empty strings")
        return False
    return True


def unique_ids(value, pattern, prefix, errors):
    if not isinstance(value, list):
        errors.append(prefix + " must be an array")
        return []
    result = []
    seen = set()
    for item in value:
        if not isinstance(item, str) or not pattern.fullmatch(item):
            errors.append(prefix + " contains an invalid ID")
        elif item in seen:
            errors.append(prefix + f" contains duplicate ID {item}")
        else:
            seen.add(item)
            result.append(item)
    return result


def validate_external_processing(record, source_type, media_allowed, prefix, errors):
    if not isinstance(record, dict):
        errors.append(prefix + " must be an object")
        return
    ext_fields = {"approval_status", "service", "purpose", "data_categories", "retention_status", "retention_disclosure", "unknown_retention_accepted", "consent_recorded_on", "actual_submissions"}
    check_fields(record, ext_fields, ext_fields, prefix, errors)
    status = record.get("approval_status")
    if status not in {"approved", "not_approved", "not_required"}:
        errors.append(prefix + ".approval_status is invalid")
        status = None
    service = record.get("service")
    purpose = record.get("purpose")
    categories = record.get("data_categories")
    retention = record.get("retention_status")
    disclosure = record.get("retention_disclosure")
    accepted = record.get("unknown_retention_accepted")
    consent_date = record.get("consent_recorded_on")

    if not isinstance(categories, list) or any(not isinstance(x, str) or not x.strip() for x in categories):
        errors.append(prefix + ".data_categories must be an array of non-empty strings")
        categories = []
    if not isinstance(accepted, bool):
        errors.append(prefix + ".unknown_retention_accepted must be boolean")
    if status == "approved":
        for field, value in (("service", service), ("purpose", purpose), ("retention_disclosure", disclosure)):
            if not isinstance(value, str) or not value.strip():
                errors.append(prefix + f" approved processing requires non-empty {field}")
        if not categories:
            errors.append(prefix + " approved processing requires data_categories")
        if retention not in {"known", "unknown"}:
            errors.append(prefix + " approved processing must record known/unknown retention")
        if retention == "unknown" and accepted is not True:
            errors.append(prefix + " unknown retention requires explicit acceptance to be recorded")
        if retention == "known" and accepted is True:
            errors.append(prefix + " unknown_retention_accepted must be false when retention is known")
        if not is_date(consent_date):
            errors.append(prefix + " approved processing requires a real consent_recorded_on date")
    elif status in {"not_approved", "not_required"}:
        if service is not None or purpose is not None or categories:
            errors.append(prefix + " non-approved processing must not list an active service, purpose, or data category")
        if retention != "not_used" or disclosure is not None or accepted is not False or consent_date is not None:
            errors.append(prefix + " non-approved processing must use not_used retention and no consent/acceptance record")

    submissions = record.get("actual_submissions")
    if not isinstance(submissions, list):
        errors.append(prefix + ".actual_submissions must be an array")
        return
    for index, submission in enumerate(submissions, 1):
        p = f"{prefix} actual_submissions[{index}]"
        if not isinstance(submission, dict):
            errors.append(p + " must be an object")
            continue
        submission_fields = {"status", "service", "submitted_on", "data_description", "media_interval", "retention_status", "retention_disclosure"}
        check_fields(submission, submission_fields, submission_fields, p, errors)
        state = submission.get("status")
        actual_service = submission.get("service")
        submitted_on = submission.get("submitted_on")
        description = submission.get("data_description")
        retention_state = submission.get("retention_status")
        retention_note = submission.get("retention_disclosure")
        if state not in {"submitted", "not_submitted", "unknown"}:
            errors.append(p + ".status is invalid")
            continue
        if not isinstance(description, str):
            errors.append(p + ".data_description must be text")
        media_range = submission.get("media_interval")
        parsed_range = None
        if media_range is not None:
            parsed_range = check_interval(media_range, p + ".media_interval", errors)
        if source_type == "public_media" and state == "submitted" and parsed_range is None:
            errors.append(p + " submitted media requires the exact submitted media_interval")
        if source_type != "public_media" and media_range is not None:
            errors.append(p + " media_interval is only valid for public_media sources")
        if parsed_range is not None and not contained_in_any(parsed_range, media_allowed):
            errors.append(p + " media_interval falls outside the currently authorized interval")

        if state == "submitted":
            if status != "approved":
                errors.append(p + " records an external submission without recorded task-specific approval")
            if not isinstance(actual_service, str) or not actual_service.strip():
                errors.append(p + " submitted status requires service")
            elif isinstance(service, str) and actual_service != service:
                errors.append(p + " service differs from the approved service")
            if not is_date(submitted_on):
                errors.append(p + " submitted status requires a real submitted_on date")
            if retention_state not in {"known", "unknown", "not_reported"}:
                errors.append(p + " must record actual retention as known, unknown, or not_reported")
            if retention_state == "unknown" and (not isinstance(retention_note, str) or not retention_note.strip()):
                errors.append(p + " unknown actual retention requires an explicit disclosure")
        elif state == "not_submitted":
            if actual_service is not None or submitted_on is not None:
                errors.append(p + " not_submitted must not name a service or submission date")
            if retention_state != "not_applicable" or retention_note is not None:
                errors.append(p + " not_submitted must use not_applicable retention")
        else:
            errors.append(p + " actual submission status is unknown; reconcile and keep affected work paused")
            if not isinstance(actual_service, (str, type(None))):
                errors.append(p + " unknown status service must be text or null")
            if submitted_on is not None:
                errors.append(p + " unknown status must not claim a submission date")
            if status != "approved":
                errors.append(p + " cannot pass current checks while submission status is unknown and approval is absent")
            if retention_state not in {"unknown", "not_reported", "not_applicable"}:
                errors.append(p + " unknown submission status must not claim verified retention")


def validate_manifest(data):
    errors = []
    if not isinstance(data, dict):
        return ["manifest must be an object"], set()
    manifest_fields = {"schema_version", "task_id", "current_allowlist", "sources", "processing_log", "scope_changes"}
    check_fields(data, manifest_fields, manifest_fields, "manifest", errors)
    if data.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'")
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or not re.fullmatch(r"TASK-[A-Za-z0-9._-]{1,80}", task_id):
        errors.append("task_id must match TASK- followed by 1-80 letters, digits, dot, underscore, or hyphen")

    allowlist_list = unique_ids(data.get("current_allowlist"), SOURCE_ID, "current_allowlist", errors)
    allowlist = set(allowlist_list)
    sources = data.get("sources")
    if not isinstance(sources, list):
        errors.append("sources must be an array")
        sources = []
    source_ids = set()
    source_statuses = {}
    source_records = {}
    media_intervals = {}
    for index, source in enumerate(sources, 1):
        p = f"source {index}"
        if not isinstance(source, dict):
            errors.append(p + " must be an object")
            continue
        source_fields = {"source_id", "source_type", "label", "current_status", "authorized_operations", "media", "external_processing"}
        check_fields(source, source_fields, source_fields, p, errors)
        sid = source.get("source_id")
        if not isinstance(sid, str) or not SOURCE_ID.fullmatch(sid):
            errors.append(p + " source_id must match SRC followed by at least 3 digits")
            sid = None
        elif sid in source_ids:
            errors.append(p + f" duplicate source_id {sid}")
        else:
            source_ids.add(sid)
        source_type = source.get("source_type")
        if source_type not in SOURCE_TYPES:
            errors.append(p + " invalid source_type")
        label = source.get("label")
        if not isinstance(label, str) or not label.strip():
            errors.append(p + " label must be non-empty text")
        state = source.get("current_status")
        if state not in SOURCE_STATES:
            errors.append(p + " invalid current_status")
        elif sid:
            source_statuses[sid] = state
        operations = source.get("authorized_operations")
        if not isinstance(operations, list) or any(not isinstance(op, str) or op not in OPERATIONS for op in operations):
            errors.append(p + " authorized_operations must be an array of supported operations")
        elif state == "allowlisted" and not operations:
            errors.append(p + " allowlisted sources require at least one authorized operation")
        media_allowed = []
        media = source.get("media")
        if source_type == "public_media":
            if not isinstance(media, dict):
                errors.append(p + " public_media requires a media object")
            else:
                media_fields = {"program", "episode", "authorized_intervals", "actual_extractions", "whole_file_persisted"}
                check_fields(media, media_fields, media_fields, p + ".media", errors)
                for key in ("program", "episode"):
                    if not isinstance(media.get(key), str) or not media[key].strip():
                        errors.append(p + f" media.{key} must be non-empty text")
                authorized = media.get("authorized_intervals")
                if not isinstance(authorized, list) or not authorized:
                    errors.append(p + " media.authorized_intervals must be a non-empty array")
                else:
                    for j, interval in enumerate(authorized, 1):
                        parsed = check_interval(interval, f"{p} media.authorized_intervals[{j}]", errors)
                        if parsed is not None:
                            media_allowed.append(parsed)
                extractions = media.get("actual_extractions")
                if not isinstance(extractions, list):
                    errors.append(p + " media.actual_extractions must be an array")
                else:
                    for j, extraction in enumerate(extractions, 1):
                        ep = f"{p} media.actual_extractions[{j}]"
                        if not isinstance(extraction, dict):
                            errors.append(ep + " must be an object")
                            continue
                        extraction_fields = {"start", "end", "range_request_status", "local_bytes_read", "remote_transfer_status"}
                        check_fields(extraction, extraction_fields, extraction_fields, ep, errors)
                        extracted = check_interval({"start": extraction.get("start"), "end": extraction.get("end")}, ep, errors)
                        if extracted is not None and not contained_in_any(extracted, media_allowed):
                            errors.append(ep + " falls outside the authorized interval")
                        if extraction.get("range_request_status") not in {"used", "not_used", "unknown"}:
                            errors.append(ep + " invalid range_request_status")
                        read_bytes = extraction.get("local_bytes_read")
                        if read_bytes is not None and (not isinstance(read_bytes, int) or isinstance(read_bytes, bool) or read_bytes < 0):
                            errors.append(ep + " local_bytes_read must be a non-negative integer or null")
                        if extraction.get("remote_transfer_status") not in {"known", "unknown", "not_measured"}:
                            errors.append(ep + " invalid remote_transfer_status")
                if not isinstance(media.get("whole_file_persisted"), bool):
                    errors.append(p + " media.whole_file_persisted must be boolean")
        elif media is not None:
            errors.append(p + " media must be null unless source_type is public_media")
        if sid:
            media_intervals[sid] = media_allowed
            source_records[sid] = source
        validate_external_processing(source.get("external_processing"), source_type, media_allowed, p + ".external_processing", errors)

    for sid in sorted(allowlist):
        if sid not in source_ids:
            errors.append(f"current_allowlist source {sid} is absent from sources")
        elif source_statuses.get(sid) != "allowlisted":
            errors.append(f"current_allowlist source {sid} is not marked allowlisted")
    for sid, state in source_statuses.items():
        if state == "allowlisted" and sid not in allowlist:
            errors.append(f"source {sid} is marked allowlisted but absent from current_allowlist")

    work_items = data.get("processing_log")
    if not isinstance(work_items, list):
        errors.append("processing_log must be an array")
        work_items = []
    work_by_id = {}
    for index, item in enumerate(work_items, 1):
        p = f"processing_log item {index}"
        if not isinstance(item, dict):
            errors.append(p + " must be an object")
            continue
        work_fields = {"work_item_id", "source_id", "work_type", "activity_status", "local_copy_status", "evidence_status", "alias", "updated_on"}
        check_fields(item, work_fields, work_fields, p, errors)
        wid = item.get("work_item_id")
        sid = item.get("source_id")
        if not isinstance(wid, str) or not WORK_ID.fullmatch(wid):
            errors.append(p + " work_item_id must match WK followed by at least 3 digits")
        elif wid in work_by_id:
            errors.append(p + f" duplicate work_item_id {wid}")
        else:
            work_by_id[wid] = item
        if not isinstance(sid, str) or not SOURCE_ID.fullmatch(sid) or sid not in source_ids:
            errors.append(p + " source_id must refer to a source in this manifest")
        if item.get("work_type") not in WORK_TYPES:
            errors.append(p + " invalid work_type")
        if item.get("activity_status") not in ACTIVITY_STATES:
            errors.append(p + " invalid activity_status")
        if item.get("local_copy_status") not in LOCAL_STATES:
            errors.append(p + " invalid local_copy_status")
        if item.get("evidence_status") not in EVIDENCE_STATES:
            errors.append(p + " invalid evidence_status")
        if item.get("alias") is not None and not isinstance(item.get("alias"), str):
            errors.append(p + " alias must be text or null")
        if not is_date(item.get("updated_on")):
            errors.append(p + " updated_on must be a real YYYY-MM-DD date")

    changes = data.get("scope_changes")
    if not isinstance(changes, list):
        errors.append("scope_changes must be an array")
        changes = []
    prior_new = None
    ever_removed = set()
    change_ids = set()
    for index, change in enumerate(changes, 1):
        p = f"scope change {index}"
        if not isinstance(change, dict):
            errors.append(p + " must be an object")
            continue
        change_fields = {"change_id", "changed_on", "change_type", "previous_allowlist", "new_allowlist", "inventory_complete", "affected_work_item_ids", "local_cleanup_status", "evidence_invalidation_status", "resume_status", "resume_allowlist", "unresolved_limits"}
        check_fields(change, change_fields, change_fields, p, errors)
        cid = change.get("change_id")
        if not isinstance(cid, str) or not CHANGE_ID.fullmatch(cid):
            errors.append(p + " change_id must match CHG followed by at least 3 digits")
        elif cid in change_ids:
            errors.append(p + f" duplicate change_id {cid}")
        else:
            change_ids.add(cid)
        if not is_date(change.get("changed_on")):
            errors.append(p + " changed_on must be a real YYYY-MM-DD date")
        ctype = change.get("change_type")
        if ctype not in {"narrowed", "revoked", "expanded", "restored"}:
            errors.append(p + " invalid change_type")
        previous = set(unique_ids(change.get("previous_allowlist"), SOURCE_ID, p + ".previous_allowlist", errors))
        new = set(unique_ids(change.get("new_allowlist"), SOURCE_ID, p + ".new_allowlist", errors))
        for changed_id in previous | new:
            if changed_id not in source_ids:
                errors.append(p + f" references source ID {changed_id} absent from sources")
        if prior_new is not None and previous != prior_new:
            errors.append(p + " previous_allowlist does not match the preceding change's new_allowlist")
        prior_new = new
        if ctype in {"narrowed", "revoked"} and not (previous - new):
            errors.append(p + " narrowed/revoked change must remove at least one source ID; use a new ID for a changed source boundary")
        if ctype == "narrowed" and not new.issubset(previous):
            errors.append(p + " narrowed change must not add source IDs")
        if ctype == "expanded" and not previous.issubset(new):
            errors.append(p + " expanded change must not remove a source ID")
        if ctype == "expanded" and not (new - previous):
            errors.append(p + " expanded change must add at least one source ID")
        if ctype == "restored" and not (new - previous):
            errors.append(p + " restored change must add a newly assigned source ID")
        if not isinstance(change.get("inventory_complete"), bool):
            errors.append(p + " inventory_complete must be boolean")
        affected = set(unique_ids(change.get("affected_work_item_ids"), WORK_ID, p + ".affected_work_item_ids", errors))
        cleanup = change.get("local_cleanup_status")
        if cleanup not in {"complete", "partial", "not_applicable", "pending"}:
            errors.append(p + " invalid local_cleanup_status")
        invalidation = change.get("evidence_invalidation_status")
        if invalidation not in {"complete", "pending"}:
            errors.append(p + " invalid evidence_invalidation_status")
        resume = change.get("resume_status")
        resume_allowlist = change.get("resume_allowlist")
        if resume not in {"paused", "resumed"}:
            errors.append(p + " invalid resume_status")
        elif resume == "paused" and resume_allowlist is not None:
            errors.append(p + " paused work must set resume_allowlist to null")
        elif resume == "resumed":
            resumed_ids = set(unique_ids(resume_allowlist, SOURCE_ID, p + ".resume_allowlist", errors))
            if resumed_ids != new:
                errors.append(p + " resumed work must use exactly this change's new_allowlist")
        limits = change.get("unresolved_limits")
        if not isinstance(limits, list) or any(not isinstance(x, str) for x in limits):
            errors.append(p + " unresolved_limits must be a string array")
            limits = []

        removed = previous - new
        reused = new & ever_removed
        if reused:
            errors.append(p + " reuses a source ID after its earlier removal; assign a new source_id for any renewed/changed scope")
        if removed:
            if change.get("inventory_complete") is not True:
                errors.append(p + " removed sources require a completed inventory before resuming")
            if cleanup in {"pending", None}:
                errors.append(p + " removed sources require a completed/limited local cleanup record")
            if invalidation != "complete":
                errors.append(p + " removed sources must have old evidence marked invalid before current checks pass")
            expected_work = {wid for wid, item in work_by_id.items() if item.get("source_id") in removed}
            if affected != expected_work:
                errors.append(p + " affected_work_item_ids must inventory every logged work item for removed sources")
            unresolved_copy = False
            for wid in expected_work:
                item = work_by_id[wid]
                if item.get("activity_status") in {"planned", "in_progress", "unknown"}:
                    errors.append(p + f" work item {wid} is not recorded as paused/cancelled/completed")
                if item.get("local_copy_status") in {"present", "retained_authorized"}:
                    errors.append(p + f" work item {wid} retains a local copy after its source left the allowlist")
                if item.get("local_copy_status") in {"not_controllable", "unknown"}:
                    unresolved_copy = True
                if resume == "resumed" and item.get("local_copy_status") == "unknown":
                    errors.append(p + f" cannot resume while work item {wid} local-copy status is unknown")
                if item.get("evidence_status") == "current":
                    errors.append(p + f" work item {wid} still treats withdrawn-source evidence as current")
            if cleanup == "complete" and unresolved_copy:
                errors.append(p + " cleanup cannot be complete while a local copy is unknown or not controllable")
            if cleanup == "not_applicable" and any(work_by_id[wid].get("local_copy_status") not in {"not_applicable", "deleted"} for wid in expected_work):
                errors.append(p + " not_applicable cleanup conflicts with work items that may have local copies")
            if cleanup == "partial" and not limits:
                errors.append(p + " partial cleanup requires unresolved_limits")
            unresolved_external = False
            for sid in removed:
                source = source_records.get(sid, {})
                external = source.get("external_processing", {}) if isinstance(source, dict) else {}
                submissions = external.get("actual_submissions", []) if isinstance(external, dict) else []
                if isinstance(submissions, list):
                    for submission in submissions:
                        if not isinstance(submission, dict):
                            continue
                        if submission.get("status") == "unknown" or (
                            submission.get("status") == "submitted" and
                            submission.get("retention_status") in {"unknown", "not_reported"}
                        ):
                            unresolved_external = True
            uncontrolled_output = any(
                work_by_id[wid].get("evidence_status") == "historical_output_uncontrolled"
                for wid in expected_work
            )
            if (unresolved_external or uncontrolled_output) and not limits:
                errors.append(p + " unknown external retention or uncontrolled historical output must be stated in unresolved_limits")
            if resume == "resumed" and (change.get("inventory_complete") is not True or cleanup == "pending" or invalidation != "complete"):
                errors.append(p + " cannot resume until inventory, cleanup record, and evidence invalidation are complete")
            ever_removed.update(removed)
        if index == len(changes) and new != allowlist:
            errors.append(p + " latest scope change new_allowlist must equal manifest current_allowlist")

    for wid, item in work_by_id.items():
        sid = item.get("source_id")
        if sid not in allowlist and sid not in ever_removed:
            errors.append(f"processing_log item {wid} refers to a source outside current_allowlist without a recorded scope-change history")

    if changes:
        # A manifest with a change log must keep the recorded chain and current allowlist aligned.
        last = changes[-1]
        if isinstance(last, dict):
            final_ids = set(last.get("new_allowlist", [])) if isinstance(last.get("new_allowlist"), list) else set()
            if final_ids != allowlist:
                errors.append("latest scope change must match current_allowlist")
    return errors, allowlist


def validate_claim_links(claims_path, current_allowlist):
    errors = []
    try:
        lines = Path(claims_path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        return [f"claims: cannot read UTF-8 JSONL ({type(exc).__name__})"]
    count = 0
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        count += 1
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"claims line {lineno}: invalid JSON")
            continue
        prefix = f"claims line {lineno}"
        if not isinstance(row, dict) or not isinstance(row.get("sources"), list) or not row["sources"]:
            errors.append(prefix + ": sources must be a non-empty array for task-scope checking")
            continue
        for index, source in enumerate(row["sources"], 1):
            p = f"{prefix} source {index}"
            if not isinstance(source, dict):
                errors.append(p + " must be an object")
                continue
            sid = source.get("task_source_id")
            if not isinstance(sid, str) or not SOURCE_ID.fullmatch(sid):
                errors.append(p + " requires task_source_id matching SRC followed by at least 3 digits")
            elif sid not in current_allowlist:
                errors.append(p + f" task_source_id {sid} is revoked or absent from the current allowlist")
    if count == 0:
        errors.append("claims ledger is empty")
    return errors


def load_manifest(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")), None
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return None, f"cannot read valid UTF-8 task-input-scope JSON ({type(exc).__name__})"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="Task-local task-input-scope.json")
    parser.add_argument("--claims", help="Optional claims.jsonl to require current task_source_id links")
    args = parser.parse_args(argv)
    data, load_error = load_manifest(args.manifest)
    errors = [load_error] if load_error else []
    allowlist = set()
    if data is not None:
        more, allowlist = validate_manifest(data)
        errors.extend(more)
        if args.claims:
            errors.extend(validate_claim_links(args.claims, allowlist))
    if errors:
        print("✗ Task-input scope invalid:")
        for error in errors:
            print("  - " + error)
        print("Note: these checks inspect only supplied records; they do not prove authorization, stop network/provider work, or verify actual receipt, retention, or deletion by third parties.")
        return 1
    print("✓ Task-input scope structure and recorded cross-references are internally consistent.")
    print("Note: this does not prove authorization, stop network/provider work, or verify actual receipt, retention, or deletion by third parties.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
