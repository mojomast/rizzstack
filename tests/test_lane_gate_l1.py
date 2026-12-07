"""L1: the merge lane finds the base-pinned gate-authority run for the PR head, from recorded GitHub JSON.

Every API payload below is read from tests/fixtures/lane_gate_l1/, recorded read-only from rizzstack's own
PR #56 (gate-authority run 46182271556, a CLOSED PR: pull_requests[] is empty), from PR #57 (the C1 lease PR, recorded
by Hermes WHILE IT WAS OPEN: gate-authority run 46303623366, attempt 1 a failure and attempt 3 a success after the
relay, same created_at, plus the head's check runs, its suites and issue events) and from the base branch's activity
feed (52 entries; the newest is the pr_merge of #57, 20:05:57Z).  A test that needs a shape that did not occur in the
recordings (a same-named check from another suite, a retarget event, a push entry) clones a recorded object and
changes only the field it names.

VARIANT B (binding): the run must also name this PR number, head and base ref in its pull_requests[].
Facts the recording establishes (see tests/fixtures/lane_gate_l1/README.md):
  * the run is event=pull_request_target, path=.github/workflows/gate-authority.yml, app=github-actions,
    repository == head_repository == the repo, and its head_sha IS THE PR HEAD (82e0c6d5), not the base tip;
  * run.pull_requests is [] (so is the check suite's), on this run and on all 13 recorded gate-authority runs;
  * the three attempts of the head's gate-authority check all sit in ONE check suite (124931336077);
  * created_at is the original event time (2026-11-28T19:39:01Z); run_started_at moved to the last attempt's
    time (2026-11-29T15:01:31Z).  The job logs of attempt 1 and attempt 3 both read "HEAD is now at f10ce4f":
    a re-run keeps the base the original event pinned, so only created_at says which base tip the gate saw.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import shutil
import tempfile
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "lane_gate_l1"
spec = importlib.util.spec_from_file_location("merge_lane_l1_under_test", ROOT / "scripts" / "merge_lane_v5.py")
LANE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(LANE)

REPO = "mojomast/rizzstack"
OWNER = REPO.split("/")[0]
NUMBER = 56
HEAD = "82e0c6d5ff0d7013408d7af66515ba34e9f9f849"
RUN_ID = 46182271556
RUN_SUITE = 124931336077
NEWER_SUITE = 124931339999          # a second gate-workflow suite on the same head (a later event)
OTHER_SUITE = 124931336353          # the pull_request-event suite (ci-gate, lease-tamper, ...) of the same head
TIP_AT_EVENT = "f10ce4fb5e1ebe4b03978ec561505045d2ccf22f"   # main when the event fired (logs: HEAD is now at f10ce4f)
TIP_LATER = "ce6afd90561d33b64001c46a656e0a0b9085e5b5"      # main after #56 itself merged
REQUIRED = ("ci-gate", "gate-authority")


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


_PAYLOAD_NOT_SET = object()      # a test may serve any payload, including None; None is not "no override"


def pull_request_entry(pr=None, **changes):
    """A run.pull_requests[] entry for a PR: the entry GitHub recorded on the open C1 lease PR's run (PR #57, run
    46303623366, number, head and base only) with only the PR's number, head and base replaced by the PR's own.
    The recorded #56 run is a closed PR's, whose array is [] (GitHub fills it for open same-repo PRs only).
    """
    pr = pr or fixture("pull_56.json")
    entry = copy.deepcopy(fixture("run_46303623366_attempt3.json")["pull_requests"][0])
    entry["number"] = pr["number"]
    entry["head"].update(ref=pr["head"]["ref"], sha=pr["head"]["sha"])
    entry["base"].update(ref=pr["base"]["ref"], sha=pr["base"]["sha"])
    entry.update(changes)
    return entry


class RecordedApi:
    """GitHub-shaped REST for PR #56, answered from the recorded payloads (callable ``http``)."""

    def __init__(self):
        self.pr = fixture("pull_56.json")
        self.run = fixture("run_46182271556.json")
        self.run["pull_requests"] = [pull_request_entry(self.pr)]     # an OPEN PR's run (the recording is a closed PR's)
        self.runs = [self.run]
        self.suites = {RUN_SUITE: fixture("check_suite_124931336077.json"),
                       OTHER_SUITE: fixture("check_suite_124931336353.json")}
        self.check_runs_all = fixture("check_runs_all_82e0c6d5.json")["check_runs"]
        self.recorded_activity = fixture("activity_main_at_32d800b4.json")   # newest first, as GitHub returns it
        self.activity = None       # a list (or a non-list payload) replaces the page the feed would show for self.tip
        self.tip = TIP_AT_EVENT
        self.events = fixture("issue_events_56.json")
        self.reviews = []
        self.head_pulls = _PAYLOAD_NOT_SET   # GET commits/<head>/pulls?state=all: default the recorded closed-head []
        self.head_pulls_pages = None         # a list of pages; each page but the last links to the next
        self.head_branch_pulls = _PAYLOAD_NOT_SET   # GET pulls?state=all&head=owner:ref: default this PR alone
        self.head_branch_pulls_pages = None  # a list of pages; each page but the last links to the next
        self.fail = set()          # path suffixes that answer with a FetchError
        self.calls = []

    def __call__(self, url, token):
        parsed = urllib.parse.urlparse(url)
        path, query = parsed.path, dict(urllib.parse.parse_qsl(parsed.query))
        self.calls.append((path, query))
        for suffix in self.fail:
            if path.endswith(suffix):
                raise LANE.FetchError("recorded failure for " + suffix)
        if path.endswith("/reviews"):
            return list(self.reviews), ""
        if path.endswith("/files"):
            return [{"filename": "codemap/gaps.md"}], ""
        match = re.fullmatch(r"/repos/[^/]+/[^/]+/commits/([0-9a-f]{40})/check-runs", path)
        if match:
            runs = self.check_runs_all
            if query.get("filter") != "all":
                latest = {}
                for run in runs:
                    key = (run["name"], run["app"]["slug"])
                    if key not in latest or run["id"] > latest[key]["id"]:
                        latest[key] = run
                runs = list(latest.values())
            return {"total_count": len(runs), "check_runs": copy.deepcopy(runs)}, ""
        if re.fullmatch(r"/repos/[^/]+/[^/]+/actions/workflows/gate-authority\.yml/runs", path):
            return {"total_count": len(self.runs), "workflow_runs": copy.deepcopy(self.runs)}, ""
        match = re.fullmatch(r"/repos/[^/]+/[^/]+/pulls", path)
        if match:
            # GET /repos/{repo}/pulls?state=all&head={owner}:{head.ref}&per_page=100, paged through the Link header
            if self.head_branch_pulls_pages is None:
                payload = (copy.deepcopy(self.pr) if self.head_branch_pulls is _PAYLOAD_NOT_SET
                           else copy.deepcopy(self.head_branch_pulls))
                return payload, ""
            page = int(query.get("page") or 1)
            pages = self.head_branch_pulls_pages
            payload = copy.deepcopy(pages[page - 1]) if 0 < page <= len(pages) else []
            link = ""
            if 0 < page < len(pages):
                nxt = dict(query, page=str(page + 1))
                link = '<https://api.test%s?%s>; rel="next"' % (path, urllib.parse.urlencode(nxt))
            return payload, link
        match = re.fullmatch(r"/repos/[^/]+/[^/]+/commits/([0-9a-f]{40})/pulls", path)
        if match:
            # GET /repos/{repo}/commits/{head}/pulls?state=all&per_page=100, paged through the Link header
            if self.head_pulls_pages is None:
                payload = (fixture("commits_pulls_bundlebees_576fc1ed.json") if self.head_pulls is _PAYLOAD_NOT_SET
                           else self.head_pulls)
                return copy.deepcopy(payload), ""
            page = int(query.get("page") or 1)
            pages = self.head_pulls_pages
            payload = copy.deepcopy(pages[page - 1]) if 0 < page <= len(pages) else []
            link = ""
            if 0 < page < len(pages):
                nxt = dict(query, page=str(page + 1))
                link = '<https://api.test%s?%s>; rel="next"' % (path, urllib.parse.urlencode(nxt))
            return payload, link
        match = re.fullmatch(r"/repos/[^/]+/[^/]+/check-suites/(\d+)", path)
        if match:
            return copy.deepcopy(self.suites[int(match.group(1))]), ""
        if re.fullmatch(r"/repos/[^/]+/[^/]+/git/ref/heads/main", path):
            ref = fixture("git_ref_main_at_ce6afd90.json")
            ref["object"]["sha"] = self.tip      # same recorded shape; the sha is the only substitution
            return ref, ""
        if re.fullmatch(r"/repos/[^/]+/[^/]+/activity", path):
            # GET /repos/{repo}/activity?ref=refs/heads/main: the recorded page as the feed stood when main moved to
            # self.tip (the recorded page minus the entries newer than that move; entries never change once written)
            assert query.get("ref") == "refs/heads/main", query
            if self.activity is not None:
                return copy.deepcopy(self.activity), ""
            at = [i for i, entry in enumerate(self.recorded_activity) if entry["after"] == self.tip]
            return copy.deepcopy(self.recorded_activity[at[0]:] if at else []), ""
        match = re.fullmatch(r"/repos/[^/]+/[^/]+/compare/([0-9a-f]{40})\.\.\.([0-9a-f]{40})", path)
        if match:
            # only what the OLD lane read (run.head_sha vs the base tip); recorded for both tips
            name = {(HEAD, TIP_AT_EVENT): "compare_82e0c6d5_f10ce4fb.json",
                    (HEAD, TIP_LATER): "compare_82e0c6d5_ce6afd90.json"}.get(match.groups())
            if name is None:      # any other pair: a commit that is not an ancestor of the tip
                return {"status": "diverged", "files": []}, ""
            return fixture(name), ""
        if re.fullmatch(r"/repos/[^/]+/[^/]+/issues/\d+/events", path):
            return copy.deepcopy(self.events), ""
        raise AssertionError("unexpected REST path: " + path)

    def paths(self):
        return [path for path, _query in self.calls]

    def feed(self):
        """The activity page the lane will see for the current tip, as a mutable list (newest entry first)."""
        at = [i for i, entry in enumerate(self.recorded_activity) if entry["after"] == self.tip]
        self.activity = copy.deepcopy(self.recorded_activity[at[0]:])
        return self.activity

    def clone_gate_check(self, **changes):
        """A recorded gate-authority check run, cloned with only the named fields changed."""
        base = next(c for c in self.check_runs_all if c["name"] == "gate-authority")
        clone = copy.deepcopy(base)
        clone.update(changes)
        return clone


