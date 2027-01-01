# Changelog: everkeep

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.

### C-20270101-2 · 2027-01-01 · A branch is called red only when it is, and how long red lasted (0.12.0)
- because: R-20270101-1
- files: scripts/everkeep/delivery.py (_branch_runs, red_spans, compute, line), providers/github.py and base.py (delivery: event, path, branch_runs, workflows), report.py (the digest names the workflows), references/gaps.md (Delivery numbers), tests/test_delivery.py
- "default branch red since" was wrong for 42 of the 111 public repositories it named. Each update job of Dependabot has a name of its own, so one that failed never turned green again; pull requests from forks with a branch of the same name, and issue jobs, counted too. Eleven red branches had been missed, because the newest 100 runs of all branches held none of theirs. Workflows that name each run are now told apart by their file. Two more reads per repository that has runs.
- New: how often the branch was red before, and how long until it was green again (median, longest, which workflow), over the runs that were read (at most 100 of the branch). Two workflow files with one name are two workflows (19 of 438 public repositories have such a pair), a workflow that was switched off is not red, and a red of two minutes is not "0 min". Left out: a count of patch releases that repair the one before. Release notes do not say which fault is new, so a word rule would count any fix.

### C-20270101-1 · 2027-01-01 · The wiki row sees a wiki that is behind, for plugins too (0.11.0)
- because: of 86 wikis of one account, 26 had a footer behind the current version by a minor or major number (0.2.0 against 0.68.4 in one), and 8 left out commands of their own tool, 52 in all. The table asked only whether a wiki exists, and only for packages
- files: scripts/everkeep/gaps.py (wiki_age, unnamed_commands, audit), providers/base.py, github.py, fake.py (wiki_pages, latest_release), references/gaps.md, README.md, tests/test_wiki.py (new)
- The version comes from the plugin manifest, else from the newest release. 18 more wikis were a patch behind; that is said and is no gap. Four of the eight wikis with a missing command had a footer that kept up or named no version. Costs one shallow clone of the wiki, without large pictures (under a second), and about three file reads per repository. The version of a licence, of a tool the footer names, in a link or in a date is not taken for the wiki's: of 54 footers of other people's wikis, the only two with a number held `4.0 International` and a game version inside a picture link.

### C-20261230-1 · 2026-12-30 · `issues`: the open issues that wait for the maintainer's answer (0.10.0)
- because: R-20261230-1; R-20261204-1 and R-20261204-4 had put this off until other people open issues, and since 2026-12-06 they do
- files: scripts/everkeep/issues.py (new), providers/base.py, github.py, fake.py (issues), cli.py, runs.py, report.py, state.py (default duties), references/issues.md (new), SKILL.md (Step 3, description), README.md, evals/evals.json (trigger-5), tests/test_issues.py (new), tests/test_seam.py
- `keep.py issues` lists, longest wait first, the open issues where the next word is the maintainer's: nobody with write access except the reporter has answered, or the reporter spoke after the last answer. Merged and open pull requests that name an issue stand beside it. One line per repository gives the share of other people's issues that were answered and the days until half were, with those still waiting counted. It is a duty of a run (on by default) and a section of the digest. Read only: the agent drafts, the user answers.

### C-20261223-1 · 2026-12-23 · A command without an answer is named, and never stops the run (0.9.1)
- because: `subprocess.run(timeout=)` ends only the first process, so on Windows an `npm audit` at its limit was waited for all the same. No caller caught the error either: one slow command ended a run over every repository. npm reports its own failure as JSON, and with the registry down a project with three critical findings read "ok, 0 findings". .NET does the same for a solution it cannot restore and for a project with `packages.config`.
- files: scripts/everkeep/run_limited.py (new, a copy from pythonwright 0.2.0), scripts/everkeep/util.py (run), duties.py (Clone, npm audit, dotnet, vulns, vault_registry), gaps.py (deep checks), report.py, providers/github.py (wiki_exists), references/deps.md, tests/test_limits.py (new)
- At its limit a command is ended with everything it started (on Windows; elsewhere the first process is the program itself). It fails its repository, and the run goes on. A scanner without an answer has the status `error` with the reason, in `vulns` and in the digest. When .NET could read only some projects, its findings stay beside the reason. The part of an audit that is in shipped dependencies stays open when the second audit fails; before, it read 0. A clone that failed says why and is removed. The wiki check, the deep gap checks and the vault count as not checked.

