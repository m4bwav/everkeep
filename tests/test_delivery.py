"""Delivery numbers: lead time, red-since, release age, quick follow-up releases, flaky checks and stale branches,
computed from invented raw facts."""

import unittest
from unittest import mock

from everkeep import delivery as D
from everkeep.providers.base import RepoId
from everkeep.providers.github import GitHubProvider
from everkeep.util import EverkeepError, parse_time

TODAY = parse_time("2026-11-13T00:00:00Z")


def run(wf, sha, concl, created, branch="main", attempt=1):
    return {"workflow": wf, "sha": sha, "branch": branch, "conclusion": concl, "created": created, "attempt": attempt}


class Delivery(unittest.TestCase):
    def test_numbers(self):
        raw = {
            "default_branch": "main",
            "merged_prs": [("2026-11-01T00:00:00Z", "2026-11-02T00:00:00Z"), ("2026-11-01T00:00:00Z", "2026-11-05T00:00:00Z"),
                           ("2026-11-01T00:00:00Z", "2026-11-01T12:00:00Z")],
            "runs": [run("ci", "c3", "failure", "2026-11-12T00:00:00Z"), run("ci", "c2", "failure", "2026-11-10T00:00:00Z"),
                     run("ci", "c1", "success", "2026-11-08T00:00:00Z"), run("lint", "c3", "success", "2026-11-12T00:00:00Z"),
                     run("test", "x9", "success", "2026-11-01T00:00:00Z", "feature", attempt=2),
                     run("docs", "d1", "failure", "2026-10-01T00:00:00Z", "feature"),
                     run("docs", "d1", "success", "2026-10-02T00:00:00Z", "feature")],
            "releases": [("v1.0.0", "2026-09-01T00:00:00Z"), ("v1.0.1", "2026-09-02T00:00:00Z"), ("v1.1.0", "2026-10-14T00:00:00Z"), ("v1.2.0", "2026-10-14T01:00:00Z")],
            "unreleased_commits": 7,
            "branches": [("old-idea", "2026-01-01T00:00:00Z"), ("fresh", "2026-11-10T00:00:00Z"),
                         ("dependabot/npm/x-1", "2026-01-01T00:00:00Z"), ("has-pr", "2026-01-01T00:00:00Z")],
            "open_pr_heads": ["has-pr"],
        }
        d = D.compute(raw, TODAY)
        self.assertEqual(d["pr_median_hours"], 24.0)
        self.assertEqual(d["red_since"], "2026-11-10")
        self.assertEqual(d["red_workflows"], ["ci"])
        self.assertEqual(d["flaky"], ["docs", "test"])
        self.assertEqual((d["last_release"], d["release_age_days"], d["fix_release_share"]), ("v1.2.0", 29, "1/3"))
        self.assertEqual(d["stale_branches"], ["old-idea"])
        line = D.line(d)
        self.assertIn("red since 2026-11-10", line)
        self.assertIn("7 commits since", line)

    def test_only_the_branch_itself_makes_it_red(self):
        """Of 36 public repositories called red, 13 were not: a failed update job of Dependabot (a name of its own, never
        green again) or a pull request from a fork's main. 5 red ones had been missed behind the runs of other branches."""
        def red(extra, **raw):
            return D.compute({"default_branch": "main", "runs": [run("ci", "a", "success", "2026-11-09T00:00:00Z")] + extra, **raw}, TODAY)["red_since"]
        bad = run("npm in /. for katex - Update #16", "b", "failure", "2026-11-10T00:00:00Z")
        self.assertEqual(red([bad]), "2026-11-10")
        self.assertIsNone(red([{**bad, "path": "dynamic/dependabot/dependabot-updates", "event": "dynamic"}]))
        self.assertEqual(red([{**bad, "path": "dynamic/github-code-scanning/codeql", "event": "dynamic"}]), "2026-11-10")
        for event in ("pull_request", "pull_request_target", "issue_comment", "issues", "discussion"):
            self.assertIsNone(red([{**bad, "event": event}]), event)
        for event in ("push", "schedule", "workflow_dispatch", "workflow_run", None):
            self.assertEqual(red([{**bad, "event": event}]), "2026-11-10", event)
        gone = {**bad, "path": ".github/workflows/old.yml", "event": "push"}
        self.assertIsNone(red([gone], workflows=[".github/workflows/ci.yml"]))
        self.assertEqual(red([gone], workflows=[".github/workflows/old.yml"]), "2026-11-10")
        self.assertIsNone(red([gone], workflows=[]))  # every workflow is switched off
        self.assertEqual(red([gone]), "2026-11-10")   # the list could not be read
        self.assertEqual(red([], branch_runs=[bad]), "2026-11-10")
        self.assertIsNone(red([bad], branch_runs=[]))

    def test_a_workflow_that_names_its_runs_is_one_workflow(self):
        runs = [{**run(f"Release {n}", str(n), c, f"2026-11-0{n}T00:00:00Z"), "path": ".github/workflows/release.yml@main"} for n, c in ((1, "failure"), (2, "success"))]
        self.assertIsNone(D.compute({"default_branch": "main", "runs": runs}, TODAY)["red_since"])
        self.assertEqual(D.compute({"default_branch": "main", "runs": runs[:1]}, TODAY)["red_workflows"], ["Release 1"])
        runs.append({**runs[0], "workflow": "Release 3", "created": "2026-11-03T00:00:00Z"})
        self.assertEqual(D.compute({"default_branch": "main", "runs": runs}, TODAY)["red_workflows"], ["release.yml"])

    def test_a_cancelled_run_settles_nothing(self):
        d = D.compute({"default_branch": "main", "runs": [run("ci", "a", "failure", "2026-11-09T00:00:00Z"), run("ci", "b", "cancelled", "2026-11-10T00:00:00Z"),
                                                          run("ci", "c", "skipped", "2026-11-11T00:00:00Z")]}, TODAY)
        self.assertEqual(d["red_since"], "2026-11-09")

    def test_how_long_it_was_red_before(self):
        ok, no = "success", "failure"
        runs = [run("ci", "1", ok, "2026-11-01T00:00:00Z"), run("ci", "2", no, "2026-11-02T00:00:00Z"), run("lint", "2", no, "2026-11-02T01:00:00Z"),
                run("ci", "3", ok, "2026-11-02T02:00:00Z"), run("lint", "3", ok, "2026-11-02T04:00:00Z"),       # one time, 4 hours, two workflows
                run("ci", "4", no, "2026-11-05T00:00:00Z"), run("ci", "5", no, "2026-11-06T00:00:00Z"), run("ci", "6", ok, "2026-11-08T00:00:00Z"),
                run("lint", "7", no, "2026-11-10T00:00:00Z")]                                                   # still red: not among them
        self.assertEqual([(a[8:10], b and b[8:10], sorted(w)) for a, b, w in D.red_spans(D._branch_runs({"default_branch": "main", "runs": runs}))],
                         [("02", "02", ["ci", "lint"]), ("05", "08", ["ci"]), ("10", None, ["lint"])])
        d = D.compute({"default_branch": "main", "runs": runs[::-1]}, TODAY)
        self.assertEqual(d["red_before"], {"times": 2, "since": "2026-11-01", "median_hours": 38.0, "longest_hours": 72.0,
                                           "longest_from": "2026-11-05", "longest_workflows": ["ci"]})
        self.assertIn("red 2 times before, since 2026-11-01: green again after 1.6 d (median), 3.0 d at longest (from 2026-11-05, ci)", D.line(d))
        self.assertIn("red once before, from 2026-11-02, for 4.0 h (ci, lint)", D.line(D.compute({"default_branch": "main", "runs": runs[:5]}, TODAY)))
        self.assertNotIn("red_before", D.compute({"default_branch": "main", "runs": runs[:1] + runs[-1:]}, TODAY))

    def test_two_files_with_one_name_are_two_workflows(self):
        def of(file, *rest):
            return {**run("CI", *rest), "path": f".github/workflows/{file}", "event": "push"}
        runs = [of("linux.yml", "a", "failure", "2026-11-09T00:00:00Z"), of("docs.yml", "a", "success", "2026-11-09T00:10:00Z")]
        d = D.compute({"default_branch": "main", "runs": runs, "workflows": [r["path"] for r in runs]}, TODAY)
        self.assertEqual((d["red_since"], d["red_workflows"], d["flaky"]), ("2026-11-09", ["linux.yml"], []))

    def test_short_reds_and_runs_without_a_name(self):
        runs = [run("ci", "a", "failure", "2026-11-09T00:00:00Z"), run("ci", "b", "success", "2026-11-09T00:02:00Z")]
        self.assertIn("for 2 min (ci)", D.line(D.compute({"default_branch": "main", "runs": runs}, TODAY)))
        d = D.compute({"default_branch": "main", "runs": [runs[0], run(None, "a", "failure", "2026-11-09T00:00:00Z")]}, TODAY)
        self.assertEqual(d["red_workflows"], ["ci", "unnamed workflow"])

    def test_green_and_empty(self):
        d = D.compute({"default_branch": "main", "runs": [run("ci", "a", "success", "2026-11-12T00:00:00Z"),
                                                           run("ci", "b", "failure", "2026-11-11T00:00:00Z")]}, TODAY)
        self.assertIsNone(d["red_since"])
        self.assertEqual(d["flaky"], [])
        self.assertEqual(D.line(D.compute({}, TODAY)), "no merged PRs, releases or runs seen")

    def test_github_asks_for_the_default_branch_by_itself(self):
        asked, row = [], {**run("ci", "a", "failure", "2026-11-09T00:00:00Z", "rel/1"), "event": "push", "path": ".github/workflows/ci.yml"}

        def api(path, jq=None, **_):
            asked.append(path)
            if "/actions/runs?branch=" in path:
                self.assertIn("event, path}", jq)
                return [row]
            return [{**row, "branch": "topic"}] if "/actions/runs" in path else [".github/workflows/ci.yml"] if "/workflows" in path else []
        g = GitHubProvider()
        with mock.patch.object(g, "api", api):
            raw = g.delivery(RepoId("github", "owner/x"), "rel/1")
        self.assertIn("repos/owner/x/actions/runs?branch=rel%2F1&per_page=100", asked)
        self.assertEqual(D.compute(raw, TODAY)["red_since"], "2026-11-09")

        def refused(path, jq=None, **_):  # the two extra reads fail: the runs of all branches still answer
            if "branch=" in path or "/workflows" in path:
                raise EverkeepError("no")
            return [row] if "/actions/runs" in path else []
        with mock.patch.object(g, "api", refused):
            self.assertEqual(D.compute(g.delivery(RepoId("github", "owner/x"), "rel/1"), TODAY)["red_since"], "2026-11-09")
        with mock.patch.object(g, "api", lambda path, **_: []):
            self.assertEqual(g.delivery(RepoId("github", "owner/x"), "main")["runs"], [])


if __name__ == "__main__":
    unittest.main()
