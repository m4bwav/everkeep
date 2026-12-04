"""Scope check: compare a diff with its one-line intent (a PR title, or what the user says the change is for).
# harvestwright: alla-scope-creep https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/agent_skills/scope-creep-detector tier A 2026-12-03 (scope signals)

Idea from awesome-llm-apps' scope-creep-detector (Apache-2.0, Matt Van Horn), written fresh for everkeep on top of
lockdiff.split_diff. Cheap, deterministic signals for a reviewer, never proof of intent: a path sharing no word with
the intent, a new direct dependency, a public declaration renamed in place, a CI, build or config edit, a hunk
over the churn limit, a file whose changes are whitespace only. Release bookkeeping (a changelog, a version-only bump) is kept. Each file gets a suggested keep, split or justify.
The intent is untrusted text: it is only tokenised and never echoed into public output."""

from __future__ import annotations

import os
import re

from .lockdiff import split_diff

HUNK_MAX = 80
RENAME_REACH = 12
STOP = {"add", "adds", "added", "and", "branch", "bug", "bump", "change", "changes", "chore", "feat", "feature",
        "fix", "fixed", "fixes", "for", "from", "into", "main", "master", "make", "new", "the", "this", "update",
        "use", "when", "with"}
DEP_SECTIONS = {"dependencies", "devDependencies", "optionalDependencies", "peerDependencies"}
BUILD_NAMES = {"dockerfile", "makefile", "cmakelists.txt", "meson.build", "procfile", "docker-compose.yml",
               "docker-compose.yaml", "directory.build.props", "directory.packages.props", "global.json"}
DECLS = [
    ("function", re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:def|function)\s+([A-Za-z_$][\w$]*)")),
    ("class", re.compile(r"^\s*(?:export\s+)?(?:public\s+|internal\s+)?(?:(?:static|sealed|abstract|partial)\s+)*"
                         r"(?:class|interface|record|struct)\s+([A-Za-z_]\w*)")),
    ("function", re.compile(r"^\s*public\s+(?:(?:static|virtual|override|async|abstract)\s+)*[\w<>\[\],.?]+\s+"
                            r"([A-Z]\w*)\s*\(")),
]


def words(text: str) -> set[str]:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text or "")
    return {w for w in re.sub(r"[^A-Za-z0-9]+", " ", text).lower().split() if len(w) >= 3 and w not in STOP}


def config_kind(path: str) -> str | None:
    low = path.lower()
    name = os.path.basename(low)
    if low.startswith(".github/"):
        return "ci"
    if name in BUILD_NAMES or name.startswith("dockerfile.") or name.endswith((".csproj", ".props", ".targets")):
        return "build"
    if name.endswith((".toml", ".yml", ".yaml")):
        return "config"
    return None


def _hunks(fd) -> list[list[tuple[str, str]]]:
    out: list[list[tuple[str, str]]] = []
    for mark, text in fd.lines:
        if mark == "@" or not out:
            out.append([])
            if mark == "@":
                continue
        out[-1].append((mark, text))
    return [h for h in out if h]


def _norm(name: str) -> str:
    return name.lower().replace("_", "-")


def _deps(fd, mark: str) -> set[str]:
    """Direct dependency names on lines with this mark, for the manifest formats everkeep's repos use."""
    name = os.path.basename(fd.path.lower())
    found: set[str] = set()
    if name.startswith("requirements") and name.endswith(".txt"):
        for m, t in fd.lines:
            hit = re.match(r"^\s*([A-Za-z0-9][\w.-]*)", t) if m == mark else None
            if hit:
                found.add(_norm(hit.group(1)))
    elif name.endswith((".csproj", ".props", ".fsproj")):
        for m, t in fd.lines:
            hit = re.search(r'<Package(?:Reference|Version)\s+Include="([^"]+)"', t) if m == mark else None
            if hit:
                found.add(hit.group(1).lower())
    elif name == "package.json":
        for hunk in _hunks(fd):
            inside = None  # the section header may sit outside the hunk's context lines
            for m, t in hunk:
                key = re.match(r'^\s{0,4}"([^"]+)"\s*:\s*\{', t)
                if key:
                    inside = key.group(1) in DEP_SECTIONS
                    continue
                if re.match(r"^\s{0,4}\}", t):
                    inside = False
                hit = re.match(r'^\s*"([@\w./-]+)"\s*:\s*"(.*)"', t) if inside is not False and m == mark else None
                if hit and inside is None and not re.match(r"^[\^~<>=v*]*\d|^(?:npm|workspace|file|git\S*):", hit.group(2)):
                    hit = None  # section unknown: count only values that look like a version range
                if hit:
                    found.add(hit.group(1).lower())
    elif name == "pyproject.toml":
        for hunk in _hunks(fd):
            section, listing = "", False
            for m, t in hunk:
                sec = re.match(r"^\s*\[([^\]]+)\]", t)
                if sec:
                    section, listing = sec.group(1).lower(), False
                    continue
                if re.match(r"^\s*(?:dependencies|[\w-]+)\s*=\s*\[", t) and section in ("project", "project.optional-dependencies"):
                    listing = "]" not in t.split("[", 1)[1]
                    continue
                if listing and t.strip().startswith("]"):
                    listing = False
                    continue
                if m != mark:
                    continue
                hit = re.match(r"""^\s*["']([A-Za-z0-9][\w.-]*)""", t) if listing else None
                if not hit and section.startswith("tool.poetry") and section.endswith("dependencies"):
                    hit = re.match(r"^\s*([A-Za-z0-9][\w.-]*)\s*=", t)
                if hit and hit.group(1).lower() != "python":
                    found.add(_norm(hit.group(1)))
    return found


