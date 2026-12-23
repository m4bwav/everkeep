"""A command that reaches its time limit, or a scanner that gives no answer, is named on its own repository: the run goes on, and
nothing reads as clean because nobody looked."""

import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from helpers import EnvCase
from test_scope_state import args
from everkeep import duties as D
from everkeep import gaps as G
from everkeep import report as REP
from everkeep import runs as R
from everkeep import scope as S
from everkeep.providers import github
from everkeep.state import Store
from everkeep.util import EverkeepError, run

# What npm 11.16 prints, with exit code 1, when the registry does not answer (2026-12-23).
NO_REGISTRY = {"message": "request to http://127.0.0.1:9/-/npm/v1/security/advisories/bulk failed, reason: connect ECONNREFUSED 127.0.0.1:9",
               "error": {"summary": "", "detail": ""}}
NO_LOCKFILE = {"error": {"code": "ENOLOCK", "summary": "This command requires an existing lockfile.", "detail": "Try creating one first"}}
FOUND = {"auditReportVersion": 2, "vulnerabilities": {}, "metadata": {"vulnerabilities": {"info": 0, "low": 1, "moderate": 0, "high": 2, "critical": 0, "total": 3}}}

# What `dotnet package list --vulnerable --format json` prints, with exit code 1, when the restore fails or a project uses packages.config (SDK 10.0.401).
NO_RESTORE = {"version": 1, "problems": [{"text": "Restore failed. Run `dotnet restore` for more details on the issue.", "level": "error"}]}
OLD_PROJECT = {"version": 1, "projects": [{"path": "old.csproj"}], "problems": [{"project": "old.csproj", "level": "error", "text": "The project `old.csproj` uses "
               "package.config for NuGet packages, while the command works only with package reference projects."}]}
VULNERABLE = {"path": "a.csproj", "frameworks": [{"framework": "net8.0", "topLevelPackages": [{"id": "Newtonsoft.Json", "requestedVersion": "12.0.1",
              "resolvedVersion": "12.0.1", "vulnerabilities": [{"severity": "High", "advisoryurl": "https://github.com/advisories/GHSA-5crp-9r3c-p9vr"}]}]}]}


def done(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out if isinstance(out, str) else json.dumps(out), err)


def too_slow(cmd, **kw):
    raise EverkeepError(f"{cmd[0]} did not finish within {kw.get('timeout', 300)} s")


class Run(EnvCase):
    def test_a_command_at_its_limit_is_ended_and_is_an_everkeep_error(self):
        beat, dots = self.home / "beat.py", self.home / "dots"  # adds a dot ten times a second for 20 s
        beat.write_text("import sys, time\nfor _ in range(200):\n    with open(sys.argv[1], 'a') as f: f.write('.')\n    time.sleep(0.1)\n", encoding="utf-8")
        line = subprocess.list2cmdline([sys.executable, str(beat), str(dots)])
        npm = self.home / ("npm.cmd" if os.name == "nt" else "npm")  # as npm is: a .cmd that starts node on Windows, node itself elsewhere
        npm.write_text(f"@{line}\n" if os.name == "nt" else f"#!/bin/sh\nexec {line}\n", encoding="utf-8")
        npm.chmod(0o755)
        t = time.time()
        with self.assertRaisesRegex(EverkeepError, r"^npm audit --json did not finish within 2 s$"), mock.patch.dict(os.environ, {"PATH": str(self.home)}):
            run(["npm", "audit", "--json"], timeout=2)
        self.assertLess(time.time() - t, 12)
        size = dots.stat().st_size
        time.sleep(0.6)
        self.assertEqual(dots.stat().st_size, size, "the program goes on")

    def test_a_slow_repository_fails_alone(self):
        store = Store()
        todo = store.new_run(S.resolve(args(all=True), store), ["prs"], {"all": True}, False, False)
        slow = todo["repos"][0]["id"]
        wait = [sys.executable, "-c", "import time; time.sleep(5)"]
        with mock.patch.object(R.P, "gather_repo", side_effect=lambda entry, cfg: run(wait, timeout=0.3) and [] if entry["id"] == slow else []):
            R.process(todo, store, echo=lambda m: None)
        repos = store.load_run(todo["id"])["repos"]
        self.assertEqual([r["status"] for r in repos], ["failed"] + ["done"] * (len(repos) - 1))
        self.assertIn("did not finish within 0.3 s", repos[0]["reason"])


