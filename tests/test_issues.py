"""Open issues: whose turn it is, the time to a first answer, the GitHub adapter's reading of them (canned replies)
and the digest. Invented data."""

import json
import unittest
from unittest import mock

from everkeep import issues as I
from everkeep.providers.base import RateLimited, RepoId
from everkeep.providers.github import GitHubProvider
from everkeep.util import EverkeepError, parse_time

TODAY = parse_time("2026-11-30T00:00:00Z")


def at(day):
    return f"2026-11-{day:02d}T00:00:00Z"


def says(day, who, kind="other"):
    return {"at": at(day), "author": who, "kind": kind}


def issue(n, created, author="reporter", comments=(), **more):
    return {"number": n, "title": f"issue {n}", "url": f"https://x/{n}", "created": at(created), "closed": None,
            "closed_by": None, "author": author, "author_kind": "human", "comments": list(comments), "prs": [], **more}


def raw(open_=(), recent=(), **more):
    return {"enabled": True, "open_total": len(open_), "open": list(open_), "recent": list(recent), "opened_90": 0,
            "closed_90": 0, **more}


class Turn(unittest.TestCase):
    def state(self, i, me="Owner"):
        state, since = I.turn(i, me)
        return state, since.day

    def test_nobody_answered(self):
        self.assertEqual(self.state(issue(1, 2)), ("no answer", 2))

    def test_what_is_no_answer(self):
        """A collaborator's own follow-up, a bystander and a bot: seen on a real repository, where counting comments
        by accounts with write access called such an issue answered."""
        self.assertEqual(self.state(issue(1, 2, "colleague", [says(5, "colleague", "maintainer")])), ("no answer", 2))
        self.assertEqual(self.state(issue(1, 2, comments=[says(5, "passer-by"), says(6, "helper", "bot")])), ("no answer", 2))

    def test_the_last_word_decides(self):
        ours = says(5, "owner", "maintainer")
        self.assertEqual(self.state(issue(1, 2, comments=[ours])), ("theirs", 5))
        self.assertEqual(self.state(issue(1, 2, comments=[says(9, "reporter"), ours, says(7, "Reporter")])), ("reply waits", 7))
        self.assertEqual(self.state(issue(1, 2, comments=[ours, says(7, "passer-by")])), ("theirs", 5))

    def test_your_own_issue_waits_only_when_somebody_spoke_after_you(self):
        self.assertEqual(self.state(issue(1, 2, "owner")), ("own", 2))
        self.assertEqual(self.state(issue(1, 2, "owner", [says(4, "reporter"), says(5, "owner", "maintainer")])), ("own", 5))
        self.assertEqual(self.state(issue(1, 2, "owner", [says(4, "reporter")])), ("reply waits", 4))
        self.assertEqual(self.state(issue(1, 2, "owner", [says(4, "stale", "bot")])), ("own", 2))


class FirstAnswer(unittest.TestCase):
    def test_closing_counts_as_an_answer_only_from_a_maintainer(self):
        def closed(by):
            return I.first_answer(issue(1, 1, closed=at(4), closed_by=by), TODAY)
        self.assertEqual(closed("maintainer"), (3.0, True))
        self.assertEqual(closed("bot"), (3.0, False))
        self.assertIsNone(closed("author"))
        self.assertEqual(I.first_answer(issue(1, 1), TODAY), (29.0, False))
        twice = [says(9, "owner", "maintainer"), says(3, "owner", "maintainer")]
        self.assertEqual(I.first_answer(issue(1, 1, comments=twice, closed=at(10), closed_by="maintainer"), TODAY), (2.0, True))

    def test_issues_still_waiting_move_the_median(self):
        self.assertEqual(I.median_wait([(1, True), (2, True), (3, True), (4, True)]), 2)
        self.assertEqual(I.median_wait([(1, True), (2, True), (3, True), (30, False), (40, False)]), 3)
        self.assertIsNone(I.median_wait([(1, True), (2, True)] + [(30, False)] * 10))
        self.assertEqual(I.median_wait([(0.1, False), (1, True), (2, True)]), 1)  # opened today: says nothing yet
        self.assertIsNone(I.median_wait([(1, False), (1, False), (1, True), (5, False)]))  # one of four, all on one day
        self.assertIsNone(I.median_wait([]))


