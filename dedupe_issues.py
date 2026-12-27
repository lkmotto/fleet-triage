#!/usr/bin/env python3
"""dedupe_issues.py - close duplicate auto-filed issues in lkmotto/fleet-triage.

Groups open issues by exact title, keeps the newest (highest number),
closes the rest as "not planned" with a pointer comment to the keeper.
Reusable weekly: .github/workflows/dedupe.yml runs it.

Usage:
  python dedupe_issues.py --dry-run          # preview only
  python dedupe_issues.py                     # close duplicates
  python dedupe_issues.py --repo owner/name   # other repo
"""
import argparse
import json
import subprocess
import sys
import time


def gh(args):
    r = subprocess.run(["gh"] + args, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError("gh failed: " + r.stderr.strip()[:300])
    return r.stdout


def open_issues(repo):
    out = gh(["issue", "list", "--repo", repo, "--state", "open",
              "--limit", "500", "--json", "number,title,createdAt"])
    return json.loads(out)


def main():
    ap = argparse.ArgumentParser(description="Close duplicate open issues, keep newest per title")
    ap.add_argument("--repo", default="lkmotto/fleet-triage")
    ap.add_argument("--dry-run", action="store_true", help="Preview only, close nothing")
    args = ap.parse_args()

    issues = open_issues(args.repo)
    groups = {}
    for i in issues:
        groups.setdefault(i["title"], []).append(i)

    dup_groups = {t: v for t, v in groups.items() if len(v) > 1}
    total_dupes = sum(len(v) - 1 for v in dup_groups.values())
    print(str(len(issues)) + " open issues, " + str(len(dup_groups)) + " duplicate groups, " + str(total_dupes) + " duplicates.")
    if not dup_groups:
        return 0

    closed = 0
    for title, items in sorted(dup_groups.items(), key=lambda kv: -len(kv[1])):
        items_sorted = sorted(items, key=lambda x: x["number"])
        keeper = items_sorted[-1]
        dupes = items_sorted[:-1]
        print("\nKEEP #" + str(keeper["number"]) + " (" + title[:70] + ") - closing " + str(len(dupes)) + ": " + str([d["number"] for d in dupes]))
        for dup in dupes:
            comment = ("Duplicate of #" + str(keeper["number"]) + " (same auto-filed signal: `" + title + "`). "
                       "Closing to keep one canonical issue per signal. "
                       "Existing issue body/history preserved on #" + str(keeper["number"]) + ".")
            if args.dry_run:
                print("  [dry-run] would close #" + str(dup["number"]))
                continue
            gh(["issue", "close", str(dup["number"]), "--repo", args.repo,
                "--reason", "not planned", "--comment", comment])
            closed += 1
            print("  closed #" + str(dup["number"]))
            time.sleep(0.5)

    prefix = "[dry-run] " if args.dry_run else ""
    print("\n" + prefix + "Closed " + str(closed) + " duplicates; kept " + str(len(dup_groups)) + " canonical issues.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