class Scanners(EnvCase):
    def setUp(self):
        super().setUp()
        self.clone = self.home / "clone"
        self.clone.mkdir()
        for name in ("package-lock.json", "x.csproj"):
            (self.clone / name).write_text("{}", encoding="utf-8")
        which = mock.patch.object(D, "which", lambda tool: tool)
        which.start()
        self.addCleanup(which.stop)
        self.entry = {"id": "github:owner/npm-lib", "repo": self.provider().get_repo(S.repo_id("owner/npm-lib", {})), "clone": str(self.clone)}

    def vulns(self, answers, **kw):
        """answers: by the first words of the command; a function is called."""
        def fake(cmd, **k):
            got = next(v for words, v in answers.items() if " ".join(cmd).startswith(words))
            return got(cmd, **k) if callable(got) else got
        with mock.patch.object(D, "run", fake):
            return D.vulns(self.entry, Store(), **kw)

    def test_no_answer_is_an_error_and_the_other_scanners_count(self):
        v = self.vulns({"git": done(), "osv-scanner": too_slow, "npm audit": done(1, NO_REGISTRY), "dotnet": done(0, {"projects": []})})
        self.assertEqual([(s["tool"], s["status"]) for s in v["scanners"]],
                         [("osv-scanner", "error"), ("npm audit", "error"), ("dotnet package list --vulnerable", "ok")])
        self.assertEqual(v["scanners"][0]["detail"], "osv-scanner did not finish within 900 s")
        self.assertIn("ECONNREFUSED", v["scanners"][1]["detail"])
        self.assertNotIn("findings", v["scanners"][1])

    def test_npm_without_a_lockfile_or_without_json(self):
        for answer, why in ((done(1, NO_LOCKFILE), "This command requires an existing lockfile."), (done(1, "", "npm error boom"), "npm error boom"),
                            (done(1, "<html>"), "no answer")):
            with mock.patch.object(D, "run", lambda *a, **k: answer):
                self.assertEqual(D._npm_audit(self.clone), {"tool": "npm audit", "status": "error", "detail": why})

    def test_dotnet_names_a_project_it_could_not_read_and_keeps_what_it_found(self):
        def scan(*answer):
            with mock.patch.object(D, "run", lambda *a, **k: done(*answer)):
                got = D._dotnet(self.clone)
            self.assertEqual(got.pop("tool"), "dotnet package list --vulnerable")
            return got
        old, found = OLD_PROJECT["problems"][0]["text"], "Newtonsoft.Json 12.0.1"
        self.assertEqual(scan(1, NO_RESTORE), {"status": "error", "detail": NO_RESTORE["problems"][0]["text"]})
        self.assertEqual(scan(1, OLD_PROJECT), {"status": "error", "detail": old})
        self.assertEqual(scan(1, {**OLD_PROJECT, "projects": [VULNERABLE, {"path": "old.csproj"}]}), {"status": "error", "findings": 1, "detail": f"{found}; {old}"})
        self.assertEqual(scan(1, "", "the SDK was not found"), {"status": "error", "detail": "the SDK was not found"})
        self.assertEqual(scan(0, {"projects": [VULNERABLE]}), {"status": "ok", "findings": 1, "detail": found})
        self.assertEqual(scan(0, {"projects": [{"path": "a.csproj"}], "problems": [{"level": "warning", "text": "slow source"}]}),
                         {"status": "ok", "findings": 0, "detail": ""})

    def test_what_is_shipped_stays_open_when_the_second_audit_fails(self):
        for second in (done(1, NO_REGISTRY), too_slow):
            def fake(cmd, **k):
                return done(1, FOUND) if "--omit=dev" not in cmd else second(cmd, **k) if callable(second) else second
            with mock.patch.object(D, "run", fake):
                self.assertEqual(D._npm_audit(self.clone), {"tool": "npm audit", "status": "ok", "findings": 3, "shipped": None, "detail": "1 low, 2 high"})
        with mock.patch.object(D, "run", lambda *a, **k: done(1, FOUND)):
            self.assertEqual(D._npm_audit(self.clone)["detail"], "1 low, 2 high; 3 in shipped dependencies, 0 dev-only")

    def test_a_clone_that_failed_says_so_and_is_removed(self):
        self.entry["clone"] = None

        def cut_off(cmd, **k):  # git was ended halfway, so its folder is still there
            os.makedirs(cmd[-1])
            return too_slow(cmd, **k)
        for git, why in ((cut_off, "git did not finish within 600 s"), (done(128, "", "fatal: repository not found\n"), "fatal: repository not found")):
            v = self.vulns({"git clone": git}, throwaway=True)
            self.assertIn(f"neutral scanners: the clone failed: {why}", v["not_checked"])
            self.assertEqual((v["scanners"], [x for x in (self.home / "clones").glob("*")]), ([], []))
        self.assertIn("neutral scanners: no local clone (config clones or clone_roots), and --clone not given", self.vulns({})["not_checked"])

    def test_the_digest_names_a_scanner_that_failed(self):
        store = Store()
        v = {"repo": self.entry["id"], "alerts": {}, "not_checked": [], "scanners": [{"tool": "npm audit", "status": "error", "detail": "no answer"},
                                                                                      {"tool": "osv-scanner", "status": "nothing to scan", "findings": 0}]}
        todo = store.new_run([S.describe(self.entry["repo"], store)], ["vulns"], {}, False, False)
        with mock.patch.object(R.D, "vulns", return_value=v):
            R.process(todo, store, echo=lambda m: None)
        text = REP.build(store.load_run(todo["id"]), store, None)
        self.assertIn("- github:owner/npm-lib: npm audit ? (no answer)\n", text + "\n")

    def test_optional_checks_without_an_answer_are_not_checked(self):
        with mock.patch.object(github, "run", too_slow):
            self.assertIsNone(github.GitHubProvider().wiki_exists(self.entry["repo"].id))
        with mock.patch.object(D, "run", too_slow), mock.patch.object(D, "everlast_script", lambda cfg: self.clone):
            self.assertIsNone(D.vault_registry({}))
        entry = S.describe(self.entry["repo"], Store())
        with mock.patch.object(G, "run", too_slow), mock.patch.object(G, "package_modernize_dir", lambda cfg: self.clone):
            self.assertIn("deep gap checks: python did not finish within 120 s", G.audit(entry, Store(), deep=True)["not_checked"])


if __name__ == "__main__":
    unittest.main()
