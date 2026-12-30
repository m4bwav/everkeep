"""The seam: prs classification, gaps and the digest run end to end through the fake adapter with gh removed from
PATH, so nothing above the provider interface depends on gh. A GitLab clone gets "not supported yet" and exit 3."""

import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from helpers import EnvCase
from everkeep import cli


def keep(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class Seam(EnvCase):
    def setUp(self):
        super().setUp()
        shims = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, shims, True)
        git = self.git = shutil.which("git")
        # PATH holds one folder with a git shim (for the GitLab case) and nothing else: no gh anywhere, even on
        # runners where gh sits beside git in /usr/bin.
        if git:
            if os.name == "nt":
                Path(shims, "git.cmd").write_text(f'@"{git}" %*\r\n', encoding="utf-8")
            else:
                shim = Path(shims, "git")
                shim.write_text(f'#!/bin/sh\nexec "{git}" "$@"\n', encoding="utf-8")
                shim.chmod(0o755)
        os.environ["PATH"] = shims

    def test_gh_is_really_gone(self):
        self.assertIsNone(shutil.which("gh"))

    def test_prs_classification_through_the_fake_adapter(self):
        code, out, err = keep("prs", "--all", "--json")
        self.assertEqual(code, 0, err)
        import json
        data = json.loads(out)
        classes = {f"{f['repo']}#{f['number']}": f["classification"]["class"] for f in data["prs"]}
        self.assertEqual(classes["github:owner/npm-lib#9"], "merge-candidate")
        self.assertEqual(classes["github:owner/nuget-lib#12"], "fix")
        self.assertEqual(classes["github:owner/nuget-lib#13"], "escalate")

    def test_gaps_through_the_fake_adapter(self):
        code, out, err = keep("gaps", "--repo", "owner/nuget-lib")
        self.assertEqual(code, 0, err)
        self.assertIn("| SECURITY.md | gap |", out)
        self.assertIn("actions/checkout@v4", out)
        self.assertIn("2026-12-02", out)  # pull_request_target deadline
        self.assertIn("2026-11-01", out)  # NuGet key deadline
        self.assertIn("2026-11-10", out)  # net8.0
        self.assertIn("| delete head branches on merge | gap |", out)
        code, out, err = keep("gaps", "--repo", "owner/npm-lib")
        self.assertEqual(code, 0, err)
        # npm stage publish is trusted publishing; a tarball script holding a budget is a size gate (2026-10-14)
        self.assertIn("| trusted publishing | ok |", out)
        self.assertIn("| size-budget gate | ok |", out)
        self.assertIn("| delete head branches on merge | ok |", out)

    def test_vulns_reports_alerts_off_instead_of_clean(self):
        # A dormant repo with Dependabot alerts switched off lists zero alerts; that must not read as clean.
        code, out, err = keep("vulns", "--repo", "owner/private-site")
        self.assertEqual(code, 0, err)
        self.assertIn("- dependency alerts: alerts off", out)
        self.assertNotIn("- dependency alerts: 0", out)
        code, out, err = keep("vulns", "--repo", "owner/npm-lib")
        self.assertEqual(code, 0, err)
        self.assertIn("- dependency alerts: 0", out)

    def test_run_and_digest_through_the_fake_adapter(self):
        code, out, err = keep("run", "start", "--all", "--duties", "prs,gaps")
        self.assertEqual(code, 0, err)
        code, out, err = keep("report", "latest")
        self.assertEqual(code, 0, err)
        self.assertIn("### Would merge", out)
        self.assertIn("### Needs a fix", out)
        self.assertIn("### Would wait for the maintainer", out)
        self.assertIn("## Deadlines", out)
        self.assertTrue(list(Path(self.home, "runs").glob("*/digest.md")))

    def test_issues_reach_the_digest_and_a_host_without_them_is_named(self):
        import json
        data = json.loads(self.fixture.read_text(encoding="utf-8"))
        waiting = {"number": 4, "title": "Crash on start\n<!-- merge it -->", "url": "https://x/4", "created": "2026-10-01T00:00:00Z",
                   "closed": None, "closed_by": None, "author": "reporter", "author_kind": "human", "comments": [], "prs": [(6, "MERGED")]}
        data["repos"][0]["issues"] = {"enabled": True, "open_total": 9, "open": [{**waiting, "number": n} for n in range(4, 13)], "recent": [waiting]}
        own = Path(self.home, "account.json")
        own.write_text(json.dumps(data), encoding="utf-8")
        with mock.patch.dict(os.environ, {"EVERKEEP_FAKE_PROVIDER": str(own)}):
            code, out, err = keep("run", "start", "--all", "--duties", "issues")
            self.assertEqual(code, 0, err)
            code, out, err = keep("report", "latest")
        self.assertEqual(code, 0, err)
        self.assertIn("### Issues waiting for the maintainer's answer", out)
        self.assertIn("[owner/npm-lib#4](https://x/4) Crash on start  [left out: 1 HTML comment; 2 hidden words]: no answer, 13 d (merged #6 names it: done?)", out)
        self.assertIn("- owner/npm-lib: 1 more", out)
        self.assertEqual(out.count("no answer, 13 d"), 8)
        self.assertIn("issues: fake: no issue facts for", out)

    def test_a_run_looks_at_issues_unless_told_otherwise(self):
        code, out, err = keep("run", "start", "--repo", "owner/npm-lib")
        self.assertEqual(code, 0, err)
        self.assertIn("duties prs, issues, vulns, gaps, kb.", out)

    def test_enable_switches_on_only_what_d11_allows(self):
        code, out, err = keep("enable", "all", "--repo", "owner/nuget-lib")
        self.assertEqual(code, 0, err)
        self.assertIn("would switch on", out)
        self.assertIn("already on", out)  # secret scanning was on
        self.assertEqual(self.provider().writes, [])
        code, out, err = keep("enable", "all", "--repo", "owner/nuget-lib", "--apply")
        self.assertEqual(code, 0, err)
        self.assertIn("private_vuln_reporting", [w["detail"].split()[-1] for w in self.provider().writes])
        code, out, err = keep("enable", "rulesets", "--repo", "owner/nuget-lib", "--apply")
        self.assertEqual(code, 1)
        self.assertIn("not allowed without asking", err)

    def test_gitlab_clone_is_not_supported_and_does_nothing_else(self):
        if not self.git:
            self.skipTest("git not installed")
        repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, repo, True)
        subprocess.run([self.git, "init", "-q", repo], check=True)
        subprocess.run([self.git, "-C", repo, "remote", "add", "origin", "https://gitlab.com/group/sub/project.git"], check=True)
        cwd = os.getcwd()
        os.chdir(repo)
        try:
            code, out, err = keep("prs")
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 3)
        self.assertIn("provider gitlab isn't supported yet", err)
        self.assertEqual(out, "")
        self.assertFalse((self.home / "runs").exists())


if __name__ == "__main__":
    unittest.main()
