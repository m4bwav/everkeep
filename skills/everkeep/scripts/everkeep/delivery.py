"""Delivery numbers per repo (Accelerate, ch. 2 and 4): PR lead time, how long the default branch has been red,
release age and unreleased commits, the fix-release share, flaky checks and stale branches. Report only: numbers
for one repo at a time, never a ranking and never the book's survey thresholds. Pure functions over the raw facts
a provider's delivery() returns, so the tests need no host."""

from __future__ import annotations

import re
from statistics import median

from .util import day, parse_time

RED = ("failure", "timed_out", "startup_failure")
# Runs that a pull request, an issue or a comment started say nothing about the default branch, even when a fork's branch has its name.
VISITOR = ("pull_request", "issue", "discussion")
BOT_PREFIXES = ("dependabot/", "renovate/", "snyk-", "pre-commit-ci")


def _days(a, b) -> float:
    return (b - a).total_seconds() / 86400


def _minor(tag: str):
    m = re.match(r"^\D*(\d+)\.(\d+)\.\d+$", tag or "")
    return m.groups() if m else None


def _by_file(runs: list[dict]) -> list[dict]:
    """The runs with one label per workflow file. The file decides what belongs together: a workflow may name each run
    ("Release 2026.11.28"), and two files may share a name. In both cases the file's name is the label."""
    files = [(r.get("path") or "").split("@")[0] for r in runs]
    names, homes = {}, {}
    for f, r in zip(files, runs):
        names.setdefault(f, set()).add(r.get("workflow"))
        homes.setdefault(r.get("workflow"), set()).add(f)
    return [{**r, "workflow": f.rsplit("/", 1)[-1] if f and (len(names[f]) > 1 or len(homes[r.get("workflow")]) > 1)
             else r.get("workflow") or "unnamed workflow"} for f, r in zip(files, runs)]


def _branch_runs(raw: dict) -> list[dict]:
    """Runs that tell whether the default branch is red, oldest first: passed or failed (a cancelled run settles nothing),
    not by a visitor, not Dependabot's own update jobs (each has a name of its own, so a failed one never turns green),
    and not of a workflow that was removed or switched off."""
    live = raw.get("workflows")
    return _by_file(sorted((r for r in raw.get("branch_runs", raw.get("runs", []))
                            if r.get("branch") == raw.get("default_branch") and r.get("conclusion") in (*RED, "success")
                            and not (r.get("event") or "").startswith(VISITOR)
                            and not (r.get("path") or "").startswith("dynamic/dependabot/")
                            and (live is None or not r.get("path") or r["path"].split("@")[0] in live)),
                           key=lambda r: r["created"]))


def red_spans(runs: list[dict]) -> list[tuple]:
    """(start, end or None, workflows) for each time the branch was red: from a workflow's first failure to its next
    pass, times of several workflows that overlap taken as one. None: still red."""
    first, spans = {}, []
    for r in runs:
        if r["conclusion"] in RED:
            first.setdefault(r["workflow"], r["created"])
        elif r["workflow"] in first:
            spans.append((first.pop(r["workflow"]), r["created"], r["workflow"]))
    spans += [(t, None, wf) for wf, t in first.items()]
    out: list = []
    for a, b, wf in sorted(spans, key=lambda s: s[0]):
        if out and (out[-1][1] is None or a <= out[-1][1]):
            end = out[-1][1]
            out[-1] = (out[-1][0], None if b is None or end is None else max(b, end), out[-1][2] | {wf})
        else:
            out.append((a, b, {wf}))
    return out


