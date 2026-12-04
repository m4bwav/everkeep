"""Scope check on invented diffs: unrelated paths, new deps, renames, CI edits, whitespace-only files, big hunks."""
# harvestwright: alla-scope-creep https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/agent_skills/scope-creep-detector tier A 2026-12-03 (tests)

import unittest

import helpers  # noqa: F401  (puts the package on sys.path)
from everkeep import scopecheck as SC


def fd(path, body):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n{body}"


PARSER = fd("src/parser/reader.py", "@@ -1,3 +1,3 @@\n def read(x):\n-    return x.value\n+    return x.value if x else None\n")
README = fd("README.md", "@@ -1,2 +1,2 @@\n-Hello  world\n+Hello world\n")
CI = fd(".github/workflows/ci.yml", "@@ -5,2 +5,2 @@\n-  python: 3.10\n+  python: 3.12\n")
REQS = fd("requirements.txt", "@@ -1,2 +1,3 @@\n requests==2.31\n-click==8.0\n+click==8.1\n+rich==13.0\n")
PKG = fd("package.json", '@@ -2,6 +2,7 @@\n   "name": "x",\n   "dependencies": {\n-    "chalk": "^5.3.0",\n'
         '+    "chalk": "^5.4.0",\n+    "left-pad": "^1.3.0"\n   },\n   "scripts": {\n')
CSPROJ = fd("Lib/Lib.csproj", '@@ -8,2 +8,3 @@\n     <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />\n'
            '+    <PackageReference Include="Polly" Version="8.0.0" />\n')
RENAME = fd("src/api/client.py", "@@ -1,4 +1,4 @@\n-def fetch_user(id):\n+def get_user(id):\n     pass\n-class Client:\n+class Client:\n")


class ScopeCheckTest(unittest.TestCase):
    def test_related_file_is_kept_and_unrelated_split(self):
        rep = SC.analyse(PARSER + fd("src/billing/tax.py", "@@ -1 +1 @@\n-a = 1\n+a = 2\n"),
                         "Fix null dereference in parser")
        acts = {r["path"]: r["action"] for r in rep["files"]}
        self.assertEqual(acts, {"src/parser/reader.py": "keep", "src/billing/tax.py": "split"})
        self.assertEqual(rep["counts"], {"keep": 1, "split": 1, "justify": 0})

    def test_whitespace_file_in_a_behaviour_change_is_split(self):
        rep = SC.analyse(PARSER + README, "parser crash")
        row = next(r for r in rep["files"] if r["path"] == "README.md")
        self.assertEqual((row["signals"], row["action"]), (["formatting_only"], "split"))

    def test_ci_edit_without_overlap_asks_for_justification(self):
        rep = SC.analyse(PARSER + CI, "parser crash")
        row = next(r for r in rep["files"] if r["path"].startswith(".github"))
        self.assertEqual((row["signals"], row["action"]), (["ci_edit"], "justify"))

    def test_new_dependencies_not_version_bumps(self):
        rep = SC.analyse(REQS + PKG + CSPROJ, "x")
        self.assertEqual(sorted(d["name"] for d in rep["new_deps"]), ["left-pad", "polly", "rich"])

    def test_package_json_dep_with_header_outside_the_hunk(self):
        mid = fd("package.json", '@@ -20,6 +20,7 @@\n     "chalk": "^5.4.0",\n+    "lodash": "^4.17.21",\n'
                 '     "zod": "^3.0.0"\n')
        script = fd("package.json", '@@ -9,3 +9,4 @@\n     "build": "tsc",\n+    "lint": "eslint .",\n')
        self.assertEqual([d["name"] for d in SC.analyse(mid, "x")["new_deps"]], ["lodash"])
        self.assertEqual(SC.analyse(script, "x")["new_deps"], [])

    def test_rename_found_and_edited_class_ignored(self):
        rep = SC.analyse(RENAME, "client")
        self.assertEqual([(r["from"], r["to"]) for r in rep["api_renames"]], [("fetch_user", "get_user")])
        self.assertEqual(rep["files"][0]["action"], "justify")

    def test_oversized_hunk_and_summary(self):
        body = "@@ -1,90 +1,90 @@\n" + "".join(f"-a{i}\n+b{i}\n" for i in range(45))
        rep = SC.analyse(fd("src/parser/big.py", body), "parser", hunk_max=80)
        self.assertIn("oversized_hunk", rep["files"][0]["signals"])
        self.assertIn("justify: src/parser/big.py (oversized_hunk)", SC.summary(rep))

    def test_release_bookkeeping_is_kept(self):
        bump = fd("plugin.json", '@@ -2 +2 @@\n-  "version": "0.4.0",\n+  "version": "0.5.0",\n')
        notes = fd("skills/x/CHANGELOG.md", "@@ -1 +1,2 @@\n # Changelog\n+### parser fix\n")
        rep = SC.analyse(PARSER + bump + notes, "parser crash")
        self.assertEqual(rep["counts"], {"keep": 3, "split": 0, "justify": 0})

    def test_empty_intent_is_said(self):
        self.assertIn("no usable words", SC.summary(SC.analyse(PARSER, "fix the bug")))


if __name__ == "__main__":
    unittest.main()
