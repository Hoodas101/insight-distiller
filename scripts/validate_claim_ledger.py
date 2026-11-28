#!/usr/bin/env python3
"""Validate claim-ledger JSONL structure; never performs network or truth verification."""
import argparse
import sys

from insight_core.checks import print_failures
from insight_core.claim_ledger import validate_ledger

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ledger", help="Path to references/claims.jsonl")
    ap.add_argument("--scopes", help="Optional task-local source-scope.json for scope_id cross-checks")
    ap.add_argument("--task-scope", help="Optional task-input-scope.json; requires every source to link to a currently allowlisted task_source_id")
    ap.add_argument("--require-provenance", action="store_true",
                    help="Require source_family_id, source_lineage, and current_run_check for each source; also checks independent cross-source family count")
    args = ap.parse_args(argv)
    errors = validate_ledger(args.ledger, args.scopes, args.task_scope, args.require_provenance)
    if errors:
        return print_failures(
            "✗ Claim ledger structure invalid:", errors,
            "Note: structure validation does not verify authorization, source availability, "
            "independence, truth, or claim support.",
        )
    print("✓ Claim ledger structure valid. Sources, permissions, and claims still require human verification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
