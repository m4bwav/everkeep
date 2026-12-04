"""Was a failing check caused by this PR? Compare each failed check on the PR head with the same check on the base
commit the PR was opened against, and with earlier attempts on the same head.

harvestwright: ac-diagnose-ci-gate https://github.com/github/awesome-copilot/tree/main/skills/diagnose-ci-gate tier A 2026-12-03

Origins, per failed check:
- flaky: an earlier or later attempt of the same check passed on the same head SHA (retry is justified).
- on-base: the same check fails on the base commit too (pre-existing; fix the base branch, not the PR branch).
- new: the same check passes on the base commit (this change broke it; fix the PR branch).
- no-base: the check did not run on the base commit (pull_request-only job), so nothing to compare; read the diff.
Written fresh from the harvest notes (the source is MIT)."""

from __future__ import annotations

ORIGINS = ("flaky", "on-base", "new", "no-base")


def origins(head: list[dict], base: list[dict], attempts: list[dict] | None = None) -> list[dict]:
    """head, base, attempts: check dicts with name and state (passed, failed, pending, not_run). Returns one row per
    failed head check: {name, origin, base_state}."""
    base_by = {c["name"]: c["state"] for c in base}
    passed_once = {c["name"] for c in attempts or [] if c["state"] == "passed"}
    rows = []
    for c in head:
        if c["state"] != "failed":
            continue
        b = base_by.get(c["name"])
        if c["name"] in passed_once:
            o = "flaky"
        elif b == "failed":
            o = "on-base"
        elif b == "passed":
            o = "new"
        else:
            o = "no-base"
        rows.append({"name": c["name"], "origin": o, "base_state": b})
    return rows


def verdict(rows: list[dict]) -> str:
    """One word for the PR: the action the rows point to. Any new failure wins (it is this change's to fix); all
    pre-existing means fix the base; all flaky means re-run; otherwise unknown."""
    kinds = {r["origin"] for r in rows}
    if not rows:
        return "none"
    if "new" in kinds:
        return "fix-pr"
    if kinds == {"on-base"} or kinds == {"on-base", "flaky"}:
        return "fix-base"
    if kinds == {"flaky"}:
        return "rerun"
    return "read-diff"


def reasons(rows: list[dict], base_sha: str) -> list[str]:
    out = []
    for o, text in (("on-base", "also fails on the base commit {}: pre-existing, fix the base branch first"),
                    ("flaky", "passed on another attempt at the same head: flaky, a re-run is justified"),
                    ("no-base", "did not run on the base commit {}: no comparison, read the diff")):
        names = [r["name"] for r in rows if r["origin"] == o]
        if names:
            out.append(", ".join(names[:5]) + " " + text.format(base_sha[:12]))
    return out
