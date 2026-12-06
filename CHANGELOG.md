# Changelog

Plugin versions. Reasoned changes to the skill are in `skills/everkeep/CHANGELOG.md`.

## 0.8.1 (2026-12-05)

- `gaps`: the logo row names art the repo already has (plugin icon, SVG favicon, logo files) and says to export it instead of generating a new logo; a batch nearly redrew three existing logos.

## 0.8.0 (2026-12-05)

- `gaps`: `logo` (512x512 `.github/images/logo.png`) and `favicon` (`.github/images/favicon.ico`) rows on every repository, public and private, at the maintainer's request.

## 0.7.1 (2026-12-04)

- `gaps`: a `delete head branches on merge` row from the repository setting (report only; fix is ask first). The stale-branch row counts branches older than 90 days, so branches left by merged PRs went unreported: on 2026-12-04 2 of this repository's 3 branches were merged-PR heads (stale local tracking refs had shown 25 more, since pruned by hand), and 102 of the maintainer's 121 source repos had the setting off. Technique adapted from github/awesome-copilot agents/janitor.agent.md (MIT), "measure first" applied to branches; written fresh.

## 0.7.0 (2026-12-03)

- `prs`: a PR whose checks failed gets a `ci_origin` fact. Each failed check is compared with the same check on the base commit the PR was opened against (`baseRefOid`) and with every attempt on the head: `new` (passes on base: the PR broke it), `on-base` (fails on base too: pre-existing), `flaky` (another attempt passed on the same head) or `no-base` (did not run on base). It names one action (`fix-pr`, `fix-base`, `rerun`, `read-diff`), adds a reason to the `fix` row and prints in `prs show`. On 39 failing Dependabot PRs in the maintainer's repos, 8 also failed on base (one more PR held out: 2 of its 3 failed checks were pre-existing). Idea from awesome-copilot's diagnose-ci-gate (MIT), written fresh.

## 0.6.2 (2026-12-03)

- `references/deps.md`: a Python manifest hygiene paragraph (stdlib names and backports removed or marker-guarded, conflicting `==` pins, duplicates, pins only from installed or locked versions). Checklist from awesome-llm-apps' dependency-doctor (Apache-2.0), written fresh.

## 0.6.1 (2026-12-03)

- `references/deps.md`: before escalating a major bump, write a what-will-break block (breaking changes from the migration guide matched against the repo's own call sites). Idea from awesome-llm-apps' dependency_upgrade_advisor (Apache-2.0), written fresh.

## 0.6.0 (2026-12-03)

- `deps` rows carry a `flags` field and the table a flags column: `yanked` when PyPI marks the pinned version yanked, `deprecated` when npm or nuget.org marks it deprecated. A flagged row shows even when the version is current; rows sort yanked, deprecated, major, then the rest. Idea from awesome-llm-apps' release_radar_agent (Apache-2.0), written fresh.

## 0.5.0 (2026-12-03)

- Scope check: `prs show` on a PR not opened by a bot lists each changed file against the title with a suggested keep, split or justify, from deterministic signals (no shared word, new dependency, public rename, CI or build edit, oversized hunk, whitespace-only file; changelogs and version bumps kept). `keep.py creep --diff FILE --intent "..."` runs it on a local diff. Idea from awesome-llm-apps' scope-creep-detector (Apache-2.0), written fresh.

## 0.3.0 (2026-11-21)

- `classify`: a bot PR whose release notes announce a breaking change (a `BREAKING CHANGE` footer or a "Breaking changes" heading) escalates even when the version bump is below major.

## 0.2.0 (2026-11-13)

- `gaps` and the digest report delivery numbers for each repo on its own, never ranked: median PR open-to-merge time, the date the default branch went red (also at the top of the digest), days since the last release with the commits since, the share of releases followed by a patch release within 3 days, and flaky checks (failed, then passed on the same commit). A stale-branches row lists branches untouched for 90 days (`stale_branch_days`) with no open PR, bot branches excluded; nothing is deleted.
- Dependabot's Agent Package Manager PRs always escalate: `apm.yml` and `apm.lock.yaml` count as executed config, because those packages install instructions agents follow. Before, they escalated only because the publish time could not be looked up.
- A lockfile adding a package no longer escalates on its own (decision D14): it escalates only when the new package shares no owner with the packages the same update moves, was first published under 90 days ago, is missing from its registry, has a name one edit from a popular or bumped package, or is a known-compromised version. Otherwise the verdict comment names it as a reason.
- `deps` holds only the update types a dependabot.yml ignore names (majors only, say), not the whole package.
- `gaps` recognises staged npm publishing (`npm stage publish`) and a size budget enforced by a tarball or size script.
- `vulns` shows each Dependabot alert's scope (runtime or development).
- The `act` dry run's comment preview now includes close comments; a PR the agent escalates against the rules says so in its comment.
- Removed the unused provider methods `open_pr` and `rate_state`.
- `keep.py enable`: switch on the security settings the maintainer allows without asking (D11), dry run unless `--apply`.
- `act` without `--apply` writes the comments it would post, word for word, beside the plan (`<plan>.comments.md`).
- A failing bot PR with a known fix says so: the fix, and whether the PR will merge or still go to the maintainer afterwards (`prs show`, the verdict comment, the digest).
- Fixed: Dependabot's NuGet group PRs ("Updated [x] from A to B") were read as having no versions, so their cooldown was never checked.
- Fixed: `deps` no longer offers unlisted NuGet versions, and lists packages the repo holds on purpose (ignored in dependabot.yml, exact `[x.y.z]` pins) apart from bump candidates.
- Fixed: the icon gap now reads F# and VB projects; `prs show` and `state` accept a bare repo name; the same lockfile finding in several files is one line.

## 0.1.0

First version.

- One evergreen skill, `everkeep`: scope (one repo by default, a saved selection, a filter, or the whole account), pull request triage, vulnerabilities, dependencies and toolchains, modernization gaps, knowledge bases, ecosystem research facts, and one digest per run.
- `keep.py`, a standard-library Python CLI: `providers`, `scope`, `inventory`, `prs` (with `show` and a draft plan), `deps`, `vulns`, `gaps`, `kb`, `research gather`, `act` (dry run unless `--apply`; learning mode with `--learn`), `run start/resume/status`, `report`, `state`.
- Classification from facts: checks on the head SHA, registry publish time and publisher, lockfile diffs (new packages, git or tarball sources, install scripts, removed target sections), first-party action pin bumps, executed config, negative signals for human PRs.
- GitHub adapter through `gh`, with the async merge guarded by the reviewed head SHA, spaced and capped writes; a fake adapter for tests; other hosts answer "not supported yet" with exit code 3.
- Sticky verdict comments from templates; resumable multi-repo runs that stop widening on an unexpected finding.
