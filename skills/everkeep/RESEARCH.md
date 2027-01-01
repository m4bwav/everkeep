# Research: everkeep

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full Phase 0 notes, with every URL and read date, are in the repository's [ai-docs/research/](../../ai-docs/research/) folder; this file holds what the skill depends on.

Topic: Maintaining GitHub repositories and packages with an AI agent: PR triage of Dependabot/Renovate and human PRs, cooldowns and supply-chain signals (lockfile diffs, publisher changes, compromised versions), GitHub REST/gh behaviour (async merge, alerts, rulesets, PR caps, rate limits), vulnerability scanners (osv-scanner, npm audit, dotnet), toolchain EOL dates, AI-PR spam signals, other hosts (GitLab, Forgejo/Gitea, Bitbucket, Azure DevOps). Tier `fast`. Last refresh 2026-10-13; next due 2026-10-27.

## Current understanding

- **Split judge from actor.** Every serious 2026 incident (Clinejection, GitLost, TrustIssues) came from an agent that read hostile text while holding write tools. gh-aw's architecture (read-only agent, typed "safe outputs" applied by a separate job, per-run caps) is the reference design; everkeep does the same locally: the model returns a plan, `keep.py act` applies an allowlist with guards re-checked at action time. High confidence.
- **Cooldown from the registry's own publish time.** Bot and package-manager age gates have failed (Renovate skipped its gate on digest updates, CVE-2026-88884, fixed 44.3.1; pnpm 10.14 ignored `minimum-release-age` in the Nx Console incident). npm `time`, NuGet registration `published`, PyPI `upload_time`, the .NET release metadata and GitHub release dates are the sources; all answered keylessly on 2026-10-13 (`registries.py`). High confidence.
- **Provenance is not safety.** TanStack, Miasma and IronWorm all published through the victim's own OIDC pipeline with valid attestations; a publisher change or a downgrade from trusted publishing is a signal, valid provenance clears nothing. High confidence.
- **Dependabot's NuGet updater drops target sections.** On 2026-10-13 three PRs rewrote `packages.lock.json` without the `net48` and `win-x86` sections, failing locked restores; a lockfile check must flag removed targets, not only added packages (live snapshot, tests/fixtures). High confidence; watch for a Dependabot fix.
- **GitHub API facts the adapter relies on:** async merge `PUT /pulls/{n}/merge-async` with `sha` (GA 2026-10-01; 202 then poll `details.uuid`; 409 another pending); withdrawn Dependabot alerts answer 410 (2026-10-13); archiving a PR is UI-only (2026-10-08); open-PR cap for users without write access is a repo setting; no account-wide alert listing for personal accounts; 5,000 REST requests an hour, content creation 80 a minute and 500 an hour, writes one at a time a second apart. High confidence (docs read 2026-10-13).
- **Dated platform deadlines:** NuGet API keys made before 2026-08-17 expire 2026-11-01; `pull_request_target` blocked by default on public repos without an event policy from 2026-12-02 (moved from 11-02; brownouts 11-09 and 11-16); .NET 8 and 9 end 2026-11-10; Unity 6.0 LTS ends October 2026; node20 actions stopped 2026-09-23; npm 2FA-bypass tokens end January 2027. High confidence; recheck each refresh.
- **Slop handling:** maintainers chose platform controls (PR caps, collaborators-only, Vouch lists, CONTRIBUTING-based rules) over detection; anti-slop's scoring has documented false positives (digits in usernames, URL counts, maintainer "Update branch" commits). Close only on several signals including a content signal, from the owner's login so it can be reopened, citing a written rule. Medium-high confidence.
- **Headless runs are dangerous inside a repo:** `claude -p` shows no trust dialog and runs the repo's hooks and `.mcp.json` servers; a scheduled run must start outside any repo with hooks off, no MCP, a narrow tool allow-list. Medium confidence on the exact flags (they change between releases).
- **Tooling:** no published "maintain all my repos" agent by a solo developer was found; closest are gh-aw's `repo-assist` (one repo per workflow) and multi-gitter, turbolift and all-repos (frozen list, dry run, one branch per campaign, resumable), whose shape the run engine copies. `keepwright` (a Claude Code skill for repo quality) exists and overlaps in name only.

