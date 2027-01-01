# Modernization gaps and the settings everkeep may change

Read when `KEEP gaps` shows gaps to fix. Design: [design.md](../../../ai-docs/plans/design.md) section 9, decision D11.

## What the table checks

SECURITY.md (tiered template), README banner, logo and favicon (every repo, private too), topics (5 or more), icon (plugins and NuGet packages), a dependency bot with a cooldown, actions pinned by SHA, a read-only workflow token, Dependabot alerts and security updates, secret scanning and push protection, private vulnerability reporting, CodeQL default setup and the open-PR cap (public repos), a ruleset, trusted publishing, a wiki that keeps up (public packages and plugins), a size-budget gate, a golden recording and gated release (packages), AGENTS.md with CLAUDE.md starting `@AGENTS.md`, and CONTRIBUTING.md with an AI-contribution policy (closing comments need a written rule to cite).

Statuses: `ok`, `gap`, `unknown` (the host would not say), `n/a`. Report `unknown` as unknown, never as ok.

## Fixing

| Fix column | What to do |
|---|---|
| cheap | apply in one everkeep PR per repo on branch `everkeep/gaps`, under the same rules as any other PR (it touches workflows or config, so it escalates unless the repo is low tier and only docs and templates changed). Templates: package-modernize's `templates/security/`, its `scripts/topics.py suggest OWNER/REPO`, `scripts/make-icon.py` |
| switch on (D11) | `KEEP enable all <scope>` (dry run, then `--apply`; it refuses anything else), allowed without asking: Dependabot alerts and security updates, secret scanning and push protection, private vulnerability reporting, CodeQL default setup on public repos, the open-PR cap for users without write access |
| ask first (D11) | rulesets, immutable releases, Actions policy, anything that switches a protection off: ask the user |
| banner | an image-generation skill (ComfyUI or similar) when one is available (1536x640, `.github/images/banner.jpg`); otherwise it stays a gap |
| logo, favicon | every repo, public and private (maintainer's request 2026-12-05). First look for art the repo already has (a plugin icon, an SVG favicon, a logo in assets; the row's detail lists it): export that to `.github/images/logo.png` and never draw a new one over it. Skip repos someone else is actively working on. Otherwise a square logo from the image-generation skill, 512x512 `.github/images/logo.png` (no text, reads at 32 px, same palette as the banner); then `.github/images/favicon.ico` with 16, 32 and 48 px sizes made from it (Pillow `img.save(path, sizes=[(16,16),(32,32),(48,48)])`). Plugins: `.claude-plugin/icon.png` may be the same logo. Use both in the wiki and any site |
| discussions | public repos: `gh repo edit OWNER/REPO --enable-discussions`, allowed without asking (the maintainer asked for it on 2026-10-24); read back `hasDiscussionsEnabled` through `gh api graphql`. Not yet a row in the table: check it by hand when maintaining a public repo |
| social preview | public repos with a banner: crop the centre 1280x640 of the banner to `.github/images/social-preview.jpg` (under 1 MB) and upload it at Settings, Social preview (no API; a browser tool if one is signed in, otherwise a step for the maintainer). `usesCustomOpenGraphImage` in `gh api graphql` reads whether it is set. No banner yet: make the banner first. Recipe: package-modernize `references/readme-images.md`. Not yet a row in the table |
| wikiwright | hand over to the wikiwright skill. The wiki row is a gap when there are no pages, when the first version in the footer is behind by more than a patch, or when a command of a Python command line (`add_parser`, in a script the README or a page names) stands on no page; the detail names both versions and the commands. A footer that is only a patch behind is ok and says so. Command lines in other languages are not read |
| package-modernize | a package missing a golden recording, a gated release, trusted publishing or a verify-published workflow: write a package-modernize kickoff prompt to the overlay's prompts folder instead of a fix |
| manual | the size budget needs thresholds agreed with the maintainer |

`--deep` also runs package-modernize's `topics.py check` and `lint-workflows.sh` (actionlint, shellcheck, zizmor) on the local clone; without package-modernize installed it says "not checked".

## Delivery numbers

`gaps` also prints one line per repo, and the digest a section and a "main red since" block at its top: median PR open-to-merge time over the last 50 merged PRs; when the default branch went red (the oldest failure in the current failing streak of any workflow) and how long it took to get green again the times before (median and longest; a stretch of days means that merges went in over a red branch); days since the last release and commits since it; how many releases were followed within 3 days by a patch release of the same minor (a fast habit more than a fault: of 36 such patches with release notes that say something, 12 mended something); flaky checks (a workflow that failed and then passed on one commit, a passing re-run included). Red counts only what runs on the branch itself: not a pull request from a fork whose branch is also called main, not an issue or comment job, not Dependabot's own update jobs, not a removed workflow, and a cancelled run settles nothing. Scheduled jobs do count, so read the workflow's name. Each repo stands alone: no ranking, no target bands. The stale-branches row lists non-default branches with no open PR and no commit for 90 days (`stale_branch_days` in config), bot branches (`dependabot/`, `renovate/`) excluded. Report only: everkeep never deletes a branch.

## Dated deadlines

Listed at the top of the digest until they pass:

| Date | What |
|---|---|
| 2026-11-01 | NuGet API keys created before 2026-08-17 expire: a repo still publishing with a stored key needs trusted publishing first |
| 2026-12-02 | `pull_request_target` blocked by default on public repos without an event policy: list each workflow using it and escalate. Brownouts 2026-11-09 and 2026-11-16, 16:00 to 18:00 UTC: the workflows do not run and the attempt shows as a failed run |
| 2026-11-10 | .NET 8 and 9 end of support |
| 2026-10-31 | Unity 6.0 LTS ends |
| January 2027 | npm stops accepting tokens that bypass 2FA |

Settings quirks: `sha_pinning_required` is per repo, and its `PUT` replaces the whole Actions permissions object, so read it and send every field back.

Related: builds on [design.md](../../../ai-docs/plans/design.md); see also [deps.md](deps.md).
