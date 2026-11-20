#!/usr/bin/env python3
"""Validate and search Insight Distiller heuristic/case locator indexes.

This tool performs literal metadata lookup only. A hit is a candidate, not a relevance,
truth, authorization, or transferability judgment.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

INDEX_FILES = {
    "heuristic": "heuristic-index.jsonl",
    "case": "case-index.jsonl",
}
ID_PATTERNS = {
    "heuristic": re.compile(r"^M\d{1,4}$"),
    "case": re.compile(r"^C\d{1,4}$"),
}
ARRAY_FIELDS = {
    "question_shapes", "object_types", "role_tags", "situation_tags", "boundary_tags",
    "case_refs", "evidence_refs", "heuristic_refs", "search_terms",
}
TEXT_FIELDS = {"label", "object_type", "decision_point", "outcome_tag", "status", "time_scope"}


def _strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)


def _read_jsonl(path: Path, kind: str) -> tuple[list[dict[str, Any]], list[str]]:
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    seen: set[str] = set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        return [], [f"{path.name}: cannot read UTF-8 file ({error})"]
    for line_no, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            errors.append(f"{path.name}:{line_no}: invalid JSON ({error.msg})")
            continue
        if not isinstance(row, dict):
            errors.append(f"{path.name}:{line_no}: each row must be a JSON object")
            continue
        identifier = row.get("id")
        if not isinstance(identifier, str) or not ID_PATTERNS[kind].fullmatch(identifier):
            errors.append(f"{path.name}:{line_no}: id must match {ID_PATTERNS[kind].pattern}")
        elif identifier in seen:
            errors.append(f"{path.name}:{line_no}: duplicate id {identifier}")
        else:
            seen.add(identifier)
        for field in ("label", "search_terms"):
            value = row.get(field)
            if field == "label":
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{path.name}:{line_no}: required field '{field}' must be non-empty text")
            elif not _strings(value) or not value:
                errors.append(f"{path.name}:{line_no}: required field '{field}' must be a non-empty string array")
        for field in ARRAY_FIELDS - {"search_terms"}:
            if field in row and not _strings(row[field]):
                errors.append(f"{path.name}:{line_no}: '{field}' must be an array of non-empty strings")
        for field in TEXT_FIELDS - {"label"}:
            if field in row and not isinstance(row[field], str):
                errors.append(f"{path.name}:{line_no}: '{field}' must be text")
        rows.append(row)
    return rows, errors


def _read_claim_ids(root: Path) -> tuple[set[str], list[str]]:
    path = root / "references" / "claims.jsonl"
    if path.is_symlink():
        return set(), ["claims.jsonl: must be a regular file, not a link"]
    if not path.exists():
        return set(), []
    if not path.is_file():
        return set(), ["claims.jsonl: must be a regular file, not a link"]
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        return set(), [f"claims.jsonl: cannot read UTF-8 file ({error})"]
    ids: set[str] = set()
    errors: list[str] = []
    for line_no, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            errors.append(f"claims.jsonl:{line_no}: invalid JSON ({error.msg})")
            continue
        if isinstance(row, dict) and isinstance(row.get("claim_id"), str):
            ids.add(row["claim_id"])
    return ids, errors


def _headings(root: Path, kind: str) -> set[str]:
    files = [root / "SKILL.md"]
    refs = root / "references"
    files += ([refs / "methods.md", refs / "core.md", refs / "judgment.md"]
              if kind == "heuristic" else [refs / "casebook.md"])
    prefix = "M" if kind == "heuristic" else "C"
    pattern = re.compile(r"(?m)^#{2,4}\s*\b(" + prefix + r"\d{1,4})\b")
    found: set[str] = set()
    for path in files:
        if path.is_file() and not path.is_symlink():
            try:
                found.update(pattern.findall(path.read_text(encoding="utf-8")))
            except (OSError, UnicodeError):
                continue
    return found


def load_indices(root: Path) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    if root.is_symlink() or not root.is_dir():
        return {}, ["distilled-skill path must be a real directory"]
    refs = root / "references"
    if refs.is_symlink():
        return {}, ["references must not be a symbolic link"]
    all_rows: dict[str, list[dict[str, Any]]] = {"heuristic": [], "case": []}
    errors: list[str] = []
    present = 0
    for kind, filename in INDEX_FILES.items():
        path = refs / filename
        if path.is_symlink():
            present += 1
            errors.append(f"{filename}: index must be a regular file, not a link")
            continue
        if not path.exists():
            continue
        present += 1
        if not path.is_file():
            errors.append(f"{filename}: index must be a regular file, not a link")
            continue
        rows, found_errors = _read_jsonl(path, kind)
        all_rows[kind] = rows
        errors.extend(found_errors)
    if present == 0:
        errors.append("no heuristic-index.jsonl or case-index.jsonl found")
        return all_rows, errors

    heuristic_ids = {row.get("id") for row in all_rows["heuristic"] if isinstance(row.get("id"), str)}
    case_ids = {row.get("id") for row in all_rows["case"] if isinstance(row.get("id"), str)}
    known_m = _headings(root, "heuristic")
    known_c = _headings(root, "case")
    claim_ids, claim_errors = _read_claim_ids(root)
    errors.extend(claim_errors)

    for kind, rows in all_rows.items():
        for line_no, row in enumerate(rows, 1):
            identifier = row.get("id", f"row {line_no}")
            if kind == "heuristic" and identifier not in known_m:
                errors.append(f"{INDEX_FILES[kind]}:{line_no}: {identifier} is not defined in methods/core/judgment or SKILL.md")
            if kind == "case" and identifier not in known_c:
                errors.append(f"{INDEX_FILES[kind]}:{line_no}: {identifier} is not defined in casebook.md or SKILL.md")
            references = row.get("case_refs", []) if kind == "heuristic" else row.get("heuristic_refs", [])
            target_ids = case_ids | known_c if kind == "heuristic" else heuristic_ids | known_m
            for reference in references if isinstance(references, list) else []:
                if reference not in target_ids:
                    errors.append(f"{INDEX_FILES[kind]}:{line_no}: dangling related id {reference}")
            for reference in row.get("evidence_refs", []) if isinstance(row.get("evidence_refs", []), list) else []:
                if not claim_ids:
                    errors.append(f"{INDEX_FILES[kind]}:{line_no}: evidence_refs require references/claims.jsonl")
                    break
                if reference not in claim_ids:
                    errors.append(f"{INDEX_FILES[kind]}:{line_no}: dangling evidence id {reference}")
    return all_rows, errors


def _values(row: dict[str, Any]) -> list[tuple[str, str]]:
    fields = ["label", "search_terms", "question_shapes", "object_types", "object_type",
              "role_tags", "situation_tags", "decision_point", "outcome_tag", "boundary_tags", "time_scope"]
    result: list[tuple[str, str]] = []
    for field in fields:
        value = row.get(field)
        if isinstance(value, str):
            result.append((field, value.casefold()))
        elif isinstance(value, list):
            result.extend((field, item.casefold()) for item in value if isinstance(item, str))
    return result


def _matches_term(term: str, value: str) -> bool:
    if re.fullmatch(r"[a-z0-9_-]+", term):
        return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", value) is not None
    return term in value


def search(rows: dict[str, list[dict[str, Any]]], query: str, kind: str = "all",
           object_type: str | None = None, role: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    query = query.casefold().strip()
    terms = [term for term in re.split(r"\s+", query) if term]
    kinds = [kind] if kind != "all" else ["heuristic", "case"]
    matches: list[dict[str, Any]] = []
    for row_kind in kinds:
        for row in rows.get(row_kind, []):
            row_object = row.get("object_type", row.get("object_types", []))
            row_objects = [row_object] if isinstance(row_object, str) else row_object
            if object_type and not any(object_type.casefold() in str(value).casefold() for value in row_objects):
                continue
            roles = row.get("role_tags", [])
            if role and not any(role.casefold() in str(value).casefold() for value in roles):
                continue
            fields = _values(row)
            hit_fields = sorted({field for field, value in fields
                                 if any(_matches_term(term, value) for term in terms)})
            if hit_fields:
                matches.append({
                    "kind": row_kind,
                    "id": row.get("id"),
                    "label": row.get("label"),
                    "matched_fields": hit_fields,
                    "object_type": row.get("object_type", row.get("object_types", [])),
                    "role_tags": row.get("role_tags", []),
                    "boundary_tags": row.get("boundary_tags", []),
                    "status": row.get("status", "not-recorded"),
                    "case_refs": row.get("case_refs", []),
                    "heuristic_refs": row.get("heuristic_refs", []),
                    "evidence_refs": row.get("evidence_refs", []),
                })
    return sorted(matches, key=lambda item: (item["kind"], str(item["id"])))[:limit]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate/search literal Distiller indexes; hits are candidates only.")
    parser.add_argument("distilled_skill", type=Path, help="Generated runtime Skill directory")
    parser.add_argument("query", nargs="?", help="Literal term or phrases; separate alternative terms with spaces")
    parser.add_argument("--kind", choices=("all", "heuristic", "case"), default="all")
    parser.add_argument("--object-type", help="Keep rows whose object_type(s) contain this value")
    parser.add_argument("--role", help="Keep rows whose role_tags contain this value")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--validate-only", action="store_true", help="Validate indexes and cross-references without searching")
    args = parser.parse_args(argv)

    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if not args.validate_only and not args.query:
        parser.error("query is required unless --validate-only is used")

    rows, errors = load_indices(args.distilled_skill.expanduser())
    if errors:
        print("索引校验失败：", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 2

    if args.validate_only:
        print(json.dumps({"status": "valid", "heuristics": len(rows["heuristic"]), "cases": len(rows["case"]),
                          "note": "结构与编号关联有效；不证明来源真实性、授权、语义或迁移质量。"}, ensure_ascii=False, indent=2))
        return 0

    matches = search(rows, args.query, args.kind, args.object_type, args.role, args.limit)
    print(json.dumps({"matches": matches,
                      "notice": "字面检索候选，不代表相关性、证据有效性或当前情境适用；请回查正文、来源与边界。"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
