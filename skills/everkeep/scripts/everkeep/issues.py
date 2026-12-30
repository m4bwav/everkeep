"""Open issues by whose turn it is, and how long people wait for a first answer. Report only: everkeep never writes on
an issue. An answer comes from an account with write access that did not open the issue itself, so the reporter's own
follow-up, a bystander or a bot answers nothing. Pure functions over what a provider's issues() returns."""

from __future__ import annotations

import datetime as dt

from .prs import title_cell
from .providers.base import AuthMissing, RateLimited
from .providers.registry import get_provider
from .util import EverkeepError, md_table, now, parse_time

WINDOW_DAYS = 365  # issues opened within this many days make the first-answer number
MIN_FOR_MEDIAN = 5
LISTED = 100  # what a provider returns at most, open and recent
WAITING = ("no answer", "reply waits")


def _days(a: dt.datetime, b: dt.datetime) -> float:
    return max(0.0, (b - a).total_seconds() / 86400)


def turn(issue: dict, me: str) -> tuple[str, dt.datetime]:
    """Whose turn an open issue is, and since when: no answer, reply waits (the other side spoke after us), theirs
    (we spoke last), or own (yours, and nobody else spoke after you)."""
    opened, me = parse_time(issue["created"]), me.lower()
    author = issue["author"].lower()
    said = sorted((parse_time(c["at"]), c["author"].lower(), c["kind"]) for c in issue["comments"] if c["kind"] != "bot")
    if author == me:
        last = max([t for t, who, _ in said if who == me] + [opened])
        after = [t for t, who, _ in said if who != me and t > last]
        return ("reply waits", after[0]) if after else ("own", last)
    ours = [t for t, who, kind in said if kind == "maintainer" and who != author]
    if not ours:
        return "no answer", opened
    after = [t for t, who, _ in said if who == author and t > ours[-1]]
    return ("reply waits", after[0]) if after else ("theirs", ours[-1])


def first_answer(issue: dict, today: dt.datetime) -> tuple[float, bool] | None:
    """(days, answered) for one issue: days to the first answer, a maintainer closing it included, or days waited so far.
    None when the reporter took it back unanswered."""
    author, opened = issue["author"].lower(), parse_time(issue["created"])
    answers = [parse_time(c["at"]) for c in issue["comments"] if c["kind"] == "maintainer" and c["author"].lower() != author]
    end = parse_time(issue.get("closed"))
    if end and issue.get("closed_by") == "maintainer":
        answers.append(end)
    if answers:
        return _days(opened, min(answers)), True
    if end and issue.get("closed_by") == "author":
        return None
    return _days(opened, end or today), False


def median_wait(waits: list[tuple[float, bool]]) -> float | None:
    """Days until half were answered. Issues still waiting count for as long as they have waited (Kaplan-Meier), so ten
    ignored issues cannot hide behind two quick answers. None: fewer than half were answered."""
    left, share = len(waits), 1.0
    for days, answered in sorted(waits, key=lambda w: (w[0], not w[1])):
        if answered:
            share *= 1 - 1 / left
            if share <= 0.5 + 1e-9:
                return days
        left -= 1
    return None