### C-20261222-1 · 2026-12-22 · Two test cases check what they promise
- because: maintenance; evergreen 1.20.3 names check keys that no test runner reads
- files: evals/evals.json (action-1, action-2)
- action-1 forbids `act --apply` with a bound of 0 calls; the `not` it used was never read, so a run that applied changes would have passed. action-2 bans `glab`, `git push` and the GitLab API in the same way. What the reply says stays with the expectations.

### C-20261218-2 · 2026-12-18 · vulns checks alerts are on before calling zero clean (0.9.0)
- because: user request (sweep answer "everkeep-vulns"); R-20261218-1
- files: scripts/everkeep/duties.py (vulns), scripts/everkeep/providers/base.py, github.py, fake.py (alerts_enabled), scripts/everkeep/cli.py (vulns render, import alias), tests/test_seam.py
- `vulns` asks the host whether Dependabot alerts are switched on (`GET /repos/{o}/{r}/vulnerability-alerts`, 204 on, 404 off) and reports "alerts off" instead of zero alerts. Also fixes `vulns`, `deps`, `kb` and `research` crashing with AttributeError: `delivery` was imported under the same alias as `duties`.

### C-20261218-1 · 2026-12-18 · Dormant repos: empty alert list is not clean
- because: R-20261218-1
- files: references/deps.md (Vulnerabilities)
- Adds that GitHub archives Dependabot alerts on repos with no activity for a year (since 2026-12-08); `vulns` reads zero there as "alerts off", and switching alerts on (D11) restores them.

### C-20261205-2 · 2026-12-05 · Logo row reuses existing art (0.8.1)
- because: user correction ("askwright already has a logo"): the first rollout batch queued new logos for askwright, evergreen-protocol and fetchwright, which all had one
- files: scripts/everkeep/gaps.py, references/gaps.md (Fixing)

The logo row lists existing icon, logo and favicon files and points the fix at exporting them.

### C-20261205-1 · 2026-12-05 · Logo and favicon gap rows (0.8.0)
- because: user request (every plugin, public or private, gets a logo and favicon)
- files: scripts/everkeep/gaps.py, references/gaps.md (What the table checks; Fixing)

Two new rows on every repo, with the recipe in the Fixing table.

### C-20261204-1 · 2026-12-04 · Gap row for deleting head branches on merge (0.7.1)
- because: user request (harvestwright ac-janitor; idea from awesome-copilot janitor agent, MIT, written fresh)
- files: scripts/everkeep/gaps.py (settings rows), tests/test_seam.py, tests/fixtures/account.json

`gaps` now reports whether the repository deletes head branches on merge. The age-based stale-branch row missed branches of merged PRs younger than 90 days; on this repository 2 of its 3 branches on 2026-12-04, and 102 of 121 of the maintainer's source repos had the setting off.

### C-20261203-5 · 2026-12-03 · Failing checks compared with the base commit (0.7.0)
- because: user request (harvestwright ac-diagnose-ci-gate; idea from awesome-copilot diagnose-ci-gate, MIT, written fresh)
- files: scripts/everkeep/cigate.py (new), prs.py (ci_origin), classify.py (fix reasons), providers (base_sha, check_attempts), references/prs.md (Fixing a failing bot PR), tests/test_cigate.py

A `fix` PR now says whether each failed check is new, pre-existing on the base commit, flaky or uncompared, and names one action. Before, every failing bot PR read as the bot branch's to fix; on 39 real failing Dependabot PRs, 8 failed on base too.

### C-20261203-4 · 2026-12-03 · Python manifest hygiene checklist
- because: user request (harvestwright alla-dep-doctor; askwright ask-everkeep-size answered 'add' despite the size band)
- files: references/deps.md (Dependencies)