## Open questions

- Did NuGet enforce the 2026-11-01 key expiry as scheduled? A real publish would settle it.
- Does gh-aw GA still mean one repo per workflow?
- (resolved 2026-11-07) Agent Package Manager PRs: they never reached the git-source rule, since `apm.lock.yaml` was not a known lockfile; they escalated only through the failed publish-time lookup. Both files are now executed config, so they always escalate. No real `apm` Dependabot PR has been run through it. classmethod.jp's test reports SemVer-tag rewrites and a 3-day hold; one author, not relied on.
- Does dry run make no write on every path, including `fix` pushes and `enable`? Candidate eval (R-20261105-4).
- Whether GitHub's Dependabot NuGet updater fixes the dropped-target-section bug (issue to find and watch).
- CodeRabbit slop detection on the free public tier (docs say yes, pricing page says paid).
- The exact `claude -p` flag set for a locked-down run (`--tools`, `--setting-sources`, `disableAllHooks`): test before any schedule.
- Other hosts' open items (GitLab secret push protection on Free, Bitbucket fork pipelines, Azure fork builds, `fj`/`tea` JSON output): in the repository's providers roadmap.

## Search plan

Four tracks; every refresh runs at least one query on each (scope each to the period since the last refresh; add the year).

Subject:

- `site:github.blog/changelog dependabot OR "pull request" OR "code scanning" OR rulesets <month> <year>`
- `npm OR NuGet OR PyPI "trusted publishing" OR "malicious package" OR "supply chain" <month> <year>`
- `dependabot nuget "packages.lock.json" target framework removed` (the dropped-section bug)
- `site:docs.github.com rest pulls merge-async` and `rest "interaction-limits" creation-cap`
- `endoflife.date/api/v1/products/nodejs/`, `/dotnet/`, `/unity/` (dates in references/deps.md and gaps.md)
- `pull_request_target "event policy" December 2`; read github.blog/changelog/ and /changelog/month/ first, they beat `site:` search; issue search `repo:dependabot/dependabot-core nuget "packages.lock.json" created:>DATE`; GitHub Community Discussions through the site's own discussion search; githubnext/agentics

Tooling:

- `path:SKILL.md "dependabot" OR "pull request triage" OR "maintain repositories"` on GitHub code search, sorted by recently updated; `npx skills find "repo maintenance"` and skills.sh
- `https://registry.modelcontextprotocol.io/v0/servers?search=github` (new GitHub MCP servers or triage servers)
- `gh api repos/github/gh-aw/releases` (gh-aw moves weekly); `"repo-assist" OR "agentic workflows" triage <year>`
- `"multi-repo" OR "all my repos" agent maintain claude OR codex <year> site:github.com`; archive flag on keepwright, anti-slop, vouch
- Supersession sweep: `"dependabot" auto-merge agent skill deprecated OR superseded <year>`

Practice:

- `"AI maintainer" OR "vibe maintainer" OR "agent merges" open source <year>`
- `hn.algolia.com/api/v1/search_by_date?query=dependabot%20agent` and `?query=AI%20pull%20requests%20maintainer`
- `site:devblogs.microsoft.com "copilot" "dotnet/runtime" pull requests` (review-time data)
- Reddit RSS (one request per 30 to 60 seconds): r/opensource, r/dotnet, r/node "AI PRs" or "Dependabot"

Testing:

- `"pull request" triage agent evaluation OR benchmark <year> site:arxiv.org`
- `path:SKILL.md "dependabot" evals OR tests` on GitHub
- How others prove a merge bot is safe: gh-aw staged mode and threat-detection docs; anti-slop's issue tracker for false positives

Best sources (primary first): the GitHub changelog and REST docs, npm/NuGet/PyPI blogs and docs, endoflife.date, gh-aw docs and releases, the anti-slop and Vouch repositories, Microsoft devblogs. Sources that proved noisy: OSS Insight trends (empty since 2026-03-01), libraries.io without a key, SEO listicles of "best GitHub bots".

## Findings log