class Compute(unittest.TestCase):
    def test_rows_counts_and_line(self):
        ours = says(5, "owner", "maintainer")
        open_ = [issue(3, 20), issue(1, 2, prs=[(8, "MERGED"), (9, "OPEN"), (7, "CLOSED")]), issue(4, 3, comments=[ours]),
                 issue(5, 3, "owner"), issue(6, 3, "renovate", author_kind="bot")]
        d = I.compute(raw(open_, open_, open_total=40, opened_90=3, closed_90=1), "owner", TODAY)
        self.assertEqual([(r["number"], r["days"]) for r in d["rows"]], [(1, 28), (3, 10)])
        self.assertEqual((d["theirs"], d["own"], d["bots"], d["asked"], d["answered"], d["median_days"]), (1, 1, 1, 3, 1, None))
        line = I.line(d)
        for text in ("40 open, 2 waiting for you (longest 28 d), from the 5 oldest", "1 of 3 from others in a year",
                     "3 opened, 1 closed"):
            self.assertIn(text, line)
        self.assertEqual(I.note(d["rows"][0]), "merged #8 names it: done?; open PR #9")
        self.assertEqual(I.note({"prs": [], "cut": True}), "long thread, only its last comments were read")
        self.assertIn("| https://x/1 | no answer | 28 |", I.render({"repo": "github:o/r", **d}))

    def test_many_repositories_longest_wait_first(self):
        def repo(name, *open_):
            return {"repo": name, **I.compute(raw(open_), "owner", TODAY)}
        md = I.render_all([repo("b", issue(3, 20)), repo("quiet"), repo("a", issue(1, 2)), {"repo": "gone", "error": "HTTP 502"}])
        self.assertLess(md.index("## a"), md.index("## b"))
        self.assertIn("## gone\n\nnot checked: HTTP 502", md)
        self.assertIn("Nothing waits for you in 1 of 4 repositories.", md)
        self.assertNotIn("quiet", md)
        self.assertIn("## quiet", I.render_all([repo("quiet")]))

    def test_one_repository_without_an_answer_is_named(self):
        entry = {"id": "github:o/r", "repo": mock.Mock()}
        for error, raised in ((EverkeepError("HTTP 502"), None), (RateLimited("slow down"), RateLimited)):
            p = mock.Mock(**{"issues.side_effect": error})
            with mock.patch.object(I, "get_provider", return_value=p):
                if raised:
                    self.assertRaises(raised, I.audit, entry, mock.Mock())
                else:
                    self.assertEqual(I.audit(entry, mock.Mock()), {"repo": "github:o/r", "error": "HTTP 502"})

    def test_a_median_needs_five_issues(self):
        asked = [issue(n, 1, comments=[says(1 + n, "owner", "maintainer")]) for n in range(1, 6)]
        self.assertIsNone(I.compute(raw([], asked[:4]), "owner", TODAY)["median_days"])
        d = I.compute(raw([], asked), "owner", TODAY)
        self.assertEqual(d["median_days"], 3)
        self.assertIn("5 of 5 from others in a year were answered, half within 3 d", I.line(d))

    def test_a_busy_repository_says_how_far_it_looked(self):
        busy = [issue(n, 20, comments=[says(21, "owner", "maintainer")]) for n in range(100)]
        self.assertIn("100 of 100 from others in the newest 100 issues were answered", I.line(I.compute(raw([], busy), "owner", TODAY)))
        busy[-1]["created"] = "2025-01-01T00:00:00Z"
        self.assertIn("99 of 99 from others in a year", I.line(I.compute(raw([], busy), "owner", TODAY)))

    def test_only_the_last_year_counts(self):
        old = issue(1, 2) | {"created": "2025-10-01T00:00:00Z"}
        self.assertEqual(I.compute(raw([old], [old]), "owner", TODAY)["asked"], 0)

    def test_nothing_open_and_issues_off(self):
        self.assertEqual(I.line(I.compute(raw(), "owner", TODAY)), "0 open, 0 waiting for you")
        self.assertEqual(I.line(I.compute(raw(enabled=False), "owner", TODAY)), "issues are switched off")