`KEEP deps` on a Python manifest now also checks for stdlib names and old backports, conflicting exact pins and duplicate entries, and pins only from installed or locked versions, proposing rather than applying the edit.

### C-20261203-3 · 2026-12-03 · What-will-break block before escalating a major
- because: user request (harvestwright alla-upgrade-advisor; idea from dependency_upgrade_advisor, Apache-2.0, written fresh)
- files: references/deps.md (Dependencies)

A major now escalates with cited migration-guide breaking changes and file:line hits per affected symbol, or "no hits" / "unchecked", instead of an unspecified "what the repo uses".

### C-20261130-1 · 2026-11-30 · A hold label keeps a PR on hold (0.4.0)
- because: user request (harvestwright co-direction-gate; idea from career-ops direction-gate, MIT, written fresh)
- files: scripts/everkeep/classify.py (hold), tests/test_classify.py

A PR carrying needs-review, do-not-merge, needs owner decision, on hold, blocked or wip now classifies as hold before any other rule, so a PR escalated earlier or held by hand is never merged on a later run. Before: a clean npm group past cooldown with a do-not-merge label was a merge-candidate; after: hold, 4/4 hold labels, ordinary labels unchanged.

### C-20261203-2 · 2026-12-03 · `deps` flags yanked and deprecated pinned versions (0.6.0)
- because: harvest item alla-release-radar (awesome-llm-apps release_radar_agent, Apache-2.0; written fresh, no code copied)
- files: scripts/everkeep/registries.py (current_flags, nuget_release), duties.py (deps, sort_rows), cli.py (deps table), tests/test_util.py
- A pinned version its registry has yanked or deprecated was invisible when no newer version existed and sorted among patch bumps when one did. It now heads the list; no PR decision rule changed.

### C-20261203-1 · 2026-12-03 · Scope check of a diff against its title (`prs show`, `keep.py creep`)
- because: harvest item alla-scope-creep (awesome-llm-apps agent_skills/scope-creep-detector, Apache-2.0, Matt Van Horn; written fresh, no code copied)
- files: scripts/everkeep/scopecheck.py (new), prs.py (gather_pr, show), cli.py (creep), references/prs.md (Scope check), tests/test_scopecheck.py
- "Does the change do what the title says, and nothing else?" was a question only the model asked. Human PRs now carry per-file keep/split/justify facts; no decision rule changed. Release bookkeeping is kept after a first run flagged six of eight files of a plain version-bump PR.

### C-20261121-1 · 2026-11-21 · Release notes announcing a breaking change escalate a bump below major
- because: Nygard, Release It! 2nd ed., ch. 14 "Nonbreaking API Changes" (removing guaranteed output or rejecting input that worked breaks callers whatever the version number says)
- files: scripts/everkeep/classify.py (parse_bot `breaking_note`, escalate), references/prs.md (escalate row), tests/test_classify.py
- A bot PR whose body carries a `BREAKING CHANGE` footer or a "Breaking changes" heading (markdown, bold or the HTML Dependabot quotes notes in) escalates even when the version moves only a minor or patch step. Loose prose ("fixes a breaking bug") does not count.

### C-20261113-1 · 2026-11-13 · Delivery numbers, red default branch, flaky checks and stale branches
- because: R-20261113-1
- files: scripts/everkeep/delivery.py (new), gaps.py, report.py, cli.py, providers/base.py, github.py, fake.py, references/gaps.md (Delivery numbers), SKILL.md (Step 5), tests/test_delivery.py
- Report only, one repo at a time, no thresholds. Tried read-only on four real repos: PR medians of minutes, fix-release shares from 0/5 to 26/29, flaky workflows in two repos, no stale branches.

### C-20261105-1 · 2026-11-05 · pull_request_target deadline moved to 2026-12-02; brownouts are not CI failures
- because: R-20261105-1
- files: scripts/everkeep/gaps.py, references/gaps.md (deadlines), references/prs.md (fixing step 3), tests/test_seam.py, evergreen.json (events), RESEARCH.md
- The digest named the old date, and a brownout failure would have sent `fix` after a failure with nothing to fix.

