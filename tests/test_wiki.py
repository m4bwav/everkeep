"""The wiki row: is there one, does its footer keep up with the releases, does it name every command."""

import json
import subprocess
import unittest
from unittest import mock

from helpers import EnvCase
from everkeep import gaps as G
from everkeep import scope as S
from everkeep.providers import github
from everkeep.state import Store
from everkeep.util import run

CLI = 's = p.add_subparsers()\na = s.add_parser("scan", help="x")\nb = s.add_parser(\n    "dry-run")\n'


class WikiRow(EnvCase):
    def wiki(self, wiki, version="0.4.2", files=None, **repo):
        data = json.loads(self.fixture.read_text(encoding="utf-8"))
        files = {"README.md": "Run `tool.py scan`.", **({".claude-plugin/plugin.json": json.dumps({"name": "x", "version": version})} if version else {}), **(files or {})}
        data["repos"] = [{"id": "github:owner/plug", "visibility": "public", "settings": {}, "files": files, "prs": [], **({} if wiki is None else {"wiki": wiki}), **repo}]
        acc = self.home / "acc.json"
        acc.write_text(json.dumps(data), encoding="utf-8")
        from everkeep.providers.fake import FakeProvider
        fake = FakeProvider.from_file(acc)
        with mock.patch.object(G, "get_provider", lambda *a: fake), mock.patch.object(S, "get_provider", lambda *a: fake):
            entry = S.describe(fake.get_repo(S.repo_id("owner/plug", {})), Store())
            return [(r["status"], r["detail"]) for r in G.audit(entry, Store())["gaps"] if r["gap"] == "wiki"]

    def test_a_plugin_without_a_wiki_has_a_gap(self):
        self.assertEqual(self.wiki(False), [("gap", "no pages")])
        self.assertEqual(self.wiki(None), [("unknown", "")])

    def test_the_footer_against_the_version(self):
        for footer, want in (("describes plug 0.2.9. The command list is from 0.4.2.", ("gap", "describes 0.2.9, current is 0.4.2")),
                             ("plug v0.4.0", ("ok", "describes 0.4.0, current is 0.4.2")), ("plug 0.4.2", ("ok", "")), ("plug 0.5", ("ok", "")),
                             ("MIT licensed, updated 2026-12-06", ("unknown", "no version in the footer"))):
            with self.subTest(footer):
                self.assertEqual(self.wiki({"Home": "Hello", "_Footer": footer}), [want])

    def test_a_command_on_no_page_is_a_gap_whatever_the_footer_says(self):
        for path, found in (("skills/plug/scripts/tool.py", True), ("tests/tool.py", False), ("scripts/other.py", False)):
            with self.subTest(path):
                row = self.wiki({"Home": "`tool.py scan` and a dry run or dry-runs", "_Footer": "plug 0.4.2"}, files={path: CLI})
                self.assertEqual(row, [("gap", "no page names tool.py dry-run") if found else ("ok", "")])
        self.assertEqual(self.wiki({"Commands": "scan, dry-run", "_Footer": "plug 0.4.2"}, files={"tool.py": CLI}), [("ok", "")])
        many = "".join(f'x.add_parser("c{i}")\n' for i in range(11))
        self.assertTrue(self.wiki({"Home": "", "_Footer": "plug 0.4.2"}, files={"tool.py": many})[0][1].endswith("and 3 more"))

    def test_without_a_plugin_file_the_release_counts(self):
        market = {".claude-plugin/marketplace.json": "{}"}
        pages = {"Home": "", "_Footer": "plug 1.2.0"}
        self.assertEqual(self.wiki(pages, version=None, files=market, latest_release="v1.3.0"), [("gap", "describes 1.2.0, current is v1.3.0")])
        self.assertEqual(self.wiki(pages, version=None, files=market), [("ok", "no release to compare with")])
        self.assertEqual(self.wiki(pages, version=None), [])   # no package, no plugin: a wiki is not expected

    def test_age_compares_numbers_not_text(self):
        for said, now_at, want in (("0.9.0", "0.10.0", "behind"), ("v2.0", "2.0.0", "ok"), ("1.0.0", "v1.0.10", "patch"), ("0.38.0", "0.24.2", "ok"), ("", "1.0.0", ""), ("1.0.0", "nightly", "")):
            self.assertEqual(G.wiki_age(said, now_at), want, (said, now_at))

    def test_a_version_of_something_else_is_not_the_wikis(self):
        for noise in ("Creative Commons Attribution-ShareAlike 4.0 International License.", "CC BY-SA 4.0.", "CC-BY 4.0 ·", "Apache License, Version 2.0.", "Apache 2.0 licensed.",
                      "![](https://host.example/plug/9.20.2/logo.png)", "Needs Python 3.10+.", "Built with MkDocs 1.6.1 for .NET 8.0.", "Updated 2026.12.31.", "GPL-3.0."):
            with self.subTest(noise):
                self.assertEqual(G.wiki_age(noise, "0.4.0"), "")
                self.assertEqual(G.wiki_age(noise + " Describes plug 0.3.0.", "0.4.0"), "behind")
        for ours in ("pythonwright 0.3.0", "plug 2026.1.2", "[plug](https://host.example/plug) v0.3.0"):
            with self.subTest(ours):
                self.assertTrue(G.footer_version(ours))

    def test_pages_from_a_real_git_wiki(self):
        bare = self.home / "w.wiki.git"
        src = self.home / "src"
        (src / "sub").mkdir(parents=True)
        (src / "_Footer.md").write_text("plug 0.1.0", encoding="utf-8")
        (src / "sub" / "Überblick.md").write_text("Grüße", encoding="utf-8")
        (src / "a.png").write_bytes(b"\x89PNG")
        git = ["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        for cmd in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            subprocess.run(git + cmd, check=True, capture_output=True)
        subprocess.run(["git", "clone", "-q", "--bare", str(src), str(bare)], check=True, capture_output=True)
        here = lambda cmd, **kw: run([bare.as_uri() if str(c).endswith(".wiki.git") else c for c in cmd], **kw)
        repo = S.repo_id("owner/w", {})
        with mock.patch.object(github, "run", here):
            self.assertEqual(github.GitHubProvider().wiki_pages(repo), {"_Footer": "plug 0.1.0", "Überblick": "Grüße"})
            no_clone = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 128, "", "fatal") if "clone" in cmd else here(cmd, **kw)
            with mock.patch.object(github, "run", no_clone):   # not the same as a wiki without pages
                self.assertIsNone(github.GitHubProvider().wiki_pages(repo))
            bare = self.home / "gone.wiki.git"
            self.assertFalse(github.GitHubProvider().wiki_pages(repo))


if __name__ == "__main__":
    unittest.main()
