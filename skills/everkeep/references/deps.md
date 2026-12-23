# Dependencies, toolchains and vulnerabilities

Read when `KEEP deps` or `KEEP vulns` has output to act on. Sources: [ecosystem APIs, scanners, EOL](../../../ai-docs/research/2026-10-13-ecosystem-apis-scanners-eol.md), [verification and recent changes](../../../ai-docs/research/2026-10-13-verification-and-recent-changes.md) (2026-10-13).

## Vulnerabilities

`KEEP vulns` reads the host's alerts (Dependabot, code scanning, secret scanning) and runs the neutral scanners on the local clone (or a throwaway one with `--clone`):

Since 2026-12-08 GitHub switches Dependabot alerts off on most repositories with no activity for a year and archives their alerts (not deleted). An empty alert list on a dormant repo is therefore "alerts off", not clean: check `GET /repos/{o}/{r}/vulnerability-alerts` first, and switching alerts back on (D11) or a push restores the archived alerts.

| Tool | Command | Exit codes |
|---|---|---|
| osv-scanner 2.x | `osv-scanner scan source -r --format json DIR` | 0 clean, 1 findings, 128 nothing to scan (not a failure) |
| npm | `npm audit --json`, `npm audit signatures` | 1 means findings |
| .NET | `dotnet package list --vulnerable --include-transitive --format json` | exits 0 with findings: parse the JSON. 1 with `problems` in it: a restore failed, or a project uses `packages.config` |
| pip-audit | `pip-audit -f json` | top level `{"dependencies", "fixes"}` |

A missing scanner is reported with its install line (`winget install Google.OSVScanner`); pass it on. Never install a tool without the user's yes.

A scanner that gave no answer (the registry is down, there is no lockfile, it reached its time limit) has the status `error` and the reason. Run it again before you call the repository clean.

.NET knows only what its sources know. With nothing but a feed that holds no vulnerability data (a folder, many private feeds) it says "no vulnerable packages" even for a package with a known advisory. nuget.org under `auditSources` in nuget.config solves that (SDK 9.0.300 and later). The `sources` field of the JSON shows who was asked.

What to do with a finding:
- A patch or minor fix in a direct dependency: the same rules as a bot PR. Usually Dependabot's security update already opened one; if not, open an everkeep PR on a branch `everkeep/fix-<id>`, at most two open everkeep PRs per repo.
- A major, a transitive-only fix, or a dev-only tool: escalate with the advisory and whether shipped code is affected.
- Secret scanning alerts: escalate at once; the secret must be revoked at its provider whatever happens to the repo.
- Code scanning alerts: escalate unless the fix is trivial and in a low-tier repo.
- Switch on Dependabot alerts and security updates where off (allowed without asking, D11).

A withdrawn Dependabot alert answers 410 Gone (since 2026-10-13): it is withdrawn, not an error.

## Dependencies

`KEEP deps` lists outdated direct dependencies with the latest version's publish time from the registry (npm `time`, NuGet registration `published`, PyPI `upload_time`). Straightforward means: patch or minor, past the cooldown, the project's CI green, the lockfile diff clean. Those can become an everkeep PR that merges under the rules. Majors and anything breaking escalate as an issue or a draft PR with the evidence (changelog, breaking changes, what the repo uses).

Before escalating a major, write the what-will-break block into the escalation issue or draft PR body: fetch the release notes or migration guide for every version crossed (cite the URL; never list a breaking change from memory), take each removed, renamed or changed-default symbol, search the repo for it (`rg -n`), and list file:line hits per symbol. If no symbol has a hit, that is evidence for a low-risk major, said as such; a symbol you could not check is listed as unchecked. (Method from alla-upgrade-advisor, https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/mcp_ai_agents/dependency_upgrade_advisor, Apache-2.0, written fresh.)

When `KEEP deps` touches a Python manifest, also read it for footguns: a name in the target runtime's `sys.stdlib_module_names` or a redundant backport (typing, enum34, futures, pathlib, dataclasses, configparser, ipaddress, singledispatch, subprocess32, functools32, asyncio) is removed, or guarded with a `python_version` marker if an old runtime is truly supported, never pinned; two different `==` pins for one package are a conflict (ranges are not), settled after checking which dependent wants which; repeated entries are merged. An unpinned entry gets a pin only from the installed or locked version, never from memory. Propose the edit in the PR or issue; do not apply it silently. (Checklist from alla-dep-doctor, https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/agent_skills/dependency-doctor, Apache-2.0, written fresh.)

Prefer letting the configured bot do it: a repo with Dependabot or Renovate configured gets the bump from the bot; everkeep's job there is the cooldown and groups in the bot's config (gaps), not a second PR.

## Toolchain floors (2026-10-13)

| Toolchain | Floor | Dates |
|---|---|---|
| Node | 22, 24, 26 | 20 is end of life; 24 enters maintenance 2026-10-20; 26 becomes LTS 2026-10-28 |
| .NET | 10 | 8 and 9 end 2026-11-10 |
| Unity | 6.3 LTS | 6.0 LTS ends October 2026 |
| GitHub Actions | node24 actions | node20 actions stopped running 2026-09-23 |

endoflife.date API v1 (`https://endoflife.date/api/v1/products/<product>/`) has current cycles; check it before quoting a date older than a month.

Related: builds on [prs.md](prs.md); see also [gaps.md](gaps.md).