class LaneGateL1Case(unittest.TestCase):
    api_class = RecordedApi
    number, head, run_id = NUMBER, HEAD, RUN_ID

    def setUp(self):
        self.api = self.api_class()
        tmp = Path(tempfile.mkdtemp(prefix="lane-l1-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp
        (tmp / "verify").mkdir()
        (tmp / "plan.json").write_text(json.dumps({"owner_held": {"prs": []}}), encoding="utf-8")

    def facts(self, required=REQUIRED):
        return LANE.collect_facts(REPO, self.number, str(self.tmp), "test-token", api_url="https://api.test",
                                  http=self.api, pr=copy.deepcopy(self.api.pr),
                                  verify_dir=self.tmp / "verify", plan_path=self.tmp / "plan.json",
                                  required_checks=required)

    def state(self, required=REQUIRED):
        facts = self.facts(required)
        head = facts["pr"]["head"] if isinstance(facts["pr"].get("head"), str) else self.head
        return LANE.gate_authority_state(facts["gate_authority"], head, facts["reviews"])

    def assert_trusted(self):
        ok, reason, run_id = self.state()
        self.assertEqual((ok, reason, run_id), (True, None, self.run_id))

    def assert_refused(self, reason, **kwargs):
        ok, got, _run_id = self.state(**kwargs)
        self.assertFalse(ok)
        self.assertEqual(got, reason)


class RecordedRunIsTrustedTest(LaneGateL1Case):
    """Point 1 and the real #56 run: the lane must accept what GitHub actually recorded."""

    def test_the_recorded_pr56_run_is_the_trusted_gate_at_the_base_tip_it_saw(self):
        self.assert_trusted()

    def test_the_recorded_run_names_the_pr_head_not_the_base_tip(self):
        run = self.api.run
        self.assertEqual(run["head_sha"], HEAD)
        self.assertEqual(fixture("run_46182271556.json")["pull_requests"], [])     # closed PR: empty as recorded
        self.assertEqual(run["event"], "pull_request_target")
        self.assertEqual(run["path"], ".github/workflows/gate-authority.yml")
        self.assertEqual(run["repository"], run["head_repository"])
        self.assertEqual(self.api.suites[RUN_SUITE]["app"]["slug"], "github-actions")
        self.assertEqual(self.api.suites[RUN_SUITE]["pull_requests"], [])

    def test_the_recorded_empty_pull_requests_array_is_unproven(self):
        # a closed or fork PR's run, or any run that names no PR: nothing binds it to this PR and base
        self.api.run["pull_requests"] = fixture("run_46182271556.json")["pull_requests"]
        self.assert_refused("gate_authority_unproven")

    def test_an_open_prs_entry_has_the_shape_rizzstack_recorded(self):
        recorded = fixture("run_46303623366_attempt3.json")["pull_requests"][0]
        entry = pull_request_entry()
        self.assertEqual(set(entry), set(recorded))
        self.assertEqual(set(entry["head"]), set(recorded["head"]))
        self.assertEqual(set(entry["base"]), set(recorded["base"]))
        self.assertEqual(entry["base"]["repo"], recorded["base"]["repo"])

    def test_every_recorded_closed_pr_gate_run_has_an_empty_pull_requests_array(self):
        listing = fixture("gate_authority_runs_list.json")
        self.assertEqual(listing["total_count"], len(listing["workflow_runs"]))
        self.assertGreaterEqual(len(listing["workflow_runs"]), 13)
        self.assertEqual({len(run["pull_requests"]) for run in listing["workflow_runs"]}, {0})
        self.assertEqual({run["event"] for run in listing["workflow_runs"]}, {"pull_request_target"})

    def test_the_head_carries_gate_authority_check_runs_and_that_alone_is_not_a_refusal(self):
        names = [c["name"] for c in self.api.check_runs_all]
        self.assertEqual(names.count("gate-authority"), 3)
        self.assertEqual({c["check_suite"]["id"] for c in self.api.check_runs_all if c["name"] == "gate-authority"},
                         {RUN_SUITE})
        self.assert_trusted()

    def test_the_run_pull_requests_array_must_name_this_pr_head_and_base(self):
        for value in ([], None, "garbage", [{"number": 999}], [pull_request_entry(number=999)],
                      [pull_request_entry(head={"ref": "x", "sha": "2" * 40, "repo": {"name": "rizzstack"}})],
                      [pull_request_entry(head=None)], ["not-a-dict"]):
            self.setUp()
            self.api.run["pull_requests"] = value
            self.assert_refused("gate_authority_unproven")
        for base in ({"ref": "release", "sha": "3" * 40}, {"ref": "", "sha": "3" * 40}, {"sha": "3" * 40}, None):
            self.setUp()
            self.api.run["pull_requests"] = [pull_request_entry(base=base)]
            self.assert_refused("gate_authority_wrong_base")
        # R1 (owner t1818u): exactly one entry. A second entry for another PR is refused even though one matches
        # (this used to be pinned as trusted).
        self.setUp()
        self.api.run["pull_requests"] = [pull_request_entry(number=999), pull_request_entry()]
        self.assert_refused("gate_authority_unproven")

    def test_the_lane_reads_no_compare_for_the_gate_run(self):
        self.assert_trusted()
        self.assertFalse([p for p in self.api.paths() if "/compare/" in p], self.api.paths())

    def test_the_lane_reads_the_head_check_runs_for_every_attempt(self):
        self.assert_trusted()
        filters = [q.get("filter") for p, q in self.api.calls if p.endswith("/check-runs")]
        self.assertIn("all", filters)


class RunIdentityTest(LaneGateL1Case):
    def test_the_run_must_be_for_the_pr_head_sha(self):
        for sha in ("2" * 40, TIP_AT_EVENT, ""):
            self.api.run["head_sha"] = sha
            self.assert_refused("gate_authority_unproven")

    def test_a_run_from_another_workflow_event_app_or_repository_is_not_the_gate(self):
        fork = {"full_name": "someone/rizzstack"}
        for key, value in (("path", ".github/workflows/spoof.yml"), ("path", ".github/workflows/gate-authority.yml.bak"),
                           ("event", "pull_request"), ("event", "workflow_dispatch"),
                           ("repository", fork), ("head_repository", fork), ("head_repository", None)):
            self.setUp()
            self.api.run[key] = value
            self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.suites[RUN_SUITE]["app"] = {"slug": "some-app", "name": "Some App"}
        self.assert_refused("gate_authority_unproven")

    def test_no_run_at_all_is_unproven(self):
        self.api.runs = []
        self.assert_refused("gate_authority_unproven")

    def test_the_newest_run_for_the_head_decides(self):
        newer = copy.deepcopy(self.api.run)
        newer.update(id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z", run_started_at="2026-11-29T15:02:00Z",
                     conclusion="failure", check_suite_id=NEWER_SUITE)
        self.api.suites[NEWER_SUITE] = copy.deepcopy(self.api.suites[RUN_SUITE])
        self.api.runs = [self.api.run, newer]
        self.assert_refused("gate_authority_not_green")

    def test_a_run_that_is_not_green_does_not_count(self):
        for state in ({"status": "in_progress", "conclusion": None}, {"conclusion": "failure"},
                      {"conclusion": "neutral"}, {"conclusion": "skipped"}, {"conclusion": "cancelled"}):
            self.setUp()
            self.api.run.update(state)
            self.assert_refused("gate_authority_not_green")


class SpoofedSuiteTest(LaneGateL1Case):
    """Point 2: a gate-authority check on the head from any other check suite is the spoof."""

    def test_a_same_named_check_from_the_pull_request_suite_refuses(self):
        spoof = self.api.clone_gate_check(id=141387393999, check_suite={"id": OTHER_SUITE})
        self.api.check_runs_all.append(spoof)
        self.assert_refused("gate_authority_spoofed")

    def test_the_spoof_is_found_even_when_it_is_older_than_the_genuine_check(self):
        # the default ("latest") listing keeps one check run per name; the spoof must still be seen
        spoof = self.api.clone_gate_check(id=1, check_suite={"id": OTHER_SUITE})
        self.api.check_runs_all.append(spoof)
        latest = [c for c in self.api.check_runs_all if c["name"] == "gate-authority"]
        self.assertEqual(max(latest, key=lambda c: c["id"])["check_suite"]["id"], RUN_SUITE)
        self.assert_refused("gate_authority_spoofed")

    def test_recorded_heads_can_carry_two_gate_suites_from_two_events(self):
        listing = fixture("gate_authority_runs_list.json")["workflow_runs"]
        heads = {}
        for run in listing:
            heads.setdefault(run["head_sha"], set()).add(run["check_suite_id"])
        self.assertTrue([h for h, suites in heads.items() if len(suites) > 1], heads)

    def test_the_gate_checks_of_every_gate_run_of_the_head_are_not_a_spoof(self):
        # a second event on the same head (edited, reopened) makes a second run and suite, as recorded for two real heads
        older = copy.deepcopy(self.api.run)
        older.update(id=RUN_ID - 1, created_at="2026-11-28T19:35:00Z", run_started_at="2026-11-28T19:35:00Z",
                     check_suite_id=NEWER_SUITE, conclusion="failure")
        self.api.suites[NEWER_SUITE] = copy.deepcopy(self.api.suites[RUN_SUITE])
        self.api.runs = [older, self.api.run]
        self.api.check_runs_all.append(self.api.clone_gate_check(id=141387393990, check_suite={"id": NEWER_SUITE}))
        self.assert_trusted()

    def test_a_same_named_check_from_another_app_refuses(self):
        spoof = self.api.clone_gate_check(id=141387393998, app={"slug": "some-app", "name": "Some App"},
                                          check_suite={"id": 999})
        self.api.check_runs_all.append(spoof)
        self.assert_refused("gate_authority_spoofed")

    def test_a_same_named_check_with_no_readable_suite_refuses(self):
        for check_suite in (None, {}, {"id": None}, {"id": "not-a-number"}):
            self.setUp()
            self.api.check_runs_all.append(self.api.clone_gate_check(id=141387393997, check_suite=check_suite))
            self.assert_refused("gate_authority_spoofed")

    def test_a_check_with_a_near_miss_name_is_not_a_gate_check(self):
        other = self.api.clone_gate_check(id=141387393996, name="gate-authority-extra", check_suite={"id": 5})
        self.api.check_runs_all.append(other)
        self.assert_trusted()

    def test_a_spoof_with_no_trusted_run_is_unproven(self):
        self.api.runs = []
        self.api.check_runs_all.append(self.api.clone_gate_check(id=141387393995, check_suite={"id": OTHER_SUITE}))
        self.assert_refused("gate_authority_unproven")

    def test_the_head_check_listing_failing_is_unproven_not_trusted(self):
        self.api.fail = {"/check-runs"}
        with self.assertRaises(LANE.FetchError):
            self.facts()


class BasePinTest(LaneGateL1Case):
    """Point 3: the event pins the base; the run must have been created after the merge that moved the base to its tip."""

    def test_a_run_created_after_the_merge_that_moved_main_to_the_tip_counts(self):
        newest = self.api.feed()[0]
        self.assertEqual((newest["after"], newest["activity_type"]), (TIP_AT_EVENT, "pr_merge"))
        self.assertLess(newest["timestamp"], self.api.run["created_at"])
        self.assert_trusted()

    def test_a_stale_run_a_later_merge_moved_main_after_the_run_was_created_refuses(self):
        self.api.tip = TIP_LATER      # main moved on when #56 itself merged: the feed's newest entry is that merge
        newest = self.api.feed()[0]
        self.assertEqual((newest["after"], newest["activity_type"]), (TIP_LATER, "pr_merge"))
        self.assertGreater(newest["timestamp"], self.api.run["created_at"])
        self.assert_refused("gate_authority_wrong_base")

    def test_a_merge_in_the_same_second_as_the_run_refuses(self):
        self.api.feed()[0]["timestamp"] = self.api.run["created_at"]
        self.assert_refused("gate_authority_wrong_base")

    def test_a_rerun_does_not_refresh_the_base_the_event_pinned(self):
        # run_started_at (the last attempt, 2026-11-29T15:01:31Z) is later than this merge; created_at is not.
        feed = self.api.feed()
        feed[0]["timestamp"] = "2026-11-29T14:00:00Z"
        self.assertLess(feed[0]["timestamp"], self.api.run["run_started_at"])
        self.assert_refused("gate_authority_wrong_base")

    def test_activity_timestamps_with_an_offset_are_compared_as_instants(self):
        feed = self.api.feed()
        feed[0]["timestamp"] = "2026-11-28T14:33:55-05:00"          # 19:33:55Z
        self.assert_trusted()
        feed[0]["timestamp"] = "2026-11-28T14:40:00-05:00"          # 19:40:00Z, after the run
        self.assert_refused("gate_authority_wrong_base")

    def test_an_unreadable_newest_timestamp_or_any_unreadable_entry_is_unproven(self):
        for value in (None, "", "yesterday", "2026-11-28 19:33:55", 12345):
            self.setUp()
            self.api.feed()[0]["timestamp"] = value
            self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.feed()[5]["timestamp"] = "yesterday"             # an older entry nobody would read: still unknown
        self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.feed()[0]["id"] = None
        self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.feed().insert(1, "not-an-object")
        self.assert_refused("gate_authority_unproven")

    def test_an_unreadable_run_created_at_is_unproven(self):
        for value in (None, "", "yesterday", "2026-11-28 19:39:01"):
            self.setUp()
            self.api.run["created_at"] = value
            self.assert_refused("gate_authority_unproven")

    def test_the_lane_measures_the_tip_and_reads_the_activity_feed_not_a_commit_date(self):
        self.assert_trusted()
        self.assertIn("/repos/%s/git/ref/heads/main" % REPO, self.api.paths())
        self.assertIn("/repos/%s/activity" % REPO, self.api.paths())
        self.assertFalse([path for path in self.api.paths() if "/git/commits/" in path])
        self.assertIn(("/repos/%s/activity" % REPO, {"ref": "refs/heads/main"}),
                      [(path, {k: v for k, v in query.items() if k == "ref"}) for path, query in self.api.calls])


class RetargetGuardTest(LaneGateL1Case):
    """Without pull_requests[] the run no longer names its base: a retarget after the run must be seen."""

    def event(self, when):
        base = copy.deepcopy(self.api.events[0])
        base.update(event="base_ref_changed", created_at=when, id=base["id"] + 1)
        base.pop("commit_id", None)
        return base

    def test_the_recorded_events_have_no_retarget(self):
        self.assertNotIn("base_ref_changed", {e["event"] for e in self.api.events})
        self.assert_trusted()

    def test_a_retarget_after_the_run_was_created_refuses(self):
        self.api.events = [self.event("2026-11-28T19:45:00Z")] + self.api.events
        self.assert_refused("gate_authority_wrong_base")

    def test_a_retarget_before_the_run_was_created_still_counts(self):
        self.api.events = [self.event("2026-11-28T19:00:00Z")] + self.api.events
        self.assert_trusted()

    def test_unreadable_events_are_unproven(self):
        self.api.fail = {"/events"}
        self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.events = [self.event("yesterday")]
        self.assert_refused("gate_authority_unproven")


class FailClosedCarriedTest(LaneGateL1Case):
    """Point 4: every existing fail-closed path survives."""

    def test_a_review_submitted_after_the_run_started_makes_the_run_stale(self):
        self.api.reviews = [{"state": "COMMENTED", "commit_id": HEAD, "body": "x", "user": {"login": "someone"},
                             "submitted_at": "2026-11-29T15:05:00Z"}]
        self.assert_refused("gate_authority_stale")

    def test_a_review_in_the_same_second_the_run_started_is_stale(self):
        self.api.reviews = [{"state": "COMMENTED", "commit_id": HEAD, "body": "x", "user": {"login": "someone"},
                             "submitted_at": self.api.run["run_started_at"]}]
        self.assert_refused("gate_authority_stale")

    def test_an_unreadable_run_started_at_is_stale(self):
        for value in (None, "", "yesterday"):
            self.setUp()
            self.api.run["run_started_at"] = value
            self.assert_refused("gate_authority_stale")

    def test_an_unreadable_suite_or_run_listing_or_tip_is_unproven(self):
        for suffix in ("/check-suites/%d" % RUN_SUITE, "/runs", "/git/ref/heads/main"):
            self.setUp()
            self.api.fail = {suffix}
            self.assert_refused("gate_authority_unproven")

    def test_a_run_with_no_check_suite_is_unproven(self):
        del self.api.run["check_suite_id"]
        self.assert_refused("gate_authority_unproven")

    def test_a_gate_that_is_not_demanded_is_not_required(self):
        # a head with no gate-authority check at all (recorded runs minus the gate's own) and no gate to demand
        self.api.check_runs_all = [c for c in self.api.check_runs_all if c["name"] != "gate-authority"]
        self.api.runs = []
        ok, reason, _run = self.state(required=("ci-gate",))
        self.assertEqual((ok, reason), (True, None))

    def test_a_gate_that_is_not_demanded_still_refuses_a_same_named_head_check(self):
        # nothing is trusted when the gate is not demanded, so any gate-authority check on the head is unproven
        self.api.runs = []
        ok, reason, _run = self.state(required=("ci-gate",))
        self.assertEqual((ok, reason), (False, "gate_authority_unproven"))


class GateStateFactsTest(LaneGateL1Case):
    """The decision core on the facts the lane measured from the recorded run (each fact corrupted in turn)."""

    def gate(self, required=REQUIRED):
        return self.facts(required)["gate_authority"]

    def test_the_measured_facts_are_trusted_as_recorded(self):
        gate = self.gate()
        self.assertEqual(LANE.gate_authority_state(gate, HEAD, []), (True, None, RUN_ID))

    def test_every_unreadable_measured_fact_is_unproven(self):
        for key, value in (("error", True), ("repo", ""), ("base_ref", ""), ("base_tip", ""),
                           ("base_activity", None), ("base_activity", "x"), ("base_activity", {}), ("base_ref_changes", None), ("base_ref_changes", "x"),
                           ("head_gate_checks", None), ("head_gate_checks", "x")):
            gate = self.gate()
            gate[key] = value
            ok, reason, _run = LANE.gate_authority_state(gate, HEAD, [])
            self.assertEqual((ok, reason), (False, "gate_authority_unproven"), (key, value))
        for head in (None, "", "not-a-sha"):
            self.assertEqual(LANE.gate_authority_state(self.gate(), head, [])[:2], (False, "gate_authority_unproven"))

    def test_every_unreadable_part_of_the_base_activity_fact_is_unproven(self):
        for key, value in (("timestamp", ""), ("timestamp", None), ("timestamp", "yesterday"), ("after", ""),
                           ("after", "abc"), ("after", None), ("activity_type", ""), ("activity_type", None),
                           ("activity_type", "push"), ("activity_type", "force_push")):
            gate = self.gate()
            gate["base_activity"][key] = value
            ok, reason, _run = LANE.gate_authority_state(gate, HEAD, [])
            self.assertEqual((ok, reason), (False, "gate_authority_unproven"), (key, value))
        gate = self.gate()
        gate["base_activity"]["after"] = "9" * 40
        self.assertEqual(LANE.gate_authority_state(gate, HEAD, [])[:2], (False, "gate_authority_unproven"))

    def test_a_run_whose_suite_id_is_unreadable_is_unproven_not_spoofed(self):
        for value in (None, "x", True):
            gate = self.gate()
            gate["runs"][0]["check_suite_id"] = value
            self.assertEqual(LANE.gate_authority_state(gate, HEAD, [])[:2], (False, "gate_authority_unproven"), value)

    def test_the_run_must_be_completed_as_well_as_successful(self):
        for status in ("in_progress", "queued", "", None):
            gate = self.gate()
            gate["runs"][0]["status"] = status
            self.assertEqual(LANE.gate_authority_state(gate, HEAD, [])[:2], (False, "gate_authority_not_green"), status)

    def test_a_gate_that_is_not_demanded_reads_its_head_checks_as_measured(self):
        gate = self.gate(("ci-gate",))
        self.assertFalse(gate["demanded"])
        self.assertEqual(LANE.gate_authority_state(gate, HEAD, [])[:2], (False, "gate_authority_unproven"))
        for value, expected in (([], (True, None)), (None, (True, None)), ("x", (False, "gate_authority_unproven")),
                                ({}, (False, "gate_authority_unproven"))):
            gate["head_gate_checks"] = value
            self.assertEqual(LANE.gate_authority_state(gate, HEAD, [])[:2], expected, value)

    def test_a_run_head_sharing_only_a_prefix_with_the_pr_head_is_not_the_head(self):
        self.api.run["head_sha"] = HEAD[:7] + "0" * 33
        self.assert_refused("gate_authority_unproven")


class TrustedSuiteTest(LaneGateL1Case):
    """D1: a suite is counted only if its run passes the full trusted-run test; the newest trusted run decides."""

    SECOND = 124931338888            # a second suite on the same head, from a second event

    def second_run(self, **changes):
        """A second recorded-shape run on the head (an older event) with its own suite and genuine check run."""
        run = copy.deepcopy(self.api.run)
        run.update(id=RUN_ID - 1, created_at="2026-11-28T19:35:00Z", run_started_at="2026-11-28T19:35:00Z",
                   check_suite_id=self.SECOND, conclusion="failure")
        run.update(changes)
        self.api.suites[self.SECOND] = copy.deepcopy(self.api.suites[RUN_SUITE])
        self.api.runs = [run, self.api.run]
        self.api.check_runs_all.append(self.api.clone_gate_check(id=141387393880, check_suite={"id": self.SECOND}))
        return run

    def test_a_second_suite_from_a_trusted_run_is_counted(self):
        self.second_run()
        self.assert_trusted()

    def test_a_suite_whose_run_fails_any_trusted_run_criterion_is_not_counted(self):
        fork = {"full_name": "someone/rizzstack"}
        for key, value in (("event", "pull_request"), ("event", "workflow_dispatch"),
                           ("path", ".github/workflows/spoof.yml"), ("path", ".github/workflows/gate-authority.yml.bak"),
                           ("repository", fork), ("head_repository", fork), ("head_repository", None),
                           ("head_sha", "2" * 40), ("head_sha", TIP_AT_EVENT)):
            self.setUp()
            self.second_run(**{key: value})
            self.assert_refused("gate_authority_spoofed")
        self.setUp()
        self.second_run()
        self.api.suites[self.SECOND]["app"] = {"slug": "some-app", "name": "Some App"}
        self.assert_refused("gate_authority_spoofed")

    def test_a_suite_with_no_run_in_the_listing_is_not_counted(self):
        self.api.check_runs_all.append(self.api.clone_gate_check(id=141387393881, check_suite={"id": self.SECOND}))
        self.assert_refused("gate_authority_spoofed")

    def test_the_newest_trusted_run_decides_in_either_order(self):
        self.second_run(conclusion="failure")                                   # older failed, newer (recorded) success
        self.assert_trusted()
        self.setUp()
        self.second_run(conclusion="success", id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z",
                        run_started_at="2026-11-29T15:02:00Z")                   # newer trusted run ...
        self.api.run["conclusion"] = "failure"                                   # ... of a failed older recorded run
        self.assertEqual(self.state(), (True, None, RUN_ID + 1))
        self.setUp()
        self.second_run(conclusion="failure", id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z",
                        run_started_at="2026-11-29T15:02:00Z")                   # newer trusted run failed
        self.assert_refused("gate_authority_not_green")

    def test_a_newer_run_that_is_not_trusted_never_decides(self):
        fork = {"full_name": "someone/rizzstack"}
        for key, value in (("event", "pull_request"), ("path", ".github/workflows/spoof.yml"),
                           ("head_repository", fork), ("head_sha", "2" * 40)):
            self.setUp()
            newer = copy.deepcopy(self.api.run)
            newer.update(id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z", run_started_at="2026-11-29T15:02:00Z",
                         conclusion="failure", check_suite_id=self.SECOND, **{key: value})
            self.api.suites[self.SECOND] = copy.deepcopy(self.api.suites[RUN_SUITE])
            self.api.runs = [self.api.run, newer]
            self.assert_trusted()                      # its suite carries no head check, so nothing is spoofed
        self.setUp()
        newer = copy.deepcopy(self.api.run)
        newer.update(id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z", conclusion="failure",
                     check_suite_id=self.SECOND)
        self.api.suites[self.SECOND] = {"id": self.SECOND, "app": {"slug": "some-app", "name": "Some App"}}
        self.api.runs = [self.api.run, newer]
        self.assert_trusted()


    def test_a_newer_green_run_for_a_sibling_pr_with_the_same_head_never_decides(self):
        # GROKCHAT's attack: the same head also heads a PR into another base (whose workflow may be weakened); its
        # run matches path, event, app, repositories and head, but its pull_requests[] names the other PR and base
        sibling = copy.deepcopy(self.api.run)
        sibling.update(id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z", run_started_at="2026-11-29T15:02:00Z",
                       conclusion="success", check_suite_id=self.SECOND,
                       pull_requests=[pull_request_entry(number=99, base={"ref": "weak-gate", "sha": "5" * 40})])
        self.api.suites[self.SECOND] = copy.deepcopy(self.api.suites[RUN_SUITE])
        for red in ("failure", "cancelled"):
            self.setUp()
            sibling_run = copy.deepcopy(sibling)
            self.api.suites[self.SECOND] = copy.deepcopy(self.api.suites[RUN_SUITE])
            self.api.run["conclusion"] = red                      # this PR's own run is red ...
            self.api.runs = [self.api.run, sibling_run]           # ... and the newer sibling run is green
            self.assert_refused("gate_authority_not_green")


class ActivityFeedTest(LaneGateL1Case):
    """Point 3's rule (owner decision t1810u): the base branch's activity feed, not a commit date.

    GET /repos/{repo}/activity?ref=refs/heads/main lists every move of main with GitHub's own timestamp and
    activity_type.  The newest entry must be the move to the current base tip and a pr_merge (a push or force_push
    means main moved outside a reviewed merge), and the run must have been created after that entry's timestamp.
    An unreadable feed, or a newest entry that is not the tip's move, is refused.  The recorded page is
    tests/fixtures/lane_gate_l1/activity_main_at_32d800b4.json (52 entries, scrubbed); the push and force_push cases
    clone the recorded newest entry and change only activity_type (the page records two older push entries, so the
    type is real; force_push never occurred on rizzstack, so that value is derived).  Residual: created_at is when
    the run was created, not when the event was dispatched, so a merge landing in the seconds between dispatch and
    run creation passes while the run checked out the older base.
    """

    def test_the_recorded_page_is_newest_first_and_carries_the_types_the_lane_tells_apart(self):
        page = self.api.recorded_activity
        self.assertEqual(len(page), 52)
        self.assertEqual((page[0]["after"][:8], page[0]["activity_type"]), ("32d800b4", "pr_merge"))
        self.assertEqual((page[1]["after"], page[1]["activity_type"]), (TIP_LATER, "pr_merge"))
        self.assertEqual(page, sorted(page, key=lambda e: (e["timestamp"], e["id"]), reverse=True))
        self.assertEqual({e["activity_type"] for e in page}, {"pr_merge", "push", "branch_creation"})
        self.assertEqual(set(page[0]), {"id", "before", "after", "ref", "timestamp", "activity_type", "actor"})

    def test_older_push_entries_on_the_recorded_page_do_not_matter(self):
        self.assertIn("push", {e["activity_type"] for e in self.api.feed()})
        self.assert_trusted()

    def test_a_newest_push_or_force_push_refuses_even_when_it_is_older_than_the_run(self):
        for kind in ("push", "force_push"):
            self.setUp()
            feed = self.api.feed()
            feed[0]["activity_type"] = kind
            self.assertLess(feed[0]["timestamp"], self.api.run["created_at"])
            self.assert_refused("gate_authority_unproven")

    def test_only_exactly_pr_merge_passes(self):
        for kind in ("branch_creation", "branch_deletion", "merge_queue_merge", "PR_MERGE", "pr_merge ", "", None, 7):
            self.setUp()
            self.api.feed()[0]["activity_type"] = kind
            self.assert_refused("gate_authority_unproven")

    def test_a_push_to_main_after_the_last_merge_is_refused(self):
        # main moved to a new tip by a push: the feed's newest entry is that push, whose after is the tip
        feed = self.api.feed()
        push = copy.deepcopy(feed[0])
        push.update(id=feed[0]["id"] + 1, before=TIP_AT_EVENT, after="9" * 40, activity_type="push",
                    timestamp="2026-11-28T19:50:00Z")
        feed.insert(0, push)
        self.api.tip = "9" * 40
        self.assert_refused("gate_authority_unproven")

    def test_a_newest_entry_that_is_not_the_move_to_the_tip_refuses(self):
        self.api.feed()[0]["after"] = "9" * 40                    # the feed ends somewhere else than the tip
        self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.tip = TIP_LATER                                 # the tip moved and the feed has not caught up
        self.api.activity = [e for e in self.api.recorded_activity[1:] if e["after"] != TIP_LATER]
        self.assertEqual(self.api.activity[0]["after"], TIP_AT_EVENT)
        self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.activity = []                                    # an empty feed proves nothing
        self.assert_refused("gate_authority_unproven")

    def test_an_unreadable_feed_is_unproven(self):
        self.api.fail = {"/activity"}
        self.assert_refused("gate_authority_unproven")
        for payload in ({"message": "Not Found"}, "garbage", 1):
            self.setUp()
            self.api.activity = payload
            self.assert_refused("gate_authority_unproven")

    def test_the_whole_tip_sha_must_match_not_a_prefix(self):
        self.api.feed()[0]["after"] = TIP_AT_EVENT[:12] + "0" * 28        # same first 12 characters, another commit
        self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.feed()[0]["after"] = TIP_AT_EVENT.upper()                # the same commit in another case is the tip
        self.assert_trusted()

    def test_the_newest_entry_helper_returns_none_unless_it_can_tell(self):
        self.assertIsNone(LANE.newest_branch_activity([]))
        self.assertIsNone(LANE.newest_branch_activity(None))
        self.assertIsNone(LANE.newest_branch_activity(["x"]))
        self.assertIsNone(LANE.newest_branch_activity([{"id": 1, "timestamp": "yesterday", "after": "a" * 40,
                                                         "activity_type": "pr_merge"}]))
        self.assertEqual(LANE.newest_branch_activity(self.api.feed())["after"], TIP_AT_EVENT)

    def test_the_feed_reader_refuses_a_payload_that_is_not_a_list(self):
        for payload in ({"message": "Not Found"}, "x", 1, None):
            with self.assertRaises(LANE.FetchError):
                LANE.fetch_branch_activity(REPO, "main", "t", api_url="https://api.test", http=lambda url, token: (payload, ""))

    def test_the_newest_entry_is_told_by_time_not_by_position(self):
        self.api.feed().reverse()                                 # oldest first: the newest is the last element
        self.assert_trusted()

    def test_entries_in_the_same_second_are_told_apart_by_id(self):
        feed = self.api.feed()
        older = copy.deepcopy(feed[0])
        older.update(id=feed[0]["id"] - 1, after="8" * 40, activity_type="push")     # same second, smaller id
        feed.insert(0, older)
        self.assert_trusted()                                     # the bigger id (the pr_merge to the tip) is newest
        self.setUp()
        feed = self.api.feed()
        newer = copy.deepcopy(feed[0])
        newer.update(id=feed[0]["id"] + 1, after="8" * 40, activity_type="push")     # same second, bigger id
        feed.append(newer)
        self.assert_refused("gate_authority_unproven")


NUMBER_57 = 57
HEAD_57 = "2012e91f3722b22972fee560c158562bf5e34180"
RUN_ID_57 = 46303623366
RUN_SUITE_57 = 125252662861          # the suite of the gate-authority run (pull_request_target)
EVENT_SUITE_57 = 125252662876        # the suite of the pull_request event (ci-gate, lease-tamper, gitleaks, ...)
TIP_AT_EVENT_57 = TIP_LATER          # main when #57's event fired (the move #56 made); the run's pull_requests[] base.sha
MERGED_AT_57 = "2026-11-29T20:05:57Z"   # the pr_merge of #57 itself, newest entry of the recorded activity page


class RecordedApi57(RecordedApi):
    """GitHub-shaped REST for the C1 lease PR #57, answered from what Hermes recorded while it was OPEN.

    The run, its head's check runs and the issue events are Hermes' recordings (attempt 3, after the relay); the two
    suites, the PR object and the activity page are read-only recordings of the same repository.  Main stood at
    ce6afd90 when the PR was open, so the page is served as it stood then (``tip``) unless a test moves the tip.
    """

    def __init__(self):
        super().__init__()
        self.pr = fixture("pull_57.json")
        self.run = fixture("run_46303623366_attempt3.json")
        self.runs = [self.run]
        self.suites = {RUN_SUITE_57: fixture("check_suite_125252662861.json"),
                       EVENT_SUITE_57: fixture("check_suite_125252662876.json")}
        self.check_runs_all = fixture("check_runs_2012e91f.json")["check_runs"]
        self.events = fixture("issue_events_57.json")
        self.tip = TIP_AT_EVENT_57
        self.head_pulls = fixture("commits_pulls_bundlebees_576fc1ed.json")   # a closed head: the recorded []
        # the branch's recorded page projected to the PR under test; the sibling test below serves the full page
        self.head_branch_pulls = [pr for pr in fixture("pulls_head_lease_preauth_conditions.json")
                                  if pr["number"] == NUMBER_57]


class OpenPrRecordingTest(LaneGateL1Case):
    """The open-PR case, from the lease PR's own run: pull_requests[] names #57, base main and the head sha.

    Replaces the derived entry the earlier revisions used for every bound case.  Attempt 1 failed (19:55:55Z); attempt 3
    succeeded after the relay with the same run id and the same created_at (run_started_at moved to 20:04:02Z), so a
    re-run keeps created_at: the pin is created_at, and the newest attempt decides the verdict.
    """
    api_class = RecordedApi57
    number, head, run_id = NUMBER_57, HEAD_57, RUN_ID_57

    def merged_tip(self):
        newest = self.api.recorded_activity[0]
        self.assertEqual((newest["after"][:8], newest["timestamp"], newest["activity_type"]), ("32d800b4", MERGED_AT_57, "pr_merge"))
        return newest["after"]

    def test_the_recorded_run_names_pr_57_its_base_and_its_head(self):
        run = self.api.run
        self.assertEqual((run["id"], run["run_attempt"], run["conclusion"]), (RUN_ID_57, 3, "success"))
        self.assertEqual((run["event"], run["path"], run["head_sha"]), ("pull_request_target", ".github/workflows/gate-authority.yml", HEAD_57))
        self.assertEqual(len(run["pull_requests"]), 1)
        entry = run["pull_requests"][0]
        self.assertEqual((entry["number"], entry["base"]["ref"], entry["head"]["sha"], entry["base"]["sha"]),
                         (57, "main", HEAD_57, TIP_AT_EVENT_57))
        self.assertEqual(run["check_suite_id"], RUN_SUITE_57)

    def test_the_recorded_open_pr_run_is_the_trusted_gate(self):
        self.assert_trusted()

    def test_a_rerun_keeps_created_at_and_only_the_newest_attempt_decides(self):
        first, third = fixture("run_46303623366_attempt1.json"), fixture("run_46303623366_attempt3.json")
        self.assertEqual((first["id"], first["run_attempt"], first["conclusion"]), (RUN_ID_57, 1, "failure"))
        self.assertEqual((third["id"], third["run_attempt"], third["conclusion"]), (RUN_ID_57, 3, "success"))
        self.assertEqual(first["created_at"], third["created_at"])                    # D3: a re-run keeps created_at
        self.assertEqual(first["created_at"], "2026-11-29T19:55:55Z")
        self.assertEqual((first["run_started_at"], third["run_started_at"]), ("2026-11-29T19:55:55Z", "2026-11-29T20:04:02Z"))
        self.assertEqual(first["pull_requests"], third["pull_requests"])
        self.api.run, self.api.runs = first, [first]
        self.api.check_runs_all = fixture("check_runs_2012e91f_before.json")["check_runs"]
        self.assert_refused("gate_authority_not_green")             # attempt 1: the failure the PR was blocked on
        self.setUp()
        self.assert_trusted()                                        # attempt 3: the relay's success, same run id

    def test_the_pin_is_created_at_never_run_started_at_for_the_rerun(self):
        # the recorded newest entry (#56's merge) with only its timestamp moved between created_at and run_started_at
        self.api.feed()[0]["timestamp"] = "2026-11-29T19:59:59Z"
        self.assertLess(self.api.run["created_at"], "2026-11-29T19:59:59Z", "created_at before the merge: stale")
        self.assertGreater(self.api.run["run_started_at"], "2026-11-29T19:59:59Z")
        self.assert_refused("gate_authority_wrong_base")
        self.setUp()
        self.api.feed()[0]["timestamp"] = "2026-11-29T19:55:54Z"      # one second before created_at: the run saw this base
        self.assert_trusted()
        self.setUp()
        self.api.feed()[0]["timestamp"] = self.api.run["created_at"]  # the same second is not later
        self.assert_refused("gate_authority_wrong_base")

    def test_once_57_merged_the_same_run_is_stale_against_the_recorded_merge_entry(self):
        self.api.tip = self.merged_tip()
        self.assertEqual(self.api.feed()[0]["timestamp"], MERGED_AT_57)
        self.assertLess(self.api.run["created_at"], MERGED_AT_57)
        self.assert_refused("gate_authority_wrong_base")

    def test_a_push_or_force_push_to_the_merged_tip_is_refused_not_stale(self):
        for kind in ("push", "force_push"):
            self.setUp()
            self.api.tip = self.merged_tip()
            self.api.feed()[0]["activity_type"] = kind
            self.assert_refused("gate_authority_unproven")

    def test_a_feed_that_stops_at_the_old_tip_does_not_prove_the_merged_tip(self):
        self.api.tip = self.merged_tip()
        self.api.activity = self.api.recorded_activity[1:]            # the page as it stood before #57 merged
        self.assert_refused("gate_authority_unproven")

    def test_the_merged_prs_run_array_as_github_shows_it_now_is_empty_and_unproven(self):
        self.assertEqual(self.api.suites[RUN_SUITE_57]["pull_requests"], [])      # recorded after the merge
        self.api.run["pull_requests"] = []
        self.assert_refused("gate_authority_unproven")

    def test_the_run_must_name_pr_57_its_head_and_base(self):
        entry = self.api.run["pull_requests"][0]
        for bad in ([{**entry, "number": 56}], [{**entry, "head": {**entry["head"], "sha": "2" * 40}}], [], None):
            self.setUp()
            self.api.run["pull_requests"] = bad
            self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.run["pull_requests"] = [{**entry, "base": {**entry["base"], "ref": "release"}}]
        self.assert_refused("gate_authority_wrong_base")

    def test_the_heads_gate_check_belongs_to_the_runs_suite_and_a_copy_in_another_suite_is_a_spoof(self):
        gate = [c for c in self.api.check_runs_all if c["name"] == "gate-authority"]
        self.assertEqual([c["check_suite"]["id"] for c in gate], [RUN_SUITE_57])
        self.assert_trusted()
        spoof = copy.deepcopy(gate[0])
        spoof.update(id=gate[0]["id"] + 1)
        spoof["check_suite"] = {"id": EVENT_SUITE_57}
        self.api.check_runs_all = self.api.check_runs_all + [spoof]
        self.assert_refused("gate_authority_spoofed")

    def test_the_recorded_runs_list_holds_the_one_run_that_the_gate_lists_for_the_pr(self):
        listing = fixture("gate_authority_runs_list_pr57.json")
        self.assertEqual((listing["total_count"], len(listing["workflow_runs"])), (1, 1))
        self.assertEqual(listing["workflow_runs"][0], fixture("run_46303623366_attempt3.json"))


class ExactlyOneEntryTest(LaneGateL1Case):
    """R1 (owner t1818u): the trusted run's pull_requests[] must have EXACTLY ONE entry, and it must be this PR number,
    base.ref main and head.sha = the PR head.  Two or more entries are gate_authority_unproven even if one matches:
    a run that GitHub attaches to several PRs (the same head on a sibling PR or on a weaker base) does not prove
    which PR's gate it is.  Extra entries are cloned from the recorded entry with only the named fields changed."""

    def mine(self, **changes):
        return pull_request_entry(**changes)

    def other(self, **changes):
        return pull_request_entry(**{"number": 999, **changes})

    def test_one_entry_naming_this_pr_is_trusted(self):
        self.assertEqual(self.api.run["pull_requests"], [self.mine()])
        self.assert_trusted()

    def test_a_second_entry_is_unproven_even_when_one_matches_in_either_order(self):
        extras = (self.other(), self.other(base={"ref": "weak-gate", "sha": "5" * 40}), self.other(number=NUMBER + 1),
                  self.mine(), {**self.mine(), "head": {**self.mine()["head"], "sha": "2" * 40}}, "not-a-dict", {}, None)
        for extra in extras:
            for entries in ([self.mine(), extra], [extra, self.mine()]):
                self.setUp()
                self.assert_trusted()                              # control: the one-entry run is the trusted gate
                self.api.run["pull_requests"] = copy.deepcopy(entries)
                self.assert_refused("gate_authority_unproven")

    def test_three_entries_are_unproven_wherever_the_matching_one_sits(self):
        one, two = self.other(), self.other(number=1000, base={"ref": "release", "sha": "3" * 40})
        for entries in ([one, self.mine(), two], [self.mine(), one, two], [one, two, self.mine()],
                        [self.mine(), self.mine(), self.mine()], [one, two, self.other(number=1001)]):
            self.setUp()
            self.assert_trusted()                                  # control: the one-entry run is the trusted gate
            self.api.run["pull_requests"] = copy.deepcopy(entries)
            self.assert_refused("gate_authority_unproven")

    def test_more_than_one_entry_is_unproven_not_wrong_base_even_when_the_matching_entry_names_another_base(self):
        self.api.run["pull_requests"] = [self.mine(base={"ref": "release", "sha": "3" * 40}), self.other()]
        self.assert_refused("gate_authority_unproven")
        self.setUp()
        self.api.run["pull_requests"] = [self.mine(base={"ref": "release", "sha": "3" * 40})]
        self.assert_refused("gate_authority_wrong_base")           # one entry: the base-ref rule is unchanged

    def test_a_second_entry_with_the_right_head_and_base_for_another_number_is_still_unproven(self):
        self.assert_trusted()                                      # control: the one-entry run is the trusted gate
        self.api.run["pull_requests"] = [self.mine(), self.other(head=self.mine()["head"], base=self.mine()["base"])]
        self.assert_refused("gate_authority_unproven")

    def test_the_newest_run_naming_this_pr_decides_so_a_two_entry_run_cannot_be_skipped_for_an_older_one(self):
        single = copy.deepcopy(self.api.run)
        multi = copy.deepcopy(self.api.run)
        multi.update(id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z", run_started_at="2026-11-29T15:02:00Z",
                     pull_requests=[self.other(), self.mine()])
        self.api.runs = [single, multi]                            # the newer run names this PR twice over: unproven
        self.assert_refused("gate_authority_unproven")
        self.api.runs = [multi, single]                            # whatever the order of the listing
        self.assert_refused("gate_authority_unproven")
        older_multi, newer_single = copy.deepcopy(single), copy.deepcopy(multi)
        older_multi["pull_requests"] = [self.other(), self.mine()]
        newer_single["pull_requests"] = [self.mine()]
        self.api.runs = [older_multi, newer_single]                # the newest run is the one-entry run: it decides
        self.assertEqual(self.state(), (True, None, RUN_ID + 1))

    def test_a_run_for_another_pr_alone_is_still_ignored_not_counted_as_a_second_entry(self):
        sibling = copy.deepcopy(self.api.run)
        sibling.update(id=RUN_ID + 1, created_at="2026-11-29T15:02:00Z", run_started_at="2026-11-29T15:02:00Z",
                       pull_requests=[self.other()])
        self.api.runs = [self.api.run, sibling]
        self.assert_trusted()

    def test_the_pure_decision_refuses_a_second_entry_too(self):
        gate = self.facts()["gate_authority"]
        self.assertEqual(LANE.gate_authority_state(gate, HEAD, []), (True, None, RUN_ID))
        for entries in ([self.other(), self.mine()], [self.mine(), self.other(), self.other(number=1000)]):
            gate = self.facts()["gate_authority"]
            gate["runs"][0]["pull_requests"] = copy.deepcopy(entries)
            self.assertEqual(LANE.gate_authority_state(gate, HEAD, [])[:2], (False, "gate_authority_unproven"))


class OpenPrExactlyOneEntryTest(LaneGateL1Case):
    """R1 on the recorded open-PR run: #57's recorded array has one entry; the same entry plus a clone of it for
    another number (and for two others) is unproven."""
    api_class = RecordedApi57
    number, head, run_id = NUMBER_57, HEAD_57, RUN_ID_57

    def test_the_recorded_array_has_exactly_one_entry_and_is_trusted(self):
        self.assertEqual(len(self.api.run["pull_requests"]), 1)
        self.assert_trusted()

    def test_the_recorded_entry_with_a_clone_for_another_number_or_two_is_unproven(self):
        entry = self.api.run["pull_requests"][0]
        clone = lambda n: {**entry, "number": n}
        for entries in ([entry, clone(56)], [clone(56), entry], [clone(56), entry, clone(58)], [entry, entry],
                        [entry, clone(58), clone(59)]):
            self.setUp()
            self.assert_trusted()                                  # control: the recorded one-entry run is trusted
            self.api.run["pull_requests"] = copy.deepcopy(entries)
            self.assert_refused("gate_authority_unproven")


class SiblingPrOnTheHeadTest(LaneGateL1Case):
    """A1 (re-cut): the gate is bound to THIS PR's head branch, and the lane lists every PR GitHub records for
    that branch, any state, before it judges the run.

    (a) The trusted run's ``head_branch`` must equal the PR's ``head.ref``.  The recorded #56 run says
        ``hermes/gaps-host-patches``, the recorded PR's head.ref; a run for any other branch is
        gate_authority_unproven even when everything else about it looks like the gate.
    (b) GET /repos/{repo}/pulls?state=all&head={owner}:{head.ref}&per_page=100, paged through the Link header.
        Any listed PR whose number is not this PR's is gate_authority_unproven -- the CLOSED sibling included:
        GitHub returned two CLOSED PRs, #59 and #57, for lease/preauth-conditions.  An unreadable or malformed
        list is unproven (fail closed): a FetchError, a payload that is not a list (the recorded 404 body), an
        entry that is not an object, an entry whose number is not a number; no entry is silently dropped.
    (c) GET /repos/{repo}/commits/{head}/pulls?state=all&per_page=100 is kept as an ADDITIONAL check: it still
        catches an OPEN sibling on another branch, but for a closed PR's head it returns the literal [] (real
        recording), so it cannot see a closed sibling on this branch and the lane must not rely on it for that.
    Every refusal here is decided before the run's verdict (status/conclusion).  The payloads are the real
    recordings in tests/fixtures/lane_gate_l1/ (scrubbed); the #56 world's one-PR branch list is the recorded
    pull_56 object, because no recording of pulls?head=hermes/gaps-host-patches exists.
    """

    def branch_pull_calls(self):
        return [(path, query) for path, query in self.api.calls
                if re.fullmatch(r"/repos/[^/]+/[^/]+/pulls", path)]

    def commits_head_pull_calls(self):
        return [(path, query) for path, query in self.api.calls
                if re.fullmatch(r"/repos/[^/]+/[^/]+/commits/[0-9a-f]{40}/pulls", path)]

    # ---- (a) the run must be the run for this PR's head branch

    def test_a_run_head_branch_that_differs_from_the_pr_head_ref_is_unproven(self):
        self.assertEqual(self.api.run["head_branch"], self.api.pr["head"]["ref"])     # both recorded
        self.assert_trusted()
        for other in ("lease/preauth-conditions", "hermes/gaps-host-patches-2", "", None):
            self.setUp()
            self.api.run["head_branch"] = other
            self.assert_refused("gate_authority_unproven")

    # ---- (b) the branch's PR list, any state, paged

    def test_the_lane_lists_the_head_branchs_pulls_with_state_all_and_per_page_100(self):
        self.assert_trusted()
        calls = self.branch_pull_calls()
        self.assertTrue(calls, self.api.calls)
        self.assertEqual({path for path, _query in calls}, {"/repos/%s/pulls" % REPO})
        query = calls[0][1]
        self.assertEqual(query.get("state"), "all")                     # open AND closed PRs
        self.assertEqual(query.get("head"), "%s:%s" % (OWNER, self.api.pr["head"]["ref"]))
        self.assertEqual(int(query.get("per_page") or 0), 100)

    def test_the_lane_measures_the_head_branch_list_as_a_fact(self):
        facts = self.facts()["gate_authority"]
        self.assertIn("head_ref", facts)                    # the PR's head.ref, measured, not supplied
        self.assertEqual(facts["head_ref"], self.api.pr["head"]["ref"])
        self.assertIn("head_branch_pulls", facts)           # the pulls?state=all&head= list, or None
        self.assertEqual([pr["number"] for pr in facts["head_branch_pulls"]], [NUMBER])
        self.assertEqual(facts["head_pulls"], [])           # the recorded commits/<head>/pulls []

    def test_a_second_page_with_another_pr_is_unproven(self):
        self.assert_trusted()
        full_page = [copy.deepcopy(self.api.pr) for _ in range(100)]      # a full page: this PR, 100 times
        sibling = copy.deepcopy(self.api.pr)
        sibling.update(id=self.api.pr["id"] + 1, number=99, state="closed")
        self.api.head_branch_pulls_pages = [full_page, [sibling]]
        self.assert_refused("gate_authority_unproven")                     # the sibling is only on page 2
        pages = [query.get("page") or "1" for _path, query in self.branch_pull_calls()]
        self.assertIn("2", pages, self.api.calls)

    def test_an_unreadable_branch_list_is_unproven(self):
        self.assert_trusted()                                             # control
        self.api.fail = {"/repos/%s/pulls" % REPO}
        self.assert_refused("gate_authority_unproven")

    def test_the_recorded_404_body_as_the_branch_list_is_unproven(self):
        body = fixture("pulls_404_body.json")
        self.assertEqual((body["message"], body["status"]), ("Not Found", "404"))
        self.assert_trusted()                                             # control
        self.api.head_branch_pulls = body                                 # a real 404 body: not a list
        self.assert_refused("gate_authority_unproven")

    def test_an_entry_that_is_not_an_object_is_unproven_not_dropped(self):
        for payload in ([None], ["not-a-dict"], [{}], [{"number": None}], [{"number": "99"}]):
            self.setUp()
            self.assert_trusted()                                         # control
            self.api.head_branch_pulls = payload
            self.assert_refused("gate_authority_unproven")

    def test_every_unreadable_branch_list_fact_is_unproven(self):
        gate = self.facts()["gate_authority"]
        self.assertEqual(LANE.gate_authority_state(gate, HEAD, []), (True, None, RUN_ID))    # control
        for value in (None, "x", {}, {"message": "Not Found"}, [None], ["not-a-dict"], [{}],
                      [{"number": None}], [{"number": 99}]):
            gate = self.facts()["gate_authority"]
            gate["head_branch_pulls"] = value
            self.assertEqual(LANE.gate_authority_state(gate, HEAD, [])[:2], (False, "gate_authority_unproven"), value)

    # ---- (c) commits/{head}/pulls stays as an additional check; it cannot see a closed sibling

    def test_the_recorded_commits_head_pulls_is_empty_and_cannot_see_a_closed_sibling(self):
        recorded = fixture("commits_pulls_bundlebees_576fc1ed.json")
        self.assertEqual(recorded, [])                                    # a closed PR's head: GitHub lists no PRs
        self.assert_trusted()                                             # the recorded [] adds no refusal
        self.assertIn("/repos/%s/commits/%s/pulls" % (REPO, HEAD),
                      {path for path, _query in self.commits_head_pull_calls()})
        self.api.head_pulls = recorded
        self.api.head_branch_pulls = fixture("pulls_head_lease_preauth_conditions.json")
        self.assert_refused("gate_authority_unproven")                    # #59/#57: only the branch list sees them

    def test_an_open_sibling_on_another_branch_is_refused_by_the_commits_head_pulls(self):
        self.assert_trusted()                                             # control: the recorded [] is no refusal
        sibling = copy.deepcopy(self.api.pr)
        sibling.update(id=self.api.pr["id"] + 1, number=NUMBER + 1, state="open")
        sibling["head"] = {**sibling["head"], "ref": "hermes/other-branch"}
        self.api.head_pulls = [sibling]
        self.assert_refused("gate_authority_unproven")                    # an OPEN PR on another branch, same commit

    # ---- the sibling rule is decided before the run's verdict

    def test_a_sibling_on_the_head_branch_is_unproven_before_the_run_is_judged(self):
        self.assert_trusted()                                             # control: a green run and no sibling
        self.api.run["conclusion"] = "failure"
        self.assert_refused("gate_authority_not_green")                   # the red run alone
        self.setUp()
        self.api.run["conclusion"] = "failure"
        self.api.head_branch_pulls = fixture("pulls_head_lease_preauth_conditions.json")
        self.assert_refused("gate_authority_unproven")                    # a sibling: the sibling rule decides first

    # ---- the requests themselves, and the malformed entries of both lists

    def test_both_pull_lists_are_requested_with_state_all_and_per_page_100(self):
        self.assert_trusted()
        branch_calls = self.branch_pull_calls()
        commits_calls = self.commits_head_pull_calls()
        self.assertTrue(branch_calls, self.api.calls)
        self.assertTrue(commits_calls, self.api.calls)
        self.assertEqual({path for path, _query in branch_calls}, {"/repos/%s/pulls" % REPO})
        self.assertEqual({path for path, _query in commits_calls},
                         {"/repos/%s/commits/%s/pulls" % (REPO, HEAD)})
        # the exact query the lane must send: CLOSED siblings are invisible to state=open, and an
        # unpaged read misses a sibling that only a later page carries
        self.assertEqual(branch_calls[0][1],
                         {"state": "all", "head": "%s:%s" % (OWNER, self.api.pr["head"]["ref"]),
                          "per_page": "100"})
        self.assertEqual(commits_calls[0][1], {"state": "all", "per_page": "100"})

    def test_an_unreadable_commits_head_pull_list_is_unproven(self):
        self.assert_trusted()                                             # control: the readable [] adds no refusal
        self.api.fail = {"/commits/%s/pulls" % HEAD}                      # FetchError for the additional check
        self.assert_refused("gate_authority_unproven")                    # never treated as an empty list

    def test_a_branch_list_entry_that_is_not_an_object_is_unproven_not_dropped(self):
        for payload in ([None], ["not-a-dict"]):
            self.setUp()
            self.assert_trusted()                                         # control: the recorded one-PR page
            self.api.head_branch_pulls = payload
            self.assert_refused("gate_authority_unproven")                # no entry is silently dropped

    def test_a_branch_list_entry_without_a_numeric_number_is_unproven_not_dropped(self):
        for payload in ([{"number": None}], [{"number": "99"}], [{"number": True}]):
            self.setUp()
            self.assert_trusted()                                         # control: the recorded one-PR page
            self.api.head_branch_pulls = payload
            self.assert_refused("gate_authority_unproven")                # a non-numeric number is unreadable

    def test_a_commits_head_pull_entry_that_is_not_an_object_is_unproven_not_dropped(self):
        for payload in ([None], ["not-a-dict"]):
            self.setUp()
            self.assert_trusted()                                         # control: the recorded [] adds no refusal
            self.api.head_pulls = payload
            self.assert_refused("gate_authority_unproven")                # no entry is silently dropped

    def test_a_commits_head_pull_entry_without_a_numeric_number_is_unproven_not_dropped(self):
        for payload in ([{"number": None}], [{"number": "99"}], [{"number": True}]):
            self.setUp()
            self.assert_trusted()                                         # control: the recorded [] adds no refusal
            self.api.head_pulls = payload
            self.assert_refused("gate_authority_unproven")                # a non-numeric number is unreadable


class RecordedBranchPullsTest(LaneGateL1Case):
    """A1(b) on the real recordings: two CLOSED PRs on one head branch and one OPEN PR on another.

    ``pulls_head_lease_preauth_conditions.json`` is what GitHub returned for
    ``pulls?state=all&head=mojomast:lease/preauth-conditions`` -- #59 and #57, both closed.  This test's PR is
    #57 (the C1 lease PR), so #59 is the closed sibling the commits endpoint cannot see.  The clean recording,
    ``pulls_head_lease_ledger_watch.json``, holds the one OPEN PR #198 on lease/ledger-watch.  Its world is
    built as a minimal, coherent facts document instead of re-pointing the #57 facts: the #57 document's base
    activity is #57's merge, its head checks belong to #57's head and its run id and timestamps are #57's, so
    changing only the branch list would refuse for reasons unrelated to the rule under test.  The recording
    supplies the PR number, head sha, base sha and the one-entry branch page; the recorded gate run is
    re-pointed to that head and branch (id and suite kept), and main's newest activity entry is the recorded
    ``pr_merge`` re-pointed to the #198 base sha.
    """

    api_class = RecordedApi57
    number, head, run_id = NUMBER_57, HEAD_57, RUN_ID_57

    def clean_gate(self, listing):
        """The minimal facts document gate_authority_state reads for the #198-shaped world."""
        pr = listing[0]
        head, base_sha = pr["head"]["sha"], pr["base"]["sha"]
        merge = copy.deepcopy(fixture("activity_main_at_32d800b4.json")[0])
        merge["after"] = base_sha                                     # main moved to the base #198 names
        entry = {"number": 198, "head": {"ref": "lease/ledger-watch", "sha": head},
                 "base": {"ref": "main", "sha": base_sha}}
        run = {
            "id": RUN_ID_57,
            "path": ".github/workflows/gate-authority.yml",
            "event": "pull_request_target",
            "app": "github-actions",
            "status": "completed",
            "conclusion": "success",
            "head_sha": head,
            "head_branch": "lease/ledger-watch",
            "check_suite_id": RUN_SUITE_57,
            "created_at": "2026-11-30T02:10:00Z",                # after the recorded merge and #198's creation
            "run_started_at": "2026-11-30T02:11:00Z",
            "pull_requests": [entry],
            "repository": {"full_name": REPO},
            "head_repository": {"full_name": REPO},
            # fields the RED shell of gate_authority_state reads too, so this document is not refused for a
            # missing fact unrelated to the branch list
            "compare_status": "ahead",
            "compare_files_present": True,
            "compare_files": [],
        }
        return {
            "demanded": True,
            "error": False,
            "number": 198,
            "repo": REPO,
            "base_ref": "main",
            "base_tip": base_sha,
            "head_ref": "lease/ledger-watch",
            "base_activity": merge,
            "base_ref_changes": [],
            "head_gate_checks": [{"check_suite_id": RUN_SUITE_57}],
            "head_pulls": [copy.deepcopy(pr)],                    # an OPEN head lists its own PR
            "head_branch_pulls": copy.deepcopy(listing),
            "runs": [run],
        }

    def test_the_recorded_two_closed_prs_on_the_head_branch_are_unproven(self):
        listing = fixture("pulls_head_lease_preauth_conditions.json")
        self.assertEqual([pr["number"] for pr in listing], [59, 57])
        self.assertEqual({pr["state"] for pr in listing}, {"closed"})
        self.assertEqual({pr["head"]["ref"] for pr in listing}, {"lease/preauth-conditions"})
        self.assert_trusted()                                  # control: the branch's page naming this PR alone
        self.api.head_branch_pulls = listing
        self.assert_refused("gate_authority_unproven")         # #59, a CLOSED sibling of this PR (#57)

    def test_the_recorded_single_pr_branch_list_is_trusted_for_the_pr_it_names(self):
        listing = fixture("pulls_head_lease_ledger_watch.json")
        self.assertEqual([(pr["number"], pr["state"], pr["head"]["ref"]) for pr in listing],
                         [(198, "open", "lease/ledger-watch")])
        gate = self.clean_gate(listing)
        head = listing[0]["head"]["sha"]
        self.assertEqual(LANE.gate_authority_state(gate, head, []), (True, None, RUN_ID_57))
        self.assertEqual(len(gate["runs"][0]["pull_requests"]), 1)       # the run still names this PR alone
        gate["head_branch_pulls"] = listing + [{**listing[0], "number": 199}]   # only the number changes
        self.assertEqual(LANE.gate_authority_state(gate, head, []),
                         (False, "gate_authority_unproven", RUN_ID_57))


class MalformedEntryShapeTest(LaneGateL1Case):
    """A2/A3: shapes that cannot bind the run are named refusals -- never a crash and never an accidental trust."""

    def entry(self):
        return copy.deepcopy(self.api.run["pull_requests"][0])

    def test_a_pull_requests_array_that_is_one_matching_dict_is_unproven(self):
        self.assert_trusted()                       # control: the one-entry list is the trusted shape
        self.api.run["pull_requests"] = self.entry()   # the entry dict itself, not the list GitHub returns
        self.assert_refused("gate_authority_unproven")

    def test_an_entry_whose_head_or_base_is_not_an_object_is_refused(self):
        for field, bad, reason in (("head", "x", "gate_authority_unproven"),
                                   ("head", [], "gate_authority_unproven"),
                                   ("head", 7, "gate_authority_unproven"),
                                   ("base", "x", "gate_authority_wrong_base"),
                                   ("base", [], "gate_authority_wrong_base"),
                                   ("base", 7, "gate_authority_wrong_base")):
            self.setUp()
            self.assert_trusted()                   # control: the one-entry run is the trusted gate
            entry = self.entry()
            entry[field] = bad
            self.api.run["pull_requests"] = [entry]
            self.assert_refused(reason)

    def test_the_gate_authority_facts_docstring_describes_the_measured_facts(self):
        # A3: the docstring still says every run's commit is compared with the base tip and that ancestry is
        # proved.  After L1 the function measures head_pulls and the base activity and reads no compare.
        doc = LANE.gate_authority_facts.__doc__ or ""
        self.assertIn("head_pulls", doc)
        self.assertNotIn("compared with the pull request's current base tip", doc)


if __name__ == "__main__":
    unittest.main()