def gh_issue(n, login="reporter", kind="User", comments=(), timeline=(), closed=None):
    return {"number": n, "title": "t", "url": f"https://x/{n}", "createdAt": at(1), "closedAt": closed,
            "author": {"login": login, "__typename": kind} if login else None,
            "comments": {"nodes": [{"createdAt": at(2), "authorAssociation": a, "author": w} for w, a in comments]},
            "timelineItems": {"nodes": list(timeline)}}


class GitHub(unittest.TestCase):
    def ask(self, replies):
        p = GitHubProvider()
        self.sent = []

        def gh(args, input_text=None, write=False):
            self.assertFalse(write)
            self.sent.append(json.loads(input_text)["variables"])
            return json.dumps({"data": replies[len(self.sent) - 1]})
        with mock.patch.object(p, "whoami", return_value="owner"), mock.patch.object(p, "_gh", side_effect=gh):
            return p.issues(RepoId("github", "o/r"))

    @staticmethod
    def part(nodes, cursor=None, **more):
        return {"nodes": nodes, "pageInfo": {"hasNextPage": bool(cursor), "endCursor": cursor}, **more}

    def test_people_bots_closers_and_pull_requests(self):
        user = {"login": "owner", "__typename": "User"}
        pr = {"number": 7, "state": "MERGED", "repository": {"nameWithOwner": "o/r"}}
        one = gh_issue(1, comments=[(user, "OWNER"), ({"login": "ci-robot", "__typename": "User"}, "MEMBER"), (None, "NONE")],
                       timeline=[{"source": pr}, {"source": {**pr, "repository": {"nameWithOwner": "fork/r"}, "number": 9}}, {"source": {}}])
        shut = [gh_issue(n, closed=at(3), timeline=[{"actor": a}]) for n, a in
                ((2, user), (3, {"login": "reporter", "__typename": "User"}), (4, {"login": "stale", "__typename": "Bot"}), (5, None))]
        d = self.ask([{"repository": {"hasIssuesEnabled": True, "open": self.part([one], totalCount=1), "recent": self.part([one] + shut)},
                       "opened": {"issueCount": 5}, "closed": {"issueCount": 4}}])
        self.assertEqual([c["kind"] for c in d["open"][0]["comments"]], ["maintainer", "bot", "other"])
        self.assertEqual(d["open"][0]["prs"], [(7, "MERGED")])
        self.assertFalse(d["open"][0]["cut"])
        long = self.part([{**one, "comments": {**one["comments"], "totalCount": 60}}], totalCount=1)
        self.assertTrue(self.ask([{"repository": {"hasIssuesEnabled": True, "open": long, "recent": self.part([])},
                                   "opened": {"issueCount": 0}, "closed": {"issueCount": 0}}])["open"][0]["cut"])
        self.assertEqual([i["closed_by"] for i in d["recent"]], [None, "maintainer", "author", "bot", "maintainer"])
        self.assertEqual((d["opened_90"], d["closed_90"]), (5, 4))
        self.assertIn("-author:owner", self.sent[0]["opened"])

    def test_pages_until_a_hundred_each(self):
        first = {"repository": {"hasIssuesEnabled": True, "open": self.part([gh_issue(1)], "c1", totalCount=2), "recent": self.part([gh_issue(2)])},
                 "opened": {"issueCount": 0}, "closed": {"issueCount": 0}}
        d = self.ask([first, {"repository": {"open": self.part([gh_issue(2)], totalCount=2)}}])
        self.assertEqual([i["number"] for i in d["open"]], [1, 2])
        self.assertEqual([(v["from"], v["o"], v["r"], v["n"]) for v in self.sent], [(None, True, True, True), ("c1", True, False, False)])

    def test_paging_stops(self):
        more = {"repository": {"hasIssuesEnabled": True, "open": self.part([gh_issue(1)] * 25, "c", totalCount=900), "recent": self.part([])},
                "opened": {"issueCount": 0}, "closed": {"issueCount": 0}}
        d = self.ask([more] * 9)
        self.assertEqual((len(d["open"]), len(self.sent), d["open_total"]), (100, 4, 900))


if __name__ == "__main__":
    unittest.main()