def _decl(text: str) -> tuple[str, str] | None:
    for kind, rx in DECLS:
        m = rx.match(text)
        if m and not m.group(1).startswith("_"):
            return kind, m.group(1)
    return None


def _renames(fd) -> list[dict]:
    out = []
    for hunk in _hunks(fd):
        gone = [(i, _decl(t)) for i, (m, t) in enumerate(hunk) if m == "-"]
        came = [(i, _decl(t)) for i, (m, t) in enumerate(hunk) if m == "+"]
        gone, came = [(i, d) for i, d in gone if d], [(i, d) for i, d in came if d]
        came_names = {d[1] for _, d in came}
        taken: set[int] = set()
        for i, (kind, old) in gone:
            if old in came_names:
                continue  # the declaration was edited, not renamed
            near = [(abs(i - j), j, new) for j, (k, new) in came if k == kind and j not in taken
                    and new != old and new not in {d[1] for _, d in gone}]
            if near and min(near)[0] <= RENAME_REACH:
                _, j, new = min(near)
                taken.add(j)
                out.append({"path": fd.path, "kind": kind, "from": old, "to": new})
    return out


VERSION_RX = re.compile(r"\d+\.\d+\.\d+")
NOTES_RX = re.compile(r"^(changelog|changes|history|release[-_ ]?notes)(\.\w+)?$", re.I)


def _bookkeeping(fd) -> bool:
    """A release-notes file, or a file whose every changed line carries a version number (a version bump)."""
    if NOTES_RX.match(os.path.basename(fd.path)):
        return True
    changed = fd.added + fd.removed
    return bool(changed) and len(fd.added) == len(fd.removed) and all(VERSION_RX.search(x) for x in changed)


def _whitespace_only(fd) -> bool:
    squash = lambda xs: [re.sub(r"\s+", "", x) for x in xs]
    return bool(fd.removed) and len(fd.removed) == len(fd.added) and squash(fd.removed) == squash(fd.added)


def analyse(diff: str, intent: str, hunk_max: int = HUNK_MAX) -> dict:
    """Per-file scope facts and a suggested disposition. Pure: reads only the diff text."""
    want = words(intent)
    files = split_diff(diff)
    behaviour = [fd for fd in files if not _whitespace_only(fd)]
    rows, new_deps, renames = [], [], []
    for fd in sorted(files, key=lambda f: f.path):
        signals = []
        added = sorted(_deps(fd, "+") - _deps(fd, "-"))
        new_deps += [{"path": fd.path, "name": n} for n in added]
        moved = _renames(fd)
        renames += moved
        kind = config_kind(fd.path)
        big = [sum(1 for m, _ in h if m in "+-") for h in _hunks(fd)]
        if added:
            signals.append("new_dependency")
        if moved:
            signals.append("api_rename")
        if kind:
            signals.append(f"{kind}_edit")
        if any(n > hunk_max for n in big):
            signals.append("oversized_hunk")
        ws = _whitespace_only(fd)
        if ws:
            signals.append("formatting_only")
        overlap = sorted(want & words(fd.path))
        if not ws and not added and _bookkeeping(fd):
            signals.append("release_bookkeeping")
            action = "keep"
        elif ws and behaviour:
            action = "split"
        elif not overlap:
            action = "justify" if kind else "split"
        elif signals:
            action = "justify"
        else:
            action = "keep"
        rows.append({"path": fd.path, "subsystem": fd.path.split("/")[0] if "/" in fd.path else "(root)",
                     "overlap": overlap, "signals": signals, "action": action,
                     "additions": len(fd.added), "deletions": len(fd.removed)})
    return {
        "intent_words": len(want),
        "files": rows,
        "counts": {a: sum(1 for r in rows if r["action"] == a) for a in ("keep", "split", "justify")},
        "subsystems": sorted({r["subsystem"] for r in rows}),
        "new_deps": new_deps,
        "api_renames": renames,
        "hunk_max": hunk_max,
    }


def summary(rep: dict) -> str:
    c = rep["counts"]
    head = (f"{len(rep['files'])} files in {len(rep['subsystems'])} subsystems: keep {c['keep']}, split {c['split']}, "
            f"justify {c['justify']}")
    if not rep["intent_words"]:
        head += " (intent has no usable words; every file reads as unrelated)"
    lines = [head]
    for r in rep["files"]:
        if r["action"] != "keep":
            why = ", ".join(r["signals"]) or "no word shared with the intent"
            lines.append(f"- {r['action']}: {r['path']} ({why})")
    return "\n".join(lines)