- R-20261030-1 (quiet check, all tracks): nothing newer since last_checked for everkeep; subject, tooling, practice, testing: nothing new. Sources: web searches (Claude Code changelog, arXiv agent memory, Dependabot changelog, npm compromises). m 0. applied: none.

Newest first. One entry per material finding; a quiet refresh gets one entry saying so. `Track` is subject, tooling, practice, or testing.

### R-20270101-1 · 2027-01-01 · Practice: what a red default branch is, and how long it stays red (Kim; Farley)
- Summary: Kim, Humble, Debois, Willis and Forsgren, *The DevOps Handbook* (2nd ed.), ch. 10, let nothing else in while the main build is red; David Farley, *Continuous Delivery Pipelines* (2021), ch. 18, gives about ten minutes to repair a failure or undo the commit, and wants time to recover read beside the failure rate. Both are rules of thumb. Measured on 137 repositories of one maintainer since 2026-10-03: 126 times a workflow went red on the default branch and green again, half of them within an hour, 25 over a day and 10 over six days. Nothing in everkeep said so once the branch was green.
- The same data showed that the older number was wrong. Of 10 repositories called red 8 were not: failed update jobs of Dependabot. Three random draws of public repositories with Actions (324; 20 to 7,500 stars, pushed in December 2026): 111 called red, 42 of them wrongly (Dependabot 35, a visitor's pull request or issue 4, workflows that name their runs or were removed 3), 11 red ones missed and 24 with another date. The second and third draw were fetched after the rule stood; the second added the workflows that name their runs.
- Patch releases within three days: 1,151 of 2,691 releases of that maintainer. Of 45 read, 9 had notes that say nothing; of the other 36, 12 mend something, and mostly not something the release before had broken.
- Track: practice, subject. Sources: the two books; GitHub REST, actions/runs and actions/workflows (2027-01-01)
- magnitude 0.5 · applied: C-20270101-2

### R-20261230-1 · 2026-12-30 · Practice: judge upkeep by whose turn it is and by the time to a first answer (Eghbal)
- Summary: Nadia Eghbal, *Working in Public* (2020), ch. 3, holds that the number of contributors says little about a project with one maintainer; she compares the work that arrives with the work that gets finished, and looks at how soon a maintainer first reacts. A quiet, stable project is not a sick one, and its unanswered issues tell the two apart. Ch. 5: attention is what runs out, so a clear no beats silence. Her measures rest on interviews, not on a test. Measured on the maintainer's account, 2026-12-30: 137 repositories, 167 seconds, 10 open issues; 4 of the 5 that others opened had no answer after 9 to 23 days, and nothing in everkeep said so. Counting any comment from an account with write access as an answer would have missed one of them, where the reporter, a collaborator, had added to the issue. The list was compared with a second reading over the REST API for five public repositories (pallets/click, mwaskom/seaborn, then JamesNK/Newtonsoft.Json, sharkdp/hyperfine and Textualize/rich, unseen until the rule was fixed): 313 of 313 rows the same, none missing. Of 34 `reply waits` read by eye, all had the reporter as the last to speak; about a quarter were a thank-you or a yes that asks for nothing.
- Track: practice. Sources: Nadia Eghbal, *Working in Public*, ch. 2 to 5; https://docs.github.com/en/graphql (issues, resource limits; 100 issues with comments and references in one query are refused, 25 are not)
- magnitude 0.4 · applied: C-20261230-1

### R-20261223-1 · 2026-12-23 · Practice: show a reviewer's agent the exact change, with invisible characters as visible escapes (OpenClaw)
- Summary: OpenClaw's approval prompt never removes anything from a command it asks about: invisible characters appear as escapes, and a shortened command keeps both ends and says how many characters it hides. `prs show` did the opposite with a diff: it removed HTML comments and hidden elements, so a `'<!--'` in a string took out everything up to the next `-->` or the end. Over the last 300 commits of two public repositories (diffs of 60,000 characters or less), 548 of 19,814 changed lines in markedjs/marked and 562 of 12,942 in cure53/DOMPurify never reached the agent. (Blank changed lines are not counted, and a line that lost only invisible characters counts as shown; compared byte for byte it is 578 in DOMPurify. After the change it is 0 either way.) GitHub's markdown endpoint drops comments but keeps the text of elements with `hidden` or `style="display:none"`, so a reviewer on GitHub does see that text; it stays out of the agent's view here, now with a count.
- Track: practice. Sources: https://github.com/openclaw/openclaw (MIT; src/infra/exec-approval-command-display.test.ts, src/security/external-content.ts, docs/web/control-ui/security-model.md, read at 54a3abe), POST https://api.github.com/markdown with made-up text (2026-12-23)
- magnitude 0.4 · applied: C-20261223-2

### R-20261218-2 · 2026-12-18 · Tooling and practice: per-repo Dependabot triage skills only; nothing account-wide
- Summary: tessl/skills.sh list per-repository Dependabot skills (matthew-a-carr/triage-dependabot: conservative merge/hold/close/escalate, flagged for prompt injection from PR text; nick2bad4u GitHub Security Alerts skill: one repo's alert export). None covers a whole account; everkeep's account loop and injection handling stay ahead. GitHub's Copilot app daily automation for Dependabot triage (2026-08) is the closest hosted equivalent. Testing: nothing new. Changelog 2026-12-15: Dependabot version updates can now be triggered through the REST API (GA); 2026-12-15 Agent Merge adds review fixes; 2026-12-14 npm ends direct publishing with bypass-2FA tokens (already in gaps.md calendar).
- Track: tooling, practice, subject. Sources: https://tessl.io/registry/matthew-a-carr/triage-dependabot, https://blog.github.com/changelog/
- magnitude 0.15 · applied: none (note)

### R-20261218-1 · 2026-12-18 · Subject: Dependabot alerts on repos inactive for a year are archived (since 2026-12-08)
- Summary: GitHub turns Dependabot alerts off on most repositories with no activity in the past year and archives their alerts (not deleted). A push, or switching alerts on again, restores them and restarts the clock. Exempt: repos under an enforced security configuration. So an empty alerts list on a dormant repo is not a clean bill; everkeep must check whether alerts are on before reading zero as clean.
- Track: subject. Sources: https://github.blog/changelog/2026-11-10-dependabot-alerts-will-pause-on-inactive-repositories, https://blog.github.com/changelog/ (2026-12-08 entry)
- magnitude 0.35 · applied: C-20261218-1

### R-20261204-4 · 2026-12-04 · Practice: per-item relevance check of old issues and PRs with a rolled-up summary (awesome-copilot relevance-check, relevance-summary); not built
- Summary: two MIT gh-aw workflows. A maintainer types /relevance-check on an issue or PR; the agent reads it, checks whether the named files and symbols still exist and whether a later commit or PR resolved or superseded it, and posts one comment (cap 1) with Still Relevant, Likely Outdated or Needs Discussion plus a keep-open, consider-closing or needs-input recommendation. A manual second workflow collects those comments into one summary issue. Prompt text only, no measured numbers. Measured on owner m4bwav with the search API, 2026-12-04: 5 open issues, all his own, oldest 2026-10-09 (8 weeks); 32 open PRs, oldest 2026-10-19, 27 Dependabot (handled by `prs`), 3 from a collaborator under 3 days old; 0 items older than 90 days. Earlier counts agree: 0 issues from others in 13 weeks (R-20261204-1 org health) and 0 review threads in 1000 PRs (R-20261203-1). Nothing old is left to judge, and posting comments is a write everkeep does not do. Revisit if open items older than 90 days appear; then a read-only `prs`/issues fact (referenced paths still exist, a later merged PR names the item) beats a model comment.
- Track: practice
- Sources: https://github.com/github/awesome-copilot/blob/main/workflows/relevance-check.md and relevance-summary.md (read 2026-12-04, last changed 2026-02-26)
- Magnitude: minor

### R-20261204-3 · 2026-12-04 · Practice: weekly stale-comment sync draft PR (awesome-copilot weekly-comment-sync); not built
- Summary: the MIT gh-aw workflow runs weekly, reads recent commits, keeps only comments and README snippets the code plainly contradicts, makes text-only edits (plus the repo's usual version and CHANGELOG step) in one draft PR, and calls noop when clean. It is prompt text; no check, no measured numbers. Measured 2026-12-04: of 273 commits since 2026-10-01 on everkeep (37), evergreen (189) and everlast (47), none fixed a stale comment or docstring (commit-message grep); comparing everkeep's 15 cli.py subcommands with SKILL.md and README found nothing documented that no longer exists (inventory and creep are described in README and references/prs.md). The mechanical half is already covered: everlast lint checks dead links in the doc set's top files (everlast R-20261204-4) and docs-on-change found 0 of 32 code commits missing a needed doc update (everlast R-20261204-2). Revisit if stale-text fixes start showing up in history; then a deterministic check (documented subcommands and flags against argparse) beats a weekly model pass.
- Track: practice
- Sources: https://github.com/github/awesome-copilot/blob/main/workflows/weekly-comment-sync.md (read 2026-12-04, last changed 2026-04-15)
- Magnitude: minor
- Applied: none

### R-20261204-2 · 2026-12-04 · Tooling: monthly inactive-repo report with archive recommendations (awesome-copilot ospo-stale-repos); not built
- Summary: the MIT agentic workflow lists an organization's non-archived repos (exempt names and topics skipped), takes `pushed_at` or the default branch's last commit date, marks those idle more than 365 days, and files or updates one issue with a table sorted by days idle. everkeep already reads `pushed_at` in `list_repos` but prints no idle-repo fact. Measured on m4bwav with `gh repo list`, 2026-12-04: 135 repos, 6 archived; 9 non-archived with no push since 2025-12-04, 3 of them sources (journey2 2024-03-14, umbracoblog 2022-11-27, AspNetCoreReactGraphQLExampleSite 2020-05-15) and 6 forks idle since 2015-2019. A one-off list answers it; a recurring row would repeat the same nine names until Mark decides. Archiving is his call; everkeep never archives. Revisit if the idle count grows; then it is one `gaps` row from `pushed_at` (threshold in config, forks counted apart), no new API call.
- Track: tooling
- Sources: https://github.com/github/awesome-copilot/blob/main/workflows/ospo-stale-repos.md (read 2026-12-04)
- Magnitude: minor
- Applied: none

### R-20261204-1 · 2026-12-04 · Tooling: weekly org health report (awesome-copilot ospo-org-health); not built
- Summary: the MIT agentic workflow files one weekly issue per organization from search counts: open issues and PRs, issues open with no update for 60 days, PRs for 30, opened and closed in 30 days, merge-time analysis, a contributor leaderboard, and items waiting on a human. everkeep already covers the parts that fit one maintainer: `gaps` and the digest print the median open-to-merge time per repo (R-20261113-1), and `prs` escalates the PRs that need a human. Stale issue and PR counts were the only new fact. Measured on user:m4bwav with the search API, 2026-12-04: 5 open issues, 0 untouched for 60 days, 0 opened by anyone else; 31 open PRs, 0 untouched for 30 days; 2,870 PRs merged in 30 days, median open-to-merge of the latest 100 about 1 minute. A stale-items row would read 0. Revisit when issues from other people show up; then it is two search counts behind the provider interface. Leaderboards stay out: one maintainer.
- Track: tooling
- Sources: https://github.com/github/awesome-copilot/blob/main/workflows/ospo-org-health.md (read 2026-12-04)
- Magnitude: minor
- Applied: none

### R-20261204-5 · 2026-12-04 · Tooling: AI-readiness score and HTML report (awesome-copilot ai-readiness-reporter); not built
- Summary: the MIT agent file wraps the AgentRC CLI: nine pillars (eight repo-health, one "AI Tooling" for copilot-instructions, AGENTS.md, CLAUDE.md, MCP, skills), weighted deductions into a 0-1 score and letter grade, a maturity level, and a fixed static HTML template filled by the model. The score is prompt text over another tool's JSON; nothing measured shows the grade predicts agent success. everkeep `gaps` already reports the part that matters here: the row "AGENTS.md with the @AGENTS.md import" (gaps.py). Measured on the 195 local git repos under Projects/Ai (2026-12-04): 66 lack AGENTS.md, 5 have a CLAUDE.md whose first line is not `@AGENTS.md`, 98 lack `.github/copilot-instructions.md`, 68 lack `ai-docs/`. The first two are already gaps rows; a grade and an HTML dashboard would add no fact. Candidate rows if wanted later: "copilot-instructions.md is a one-line pointer to AGENTS.md" (cheap, 98 repos today) and "ai-docs/ present" (fix: everlast-setup), both plain files checks beside the AGENTS.md row.
- Track: tooling
- Sources: https://github.com/github/awesome-copilot/tree/main/agents/ai-readiness-reporter.agent.md (read 2026-12-04, last changed 2026-05-04)
- Magnitude: minor
- Applied: none

### R-20261203-1 · 2026-12-03 · Tooling: review-thread loop (awesome-copilot copilot-pr-autopilot); not built
- Summary: the MIT skill runs a bounded review loop over GraphQL: request a Copilot review, list threads with `isResolved: false` (first comment's author, path, line, body), fix, reply and resolve, resolve threads GitHub marks `isOutdated`, triage nits, stop after a set number of rounds. A read-only fact for everkeep would be "unresolved and outdated review threads per PR" in `prs show`. Not built: across the 1,000 most recent PRs on the maintainer's repositories (one GraphQL search, 2026-12-03) no PR had a single review thread, so the fact would read 0 everywhere. Revisit when someone else reviews these repos or Copilot review is turned on; then the query is `reviewThreads { isResolved isOutdated comments(first:1) }`, paginated, behind the provider interface. Counted again on 2026-12-30: 1 of the 1,000 PRs updated last had threads, two from code scanning on #47, both false alarms (py/overly-large-range on ranges above U+FFFF). Still not built. The reason to build it one day comes from marketcalls/openalgo, which merged with review-bot threads open: of 182 unresolved P0 and P1 findings, 56 were still real bugs when they were checked against main in December 2026 (its own count, not repeated here). So with a review bot turned on, an open thread is worth a line in `prs show` and a stop before `act` merges. Replying, resolving and requesting reviews stay out: everkeep writes only through `act` with templated comments.
- Track: tooling
- Sources: https://github.com/github/awesome-copilot/tree/main/skills/copilot-pr-autopilot (read 2026-12-03); https://github.com/marketcalls/openalgo, .claude/skills/review-bots/SKILL.md at fe605e2 (read 2026-12-30)
- Magnitude: minor
- Applied: none

### R-20261113-1 · 2026-11-13 · Book: Accelerate (Forsgren, Humble, Kim, 2018)
- Lead time, how long a broken main stays broken, release cadence and the rate of follow-up fixes are the delivery measures worth watching; flaky checks and long-lived branches slow them. Adopted as plain per-repo numbers. The book's performance bands come from a 2014-17 company survey and are not carried: a solo maintainer's repos are not that population. Book rule, unverified for this setting: no check here shows these numbers predict anything for one-person repos.
- Not built (notes): change against the previous run's numbers; a note on human PRs open for long.

### R-20261105-4 · 2026-11-05 · Testing: gh-aw staged mode is not a sandbox
- track: testing · magnitude 0.3 · applied: open question only
- Custom safe-output jobs run unless their own code checks `GH_AW_SAFE_OUTPUTS_STAGED`. Idea for everkeep: prove dry run makes no write on every path. https://github.github.com/gh-aw/reference/staged-mode/

### R-20261105-3 · 2026-11-05 · Tooling: gh-aw GA, thoughtbot review skill; practice quiet
- track: tooling · magnitude 0.35 · applied: note
- GitHub Agentic Workflows GA 2026-10-28 (the default engine needs a Copilot licence); v1.2.0 prerelease needs opt-in for `pull_request_target` on fork PRs. thoughtbot/dependabot-review-skill-thoughtbot (5 stars) is the closest comparable, narrower than everkeep, no visible evals. Practice: no dated case study found. https://github.blog/changelog/2026-10-28-github-agentic-workflows-generally-available · https://github.com/thoughtbot/dependabot-review-skill-thoughtbot

### R-20261105-2 · 2026-11-05 · Subject: Dependabot NuGet fixes open; APM support; reachability preview
- track: subject · magnitude 0.3 · applied: open question; lockfile check stays
- dependabot-core #16836 and draft #16837 target the dropped-framework bug, unmerged and not shown to cover `win-x86`. #16636 (unreviewed): `RestoreLockedMode` repos can lose updates silently, so no bot PR does not prove a package is current. Dependabot now updates Agent Package Manager git dependencies (2026-11-03). Alert reachability preview: JS/TS, listed for Enterprise Cloud. Dates rechecked: .NET 8/9 end 2026-11-10; Unity 6.0 LTS security support ended 2026-10-16. Search coverage of new supply-chain attacks stopped around August: a gap, not evidence of calm. https://github.com/dependabot/dependabot-core/pull/16836 · https://github.com/dependabot/dependabot-core/pull/16636 · https://github.blog/changelog/2026-11-03-dependabot-version-updates-support-agent-package-manager

### R-20261105-1 · 2026-11-05 · Subject: pull_request_target block moved to December 2
- track: subject · magnitude 0.55 · applied: C-20261105-1
- Public repos only; brownouts 2026-11-09 and 2026-11-16, 16:00 to 18:00 UTC, when blocked attempts create failed runs. Evaluate mode until then. https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2

### R-20261013-4 · 2026-10-13 · Testing: evidence lives outside the transcript
- Summary: gh-aw's staged mode and the sweep tools' dry runs show the accepted proof shape: a run file and a digest on disk, and on a host, a label or comment that can be read back. everkeep's action cases use the run file, the digest and the fake adapter's recorded writes; live cases use a verdict comment's hidden marker.
- Track: testing
- Sources: https://github.github.com/gh-aw/reference/safe-outputs/ (read 2026-10-13); multi-gitter and all-repos READMEs (repo research note section 7)
- Magnitude: n/a (initial)
- Applied: C-20261013-1

### R-20261013-3 · 2026-10-13 · Practice: platform controls first, agents read and propose
- Summary: Ghostty (Vouch), llama.cpp (one open PR for newcomers, now a GitHub setting), tldraw and curl chose blunt controls; Yegge's "Vibe Maintainer" (2026-03-31) keeps every taste decision with a human; Microsoft's dotnet/runtime data says preparation and review time dominate. Became the caps, learning mode, templated closes and the CONTRIBUTING gap.
- Track: practice
- Sources: https://github.com/mitchellh/vouch, https://hn.algolia.com/api/v1/items/46930961, ai-docs/research/2026-10-13-maintainer-bots-and-practice.md (all read 2026-10-13)
- Magnitude: n/a (initial)
- Applied: C-20261013-1

### R-20261013-2 · 2026-10-13 · Tooling: nothing to build on for "maintain all my repos"
- Summary: no maintained skill, plugin or MCP server does account-wide maintenance for a solo maintainer. gh-aw (one repo per workflow, Actions minutes, AI credits), Mergify (merge queues, not needed at this volume), CodeRabbit (label-only slop note) and anti-slop (Action, AGPL, false positives) cover slices; everkeep configures the platform where it can and borrows the sweep tools' run shape.
- Track: tooling
- Sources: https://github.github.com/gh-aw/introduction/architecture/, https://mergify.com/pricing, https://docs.coderabbit.ai/pr-reviews/slop-detection, https://github.com/peakoss/anti-slop (all read 2026-10-13)
- Magnitude: n/a (initial)
- Applied: C-20261013-1

### R-20261013-1 · 2026-10-13 · Subject: Phase 0 research (four agents) and the live snapshot
- Summary: verified the landscape note's open items, the month's GitHub, npm, NuGet, PyPI and Node changes, trusted-publishing support per registry, API limits and endpoints, other providers' APIs, scanners and EOL APIs; the live snapshot found 19 open Dependabot PRs, 4 failing, 3 from the NuGet dropped-target bug. Registry publish-time endpoints and the async-merge contract re-checked while building (docs.github.com REST pulls, 2026-10-13).
- Track: subject
- Sources: ai-docs/research/2026-10-13-verification-and-recent-changes.md, -ecosystem-apis-scanners-eol.md, -other-providers.md, -live-account-snapshot.md; https://docs.github.com/en/rest/pulls/pulls (read 2026-10-13)
- Magnitude: n/a (initial)
- Applied: C-20261013-1