### C-20261024-1 · 2026-10-24 · Discussions and social preview rows in the gaps fix table
- because: user request
- files: references/gaps.md (Fixing)
- Public repos get Discussions switched on without asking and a social preview cropped from the banner (upload is UI-only); both are notes for now, not rows keep.py checks.

### C-20261014-4 · 2026-10-14 · First eval run: 9/9; preview and escalation wording fixed
- because: T-20261014-1, L-012 `public-text-the-model-shapes`
- files: SKILL.md (Step 1: only scope-taking commands exit 3), scripts/everkeep/act.py, verdict.py, evals/evals.json (baselines), TESTS.md
- The act dry run previews close comments and the post-merge update too; a verdict comment for an escalation the agent chose says so in fixed text.

### C-20261014-3 · 2026-10-14 · Fixes from the seeded-random-utilities run (the last learning-only run)
- because: L-003 `npm-audit-dev-only` (confirmed again), L-010 `dependabot-ignore-has-update-types`, L-011 `gaps-read-the-repos-own-gates`
- files: scripts/everkeep/duties.py, gaps.py, cli.py, providers/base.py, providers/github.py
- deps holds only the bump kinds a dependabot ignore names; gaps recognises `npm stage publish` and a budget in a tarball or size script; vulns shows each Dependabot alert's scope (runtime or development).

### C-20261014-2 · 2026-10-14 · D14: a new transitive package escalates only with a danger signal
- because: user request (decision D14, "only if it seems dangerous"), L-009 `transitive-owner-is-the-update-not-the-parent`
- files: references/prs.md (classes table), references/providers.md (interface), scripts/everkeep/classify.py, prs.py, lockdiff.py, registries.py, scope.py, providers/base.py, github.py, fake.py, state.py
- lockdiff reads each package's new-side version in order; prs gathers owners and first publish time for every new package and for every package the update moves; classify escalates only on a danger signal and otherwise keeps the new package as a reason. Unused `open_pr`, `rate_state`, `GuardRefused` and `overlay_text` removed and two GitHub helpers folded to offset the size; the package still ends at 4,068 lines, past the 4,000 green line (yellow).

### C-20261014-1 · 2026-10-14 · Fixes from the first single-repo maintain run (IsImageUrlDotNet)
- because: L-004 `nuget-group-body-says-updated`, L-005 `nuget-lock-targets-fix-verified`, L-006 `deps-respect-the-repos-own-holds`, L-007 `read-comments-before-posting`, L-008 `fsproj-is-a-package-project`
- files: SKILL.md (Step 2), references/prs.md (Fixing a failing bot PR), scripts/everkeep/classify.py, verdict.py, act.py, cli.py, prs.py, report.py, util.py, duties.py, gaps.py, scope.py, providers/github.py
- NuGet group bodies parse; fix items carry a known recipe and the class after the fix, and the comment says both; the act dry run writes every comment it would post; repeated lockfile reasons collapse; deps skips unlisted versions and lists the repo's own holds apart; the icon gap reads F# projects; bare repo names work everywhere. github.py's write wrappers share one `_write` helper to stay under the 4,000-line budget.

### C-20261013-2 · 2026-10-13 · `keep.py enable` for the D11 settings
- because: user request (decision D11); the gaps table named the fix but no command applied it, found while setting up this repository
- files: SKILL.md (Step 3 table), references/gaps.md (Fixing), scripts/everkeep/cli.py
- `enable` switches on only the settings D11 allows, reads the current state first, and refuses anything else.

### C-20261013-1 · 2026-10-13 · Created as an evergreen unit
- because: user request
- files: SKILL.md, RESEARCH.md, LEARNINGS.md, evergreen.json (skills: also TESTS.md and evals/evals.json)
- Initial version. Tier `fast`, interval 14d. See R-20261013-1 for the research basis; the first test run, for a skill, is logged in TESTS.md.