def compute(raw: dict, today, stale_days: int = 90, fix_days: int = 3) -> dict:
    out: dict = {}
    lead = [_days(parse_time(c), parse_time(m)) for c, m in raw.get("merged_prs", []) if c and m]
    out["pr_median_hours"] = round(median(lead) * 24, 2) if lead else None
    out["pr_count"] = len(lead)
    main = _branch_runs(raw)
    # Red now: the newest settled run of a workflow failed; since = the first failure of its unbroken streak.
    streaks = {}
    for r in main:
        if r["conclusion"] in RED:
            streaks.setdefault(r["workflow"], r["created"])
        else:
            streaks.pop(r["workflow"], None)
    out["red_since"] = day(parse_time(min(streaks.values()))) if streaks else None
    out["red_workflows"] = sorted(streaks)
    # And how long it took to get green again, in the runs that were read.
    over = [(_days(parse_time(a), parse_time(b)) * 24, a, sorted(w)) for a, b, w in red_spans(main) if b]
    if over:
        out["red_before"] = {"times": len(over), "since": day(parse_time(main[0]["created"])),
                             "median_hours": round(median(x[0] for x in over), 2), "longest_hours": round(max(over)[0], 2),
                             "longest_from": day(parse_time(max(over)[1])), "longest_workflows": max(over)[2]}
    # Flaky: a check that failed and then passed on the same commit (a re-run attempt that passed, or two runs). Two files
    # with one name are two checks.
    seen: dict = {}
    for r in raw.get("runs", []):
        got = seen.setdefault((r.get("workflow") or "unnamed workflow", (r.get("path") or "").split("@")[0], r["sha"]), set())
        got.add({"success": "pass", "failure": "fail"}.get(r.get("conclusion"), ""))
        if r.get("attempt", 1) > 1 and r.get("conclusion") == "success":
            got.add("fail")
    out["flaky"] = sorted({wf for (wf, _, _), s in seen.items() if {"pass", "fail"} <= s})
    rel = sorted((parse_time(t), tag) for tag, t in raw.get("releases", []) if t)
    if rel:
        out["release_age_days"] = int(_days(rel[-1][0], today))
        out["last_release"] = rel[-1][1]
        # A fix release: the next release is a patch bump of the same major.minor, out within fix_days.
        quick = sum(1 for (a, x), (b, y) in zip(rel, rel[1:])
                    if _days(a, b) <= fix_days and _minor(x) and _minor(x) == _minor(y))
        out["fix_release_share"] = f"{quick}/{len(rel) - 1}" if len(rel) > 1 else None
    out["unreleased_commits"] = raw.get("unreleased_commits")
    heads = set(raw.get("open_pr_heads", []))
    out["stale_branches"] = sorted(n for n, t in raw.get("branches", [])
                                   if n not in heads and not n.startswith(BOT_PREFIXES) and t
                                   and _days(parse_time(t), today) > stale_days)
    return out


def _took(hours: float) -> str:
    return f"{round(hours / 24, 1)} d" if hours >= 24 else f"{hours} h" if hours >= 1 else f"{round(hours * 60)} min"


def line(d: dict) -> str:
    parts = []
    if d.get("pr_median_hours") is not None:
        parts.append(f"PR open to merge median {_took(d['pr_median_hours'])} ({d['pr_count']} PRs)")
    if d.get("last_release"):
        parts.append(f"last release {d['last_release']} {d['release_age_days']} d ago"
                     + (f", {d['unreleased_commits']} commits since" if d.get("unreleased_commits") is not None else ""))
    if d.get("fix_release_share"):
        parts.append(f"releases followed by a patch release within days: {d['fix_release_share']}")
    if d.get("red_since"):
        parts.append(f"default branch red since {d['red_since']} ({', '.join(d['red_workflows'][:3])})")
    b = d.get("red_before")
    if b and b["times"] > 1:
        parts.append(f"red {b['times']} times before, since {b['since']}: green again after {_took(b['median_hours'])} (median), "
                     f"{_took(b['longest_hours'])} at longest (from {b['longest_from']}, {', '.join(b['longest_workflows'][:3])})")
    elif b:
        parts.append(f"red once before, from {b['longest_from']}, for {_took(b['longest_hours'])} ({', '.join(b['longest_workflows'][:3])})")
    if d.get("flaky"):
        parts.append("flaky: " + ", ".join(d["flaky"][:4]))
    return "; ".join(parts) or "no merged PRs, releases or runs seen"
