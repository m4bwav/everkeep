"""Failing-check origin: new, on-base, flaky or no-base, compared with the base commit (cigate.py).

harvestwright: ac-diagnose-ci-gate https://github.com/github/awesome-copilot/tree/main/skills/diagnose-ci-gate tier A 2026-12-03
Shapes from real Dependabot PRs on the maintainer's .NET repos (2026-12-03 survey: 9 of 30 failing PRs also failed on base)."""

import unittest

from helpers import EnvCase
from everkeep import cigate, prs, scope
from everkeep.providers.base import RepoId
from everkeep.state import Store

F, P = "failed", "passed"


def ck(name, state):
    return {"name": name, "state": state}


class Pure(unittest.TestCase):
    def test_each_origin(self):
        head = [ck("ci", F), ck("build (windows)", F), ck("build (ubuntu)", F), ck("pr-only", F), ck("lint", P)]
        base = [ck("ci", P), ck("build (windows)", F), ck("build (ubuntu)", P), ck("lint", P)]
        attempts = head + [ck("build (ubuntu)", P)]
        rows = {r["name"]: r["origin"] for r in cigate.origins(head, base, attempts)}
        self.assertEqual(rows, {"ci": "new", "build (windows)": "on-base", "build (ubuntu)": "flaky", "pr-only": "no-base"})

    def test_one_action(self):
        o = lambda *k: [{"name": str(i), "origin": x} for i, x in enumerate(k)]
        self.assertEqual(cigate.verdict(o("new", "on-base")), "fix-pr")
        self.assertEqual(cigate.verdict(o("on-base", "on-base")), "fix-base")
        self.assertEqual(cigate.verdict(o("on-base", "flaky")), "fix-base")
        self.assertEqual(cigate.verdict(o("flaky")), "rerun")
        self.assertEqual(cigate.verdict(o("no-base")), "read-diff")
        self.assertEqual(cigate.verdict([]), "none")

    def test_reasons_name_the_base(self):
        rows = cigate.origins([ck("a", F)], [ck("a", F)])
        self.assertIn("abcdef123456", cigate.reasons(rows, "abcdef1234567890")[0])
        self.assertIn("pre-existing", cigate.reasons(rows, "abcdef1234567890")[0])


class ThroughTheAdapter(EnvCase):
    def facts(self, base_checks):
        store = Store()
        p = self.provider()
        r = p._r(RepoId("github", "owner/nuget-lib"))
        for pr in r["prs"]:
            if pr["number"] == 12:
                pr["base_sha"] = "b" * 40
        r["commit_checks"] = {"b" * 40: base_checks}
        entry = scope.describe(p.get_repo(RepoId("github", "owner/nuget-lib")), store)
        return prs.gather_pr(entry, 12, store.config(), p)

    def run_(self, concl):
        return [{"__typename": "CheckRun", "name": "build and test (windows-latest)", "status": "COMPLETED", "conclusion": concl}]

    def test_failure_on_base_too_says_pre_existing(self):
        f = self.facts(self.run_("FAILURE"))
        self.assertEqual(f["ci_origin"]["action"], "fix-base")
        self.assertEqual(f["classification"]["class"], "fix")
        self.assertTrue(any("pre-existing" in r for r in f["classification"]["reasons"]))
        self.assertIn("on-base", prs.show(f, "", ""))

    def test_green_base_says_this_change(self):
        f = self.facts(self.run_("SUCCESS"))
        self.assertEqual(f["ci_origin"]["action"], "fix-pr")
        self.assertFalse(any("pre-existing" in r for r in f["classification"]["reasons"]))


if __name__ == "__main__":
    unittest.main()
