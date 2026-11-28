#!/usr/bin/env python3
"""Validate a task-local source allowlist and recorded execution metadata.

This checks only the supplied records and their internal consistency. It cannot
verify that authorization is genuine, stop/cancel network or provider work, or
prove what a third party actually received, retained, or deleted.
"""
import argparse
import sys

from insight_core.checks import print_failures
from insight_core.task_scope import load_manifest, validate_claim_links, validate_manifest

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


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
        return print_failures(
            "✗ Task-input scope invalid:", errors,
            "Note: these checks inspect only supplied records; they do not prove authorization, "
            "stop network/provider work, or verify actual receipt, retention, or deletion by third parties.",
        )
    print("✓ Task-input scope structure and recorded cross-references are internally consistent.")
    print("Note: this does not prove authorization, stop network/provider work, or verify actual receipt, "
          "retention, or deletion by third parties.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