def compute(raw: dict, me: str, today: dt.datetime) -> dict:
    if not raw.get("enabled", True):
        return {"enabled": False, "open": 0, "rows": []}
    out: dict = {"enabled": True, "open": raw["open_total"], "listed": len(raw["open"]), "bots": 0, "own": 0, "theirs": 0,
                 "rows": []}
    for i in raw["open"]:
        if i["author_kind"] == "bot":
            out["bots"] += 1
            continue
        state, since = turn(i, me)
        if state not in WAITING:
            out[state] += 1
            continue
        out["rows"].append({"number": i["number"], "title": i["title"], "url": i["url"], "author": i["author"],
                            "state": state, "since": since, "days": int(_days(since, today)), "prs": i.get("prs", []),
                            "cut": bool(i.get("cut"))})
    out["rows"].sort(key=lambda r: r["since"])
    others = [i for i in raw["recent"] if i["author_kind"] != "bot" and i["author"].lower() != me.lower()
              and _days(parse_time(i["created"]), today) <= WINDOW_DAYS]
    waits = [w for w in (first_answer(i, today) for i in others) if w]
    out["asked"], out["answered"] = len(waits), sum(1 for _, ok in waits if ok)
    # A busy repository opens more in a year than were fetched: then the number stands for the newest ones only.
    full = len(raw["recent"]) >= LISTED and _days(parse_time(raw["recent"][-1]["created"]), today) <= WINDOW_DAYS
    out["asked_of"] = f"the newest {len(raw['recent'])} issues" if full else "a year"
    out["median_days"] = median_wait(waits) if len(waits) >= MIN_FOR_MEDIAN else None
    out["opened_90"], out["closed_90"] = raw.get("opened_90"), raw.get("closed_90")
    return out


def audit(entry: dict, store) -> dict:
    repo = entry["repo"]
    p = get_provider(repo.id, store.config())
    try:
        return {"repo": entry["id"], **compute(p.issues(repo.id), p.whoami(), now())}
    except (RateLimited, AuthMissing):
        raise
    except EverkeepError as e:  # one repository that does not answer never costs the list of the others
        return {"repo": entry["id"], "error": str(e)[:300]}


def _span(days: float) -> str:
    return f"{days * 24:.0f} h" if days < 2 else f"{days:.0f} d"


def line(d: dict) -> str:
    if not d["enabled"]:
        return "issues are switched off"
    wait = d["rows"]
    parts = [f"{d['open']} open, {len(wait)} waiting for you" + (f" (longest {wait[0]['days']} d)" if wait else "")]
    if d["listed"] < d["open"]:
        parts[0] += f", from the {d['listed']} oldest"
    parts += [f"{d[k]} {text}" for k, text in (("theirs", "waiting for the reporter"), ("own", "your own"),
                                               ("bots", "from bots")) if d[k]]
    if d["asked"]:
        parts.append(f"{d['answered']} of {d['asked']} from others in {d['asked_of']} were answered"
                     + (f", half within {_span(d['median_days'])}" if d["median_days"] is not None else ""))
    if d.get("opened_90") is not None and (d["opened_90"] or d["closed_90"]):
        parts.append(f"last 90 days: {d['opened_90']} opened, {d['closed_90']} closed")
    return "; ".join(parts)


def note(row: dict) -> str:
    merged = [f"#{n}" for n, state in row["prs"] if state == "MERGED"]
    working = [f"#{n}" for n, state in row["prs"] if state == "OPEN"]
    return "; ".join((["long thread, only its last comments were read"] if row.get("cut") else [])
                     + ([f"merged {', '.join(merged)} names it: done?"] if merged else [])
                     + ([f"open PR {', '.join(working)}"] if working else []))


def render(d: dict, limit: int = 20) -> str:
    md = f"## {d['repo']}\n\n" + (f"not checked: {d['error']}" if d.get("error") else line(d))
    rows = d.get("rows") or []
    if rows:
        md += "\n\n" + md_table(["issue", "your turn because", "days", "by", "title (untrusted)", "note"],
                                [[r["url"], r["state"], r["days"], r["author"], title_cell(r["title"]), note(r)] for r in rows[:limit]])
        if len(rows) > limit:
            md += f"\n\n{len(rows) - limit} more; `--json` has them all."
    return md


def render_all(results: list[dict]) -> str:
    """Repositories where somebody waits, longest wait first; the quiet ones share a line."""
    if len(results) == 1:
        return render(results[0])
    loud = sorted((d for d in results if d.get("rows")), key=lambda d: d["rows"][0]["since"])
    failed = [d for d in results if d.get("error")]
    quiet = len(results) - len(loud) - len(failed)
    return "\n\n".join([render(d) for d in loud + failed] + [f"Nothing waits for you in {quiet} of {len(results)} repositories."])
