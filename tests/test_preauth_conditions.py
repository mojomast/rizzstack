"""RED for preauth-conditions C1: the lane evaluates envelope conditions, review and source_rev.

W1 (preauth-wiring) refuses every envelope whose ``conditions`` list is non-empty
(``preauth_conditions_unevaluated``) and never reads the envelope's ``review`` block or the
contract entry's ``slice`` and ``source_rev``. policy/preauth.md requires every condition to be
proven from measured data. This suite freezes C1:

* (AC-001) ``conditions`` stays a closed vocabulary checked before ``preauth.check``: a non-list,
  a malformed entry, an unknown name or fact, or a value of the wrong shape is still refused as
  ``preauth_conditions_unevaluated`` and never reaches the checker. The only vocabulary is P2
  (merge one reviewed slice), the one action the lane executes: ``{"name": "P2", "fact": F,
  "value": V}`` with exactly those keys, where F is ``head`` (40 lowercase hex), ``pr`` (a
  positive int), ``verify_exact`` (true) or ``review_exact`` (true).
* (AC-002) after the checker accepts the signed bytes, each P2 condition is evaluated against
  facts the lane measured; an unmeasurable fact is ``preauth_condition_unproven`` and a
  measured mismatch is ``preauth_condition_failed``.
* (AC-003) the envelope ``review`` block is evaluated: exactly ``{"t3_reviewer_login": <str>}``,
  equal to the lane's reviewer login. Missing, extra or non-string keys are
  ``preauth_review_unproven``; another login is ``preauth_review_mismatch``.
* (AC-004) the one contract entry for this repo and contract is bound to the base lease: its
  ``slice`` must equal the lease's slice and its ``source_rev`` the lease's ``source_rev``,
  which the lane now records in its provenance (AC-005). Two matching entries are ambiguous.
* (AC-006) main(): a satisfied condition merges once and records one use; a failed one merges
  nothing and records nothing; the store lock is held across ``verify_merge`` too (GROKCHAT
  W1-3 advisory).
* (AC-007) the same with the real checker and a throwaway key.

Everything not named here is unchanged from W1, and an unknown condition still refuses.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import test_preauth_wiring as w

REVIEWER = "rizzstack-reviewer[bot]"
REASONS_C1 = ("preauth_conditions_unevaluated", "preauth_condition_unproven", "preauth_condition_failed",
              "preauth_review_unproven", "preauth_review_mismatch", "preauth_entry_ambiguous",
              "preauth_slice_mismatch", "preauth_source_rev_unproven", "preauth_source_rev_mismatch")


def document(**overrides):
    value = json.loads(w.envelope_bytes().decode("ascii"))
    value.update(overrides)
    return value


def encode(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode("ascii")


def env(**overrides):
    return encode(document(**overrides))


def cond(fact, value, name="P2"):
    return {"name": name, "fact": fact, "value": value}


def facts_with(**pr_overrides):
    facts = w.slice_facts()
    facts["pr"].update(pr_overrides)
    return facts


def provenance_facts(**overrides):
    facts = w.slice_facts()
    facts["verify"]["provenance"].update(overrides)
    for key in [key for key, value in overrides.items() if value is w.MISSING]:
        del facts["verify"]["provenance"][key]
    return facts


class C1Case(w.LaneTestCase):
    def run_one(self, data, verdict=None, facts=None, outcomes=None):
        stub = w.StubPreauth(outcomes or [("ok", w.ok_result())])
        decision = self.authorize(stub, envelopes=(("e1.json", data),), verdict=verdict, facts=facts)
        return stub, decision

    def assert_ok(self, data, **kwargs):
        stub, decision = self.run_one(data, **kwargs)
        self.assertTrue(decision.get("ok"), decision)
        self.assertEqual(decision.get("reason"), "preauth_ok")
        self.assertEqual(len(stub.calls), 1)
        return decision

    def assert_refused(self, data, reason, checked=True, **kwargs):
        stub, decision = self.run_one(data, **kwargs)
        self.assertFalse(decision.get("ok"), decision)
        self.assertEqual(decision.get("reason"), "preauth_refused", decision)
        self.assertEqual(decision.get("refusals"), [{"envelope": "e1.json", "reason": reason}])
        self.assertEqual(len(stub.calls), 1 if checked else 0,
                         "evaluated after check()" if checked else "refused before check()")
        return decision


# --------------------------------------------------------------- AC-001 closed vocabulary, before check
class VocabularyTest(C1Case):
    UNKNOWN = (
        [cond("head", w.HEAD, name="P1")], [cond("head", w.HEAD, name="P3")],
        [cond("head", w.HEAD, name="P4")], [cond("head", w.HEAD, name="P5")],
        [cond("head", w.HEAD, name="p2")], [cond("head", w.HEAD, name=" P2")],
        [cond("head", w.HEAD, name="P2 ")], [cond("head", w.HEAD, name=None)],
        [{"fact": "head", "value": w.HEAD}], [{"name": "P2", "value": w.HEAD}],
        [{"name": "P2", "fact": "head"}],
        [dict(cond("head", w.HEAD), extra=True)], [dict(cond("head", w.HEAD), note="")],
        [cond("frozen_oracle_identical", True)], [cond("HEAD", w.HEAD)], [cond("head ", w.HEAD)],
        [cond("red_evidence", True)], [cond("packet_sha256", "0" * 64)], [cond("tier", "T3")],
        [cond("verify", "exact")], [cond("never_true_fact", True)],
        [cond("head", w.HEAD.upper())], [cond("head", w.HEAD[:39])], [cond("head", w.HEAD + "a")],
        [cond("head", "g" * 40)], [cond("head", 1)], [cond("head", None)], [cond("head", [w.HEAD])],
        [cond("pr", 0)], [cond("pr", -50)], [cond("pr", True)], [cond("pr", "50")], [cond("pr", 50.0)],
        [cond("pr", None)],
        [cond("verify_exact", False)], [cond("verify_exact", 1)], [cond("verify_exact", "true")],
        [cond("verify_exact", None)], [cond("review_exact", False)], [cond("review_exact", 1)],
        [cond("review_exact", "exact")],
        ["P2"], [None], [[]], [{}], [1],
        [cond("head", w.HEAD), cond("never_true_fact", True)],
        [cond("head", w.HEAD), {"name": "P2", "fact": "pr"}],
    )

    def test_unknown_or_malformed_conditions_are_refused_before_check(self):
        for conditions in self.UNKNOWN:
            with self.subTest(conditions=repr(conditions)):
                self.assert_refused(env(conditions=conditions), "preauth_conditions_unevaluated", checked=False)

    def test_a_non_list_conditions_value_is_refused_before_check(self):
        for conditions in (None, {}, "", "P2", 0, False, {"name": "P2", "fact": "head", "value": w.HEAD}):
            with self.subTest(conditions=repr(conditions)):
                self.assert_refused(env(conditions=conditions), "preauth_conditions_unevaluated", checked=False)
        value = document()
        del value["conditions"]
        self.assert_refused(encode(value), "preauth_conditions_unevaluated", checked=False)

    def test_an_empty_conditions_list_still_reaches_check_and_authorizes(self):
        self.assert_ok(env(conditions=[]))


# --------------------------------------------------------------- AC-002 P2 evaluated on measured facts
class P2EvaluationTest(C1Case):
    def test_a_satisfied_head_condition_authorizes(self):
        self.assert_ok(env(conditions=[cond("head", w.HEAD)]))

    def test_a_different_head_fails_after_check(self):
        self.assert_refused(env(conditions=[cond("head", "e" * 40)]), "preauth_condition_failed")

    def test_an_unmeasured_head_is_unproven(self):
        data = env(conditions=[cond("head", w.HEAD)])
        for facts, verdict in ((facts_with(head=None), None), (facts_with(head="xyz"), None),
                               (facts_with(head=w.HEAD.upper()), None),
                               (w.slice_facts(), dict(w.slice_verdict(), head="e" * 40)),
                               (w.slice_facts(), dict(w.slice_verdict(), head=None))):
            with self.subTest(head=facts["pr"].get("head"), verdict=verdict and verdict.get("head")):
                self.assert_refused(data, "preauth_condition_unproven", facts=facts, verdict=verdict)
        facts = w.slice_facts()
        del facts["pr"]["head"]
        self.assert_refused(data, "preauth_condition_unproven", facts=facts)
        for head in (w.HEAD.upper(), "xyz", w.HEAD[:39], w.HEAD + "a", ""):
            with self.subTest(both_heads=head):
                self.assert_refused(data, "preauth_condition_unproven", facts=facts_with(head=head),
                                    verdict=dict(w.slice_verdict(), head=head))

    def test_the_pr_number_condition(self):
        self.assert_ok(env(conditions=[cond("pr", 50)]))
        self.assert_refused(env(conditions=[cond("pr", 51)]), "preauth_condition_failed")
        for number in (None, True, "50", 50.0, 0):
            with self.subTest(number=repr(number)):
                self.assert_refused(env(conditions=[cond("pr", 50)]), "preauth_condition_unproven",
                                    facts=facts_with(number=number))

    def test_the_verify_exact_condition(self):
        data = env(conditions=[cond("verify_exact", True)])
        self.assert_ok(data)
        self.assert_refused(data, "preauth_condition_failed", verdict=dict(w.slice_verdict(), verify="blob"))
        for value in (None, "", "EXACT", 1, w.MISSING):
            with self.subTest(verify=repr(value)):
                verdict = w.slice_verdict()
                if value is w.MISSING:
                    del verdict["verify"]
                else:
                    verdict["verify"] = value
                self.assert_refused(data, "preauth_condition_unproven", verdict=verdict)

    def test_the_review_exact_condition(self):
        data = env(conditions=[cond("review_exact", True)])
        self.assert_ok(data)
        self.assert_refused(data, "preauth_condition_failed", verdict=dict(w.slice_verdict(), review="older"))
        for value in (None, "", "Exact", 1, w.MISSING):
            with self.subTest(review=repr(value)):
                verdict = w.slice_verdict()
                if value is w.MISSING:
                    del verdict["review"]
                else:
                    verdict["review"] = value
                self.assert_refused(data, "preauth_condition_unproven", verdict=verdict)

    def test_every_condition_must_hold(self):
        good = [cond("head", w.HEAD), cond("pr", 50), cond("verify_exact", True), cond("review_exact", True)]
        self.assert_ok(env(conditions=good))
        for index, bad in enumerate((cond("head", "e" * 40), cond("pr", 7))):
            with self.subTest(bad=bad):
                conditions = list(good)
                conditions.insert(index * 3, bad)
                self.assert_refused(env(conditions=conditions), "preauth_condition_failed")
        self.assert_refused(env(conditions=good + [cond("head", "e" * 40)]), "preauth_condition_failed")

    def test_an_unproven_condition_beats_a_later_satisfied_one(self):
        self.assert_refused(env(conditions=[cond("verify_exact", True), cond("head", w.HEAD)]),
                            "preauth_condition_unproven", verdict=dict(w.slice_verdict(), verify=None))

    def test_a_refused_envelope_does_not_stop_a_later_valid_one(self):
        stub = w.StubPreauth([("ok", w.ok_result("env-1")), ("ok", w.ok_result("env-2"))])
        bad = env(conditions=[cond("head", "e" * 40)])
        good = env(id="env-2", nonce="nonce-2", conditions=[cond("head", w.HEAD)])
        decision = self.authorize(stub, envelopes=(("a.json", bad), ("b.json", good)))
        self.assertTrue(decision.get("ok"), decision)
        self.assertEqual(decision.get("envelope_id"), "env-2")
        self.assertEqual(len(stub.calls), 2)

    def test_a_refused_check_is_reported_before_any_condition(self):
        self.assert_refused(env(conditions=[cond("head", "e" * 40)]), "envelope_expired",
                            outcomes=[("refuse", "envelope_expired")])


# --------------------------------------------------------------- AC-003 the envelope review block
class ReviewBlockTest(C1Case):
    def test_the_lane_reviewer_login_is_accepted(self):
        self.assert_ok(env(review={"t3_reviewer_login": REVIEWER}))

    def test_another_login_is_a_mismatch(self):
        for login in ("reviewer[bot]", "Rizzstack-Reviewer[bot]", REVIEWER + " ", " " + REVIEWER,
                      "rizzstack-reviewer", "mojomast", "rizzstack-coordinator[bot]", ""):
            with self.subTest(login=login):
                self.assert_refused(env(review={"t3_reviewer_login": login}), "preauth_review_mismatch")

    def test_a_missing_extra_or_non_string_review_field_is_unproven(self):
        for review in ({}, {"packet_sha256": "0" * 64},
                       {"t3_reviewer_login": REVIEWER, "packet_sha256": "0" * 64},
                       {"t3_reviewer_login": REVIEWER, "extra": None},
                       {"T3_reviewer_login": REVIEWER}, {"t3_reviewer_login": None},
                       {"t3_reviewer_login": [REVIEWER]}, {"t3_reviewer_login": 1}):
            with self.subTest(review=review):
                self.assert_refused(env(review=review), "preauth_review_unproven")


# --------------------------------------------------------------- AC-004 contract entry bound to the lease
class EntryBindingTest(C1Case):
    def entry(self, **overrides):
        value = {"repo": w.REPO, "slice": "s", "contract_sha256": w.CONTRACT, "source_rev": w.BASE_TIP,
                 "max_tier": "T3"}
        value.update(overrides)
        return value

    def test_a_matching_slice_and_source_rev_authorize(self):
        self.assert_ok(env(contracts=[self.entry()]))

    def test_another_slice_is_refused(self):
        for name in ("t", "S", "s ", "", "feat/s"):
            with self.subTest(slice=name):
                self.assert_refused(env(contracts=[self.entry(slice=name)]), "preauth_slice_mismatch")

    def test_another_source_rev_is_refused(self):
        for rev in ("e" * 40, w.BASE_TIP.upper(), w.BASE_TIP[:39], w.BASE_TIP[:12], "", None):
            with self.subTest(rev=rev):
                self.assert_refused(env(contracts=[self.entry(source_rev=rev)]), "preauth_source_rev_mismatch")

    def test_an_unmeasured_lease_source_rev_is_unproven(self):
        for value in (None, "", "xyz", w.BASE_TIP.upper(), w.BASE_TIP[:39], 7, w.MISSING):
            with self.subTest(lease_source_rev=repr(value)):
                self.assert_refused(env(), "preauth_source_rev_unproven", facts=provenance_facts(source_rev=value))

    def test_two_matching_entries_are_ambiguous(self):
        for second in (self.entry(), self.entry(slice="t"), self.entry(source_rev="e" * 40)):
            with self.subTest(second=second):
                self.assert_refused(env(contracts=[self.entry(), second]), "preauth_entry_ambiguous")

    def test_the_first_unmet_binding_is_reported_entry_then_review_then_conditions(self):
        bad_entry = [self.entry(slice="t")]
        bad_review = {"t3_reviewer_login": "reviewer[bot]"}
        bad_conditions = [cond("head", "e" * 40)]
        self.assert_refused(env(contracts=bad_entry, review=bad_review, conditions=bad_conditions),
                            "preauth_slice_mismatch")
        self.assert_refused(env(review=bad_review, conditions=bad_conditions), "preauth_review_mismatch")
        self.assert_refused(env(contracts=[self.entry(source_rev="e" * 40)], review={}), "preauth_source_rev_mismatch")

    def test_entries_for_another_repo_or_contract_are_ignored(self):
        others = [self.entry(repo="mojomast/other", slice="x", source_rev="e" * 40),
                  self.entry(contract_sha256=w.OTHER_CONTRACT, slice="y", source_rev="f" * 40)]
        self.assert_ok(env(contracts=others + [self.entry()]))
        self.assert_ok(env(contracts=[self.entry()] + others))


# --------------------------------------------------------------- AC-005 the lease source_rev is measured
class LeaseSourceRevTest(unittest.TestCase):
    def lease_repo(self, lease):
        repo = Path(tempfile.mkdtemp(prefix="preauth-c1-lease-"))
        self.addCleanup(shutil.rmtree, repo, True)
        w.git(repo, "init", "-q")
        w.git(repo, "checkout", "-q", "-b", "main")
        path = repo / ".rizzstack" / "leases" / "s.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(lease), encoding="utf-8")
        w.git(repo, "add", "-A")
        w.git(repo, "commit", "-qm", "lease")
        w.git(repo, "update-ref", "refs/remotes/origin/main", w.git(repo, "rev-parse", "HEAD"))
        return repo

    def lease(self, **overrides):
        value = {"id": "s", "slice": "s", "branch": "feat/s", "contract_sha256": w.CONTRACT,
                 "source_rev": w.BASE_TIP, "review": {"status": "frozen", "approved_by": "owner"}}
        value.update(overrides)
        for key in [key for key, item in overrides.items() if item is w.MISSING]:
            del value[key]
        return value

    def provenance(self, lease):
        lane = w.load_lane(w.StubPreauth())
        result, reason = lane.base_lease_provenance(str(self.lease_repo(lease)), w.REPO, 50, "feat/s",
                                                    "origin/main")
        self.assertEqual(reason, "lease_provenance_ok")
        self.assertIn("source_rev", result, "the lane must record the base lease's source_rev")
        return result

    def test_the_lease_source_rev_is_recorded(self):
        self.assertEqual(self.provenance(self.lease())["source_rev"], w.BASE_TIP)

    def test_a_missing_or_malformed_lease_source_rev_is_none(self):
        for value in (w.MISSING, None, "", "xyz", w.BASE_TIP[:39], w.BASE_TIP + "0", 7):
            with self.subTest(source_rev=repr(value)):
                provenance = self.provenance(self.lease(source_rev=value))
                self.assertIn("source_rev", provenance)
                self.assertIsNone(provenance["source_rev"])

    def test_an_uppercase_lease_source_rev_is_normalised(self):
        self.assertEqual(self.provenance(self.lease(source_rev=w.BASE_TIP.upper()))["source_rev"], w.BASE_TIP)


# --------------------------------------------------------------- AC-006 main()
class MainConditionTest(w.MainHarness):
    def test_a_satisfied_condition_merges_once_and_records_one_use(self):
        stub = w.StubPreauth([("ok", w.ok_result())])
        code, verdict, merges, ledger, _ = self.run_main(
            stub, merge=True, envelopes=(("e1.json", env(conditions=[cond("head", w.HEAD), cond("pr", 50)])),))
        self.assertEqual(code, 0, verdict)
        self.assertEqual(len(merges), 1)
        self.assertEqual([entry["envelope_id"] for entry in ledger["consumed"]], ["env-1"])

    def test_a_failed_condition_merges_nothing_and_records_nothing(self):
        stub = w.StubPreauth([("ok", w.ok_result())])
        code, verdict, merges, ledger, _ = self.run_main(
            stub, merge=True, envelopes=(("e1.json", env(conditions=[cond("head", "e" * 40)])),))
        self.assertEqual(code, 1)
        self.assertEqual(merges, [])
        self.assertEqual(ledger, w.LEDGER)
        self.assertEqual(verdict["reason"], "preauth_refused")
        self.assertEqual(verdict["preauth"]["refusals"], [{"envelope": "e1.json", "reason": "preauth_condition_failed"}])

    def test_a_review_mismatch_merges_nothing(self):
        stub = w.StubPreauth([("ok", w.ok_result())])
        code, verdict, merges, ledger, _ = self.run_main(
            stub, merge=True, envelopes=(("e1.json", env(review={"t3_reviewer_login": "reviewer[bot]"})),))
        self.assertEqual((code, merges, ledger), (1, [], w.LEDGER))
        self.assertEqual(verdict["preauth"]["refusals"], [{"envelope": "e1.json", "reason": "preauth_review_mismatch"}])

    def test_the_store_lock_is_held_across_verify_merge(self):
        seen = []

        def verify(*args, **kwargs):
            seen.append(w.lock_is_held(self.root))
            return {"verified": True, "merged": True, "head": w.HEAD, "merge_sha": "1" * 40}

        stub = w.StubPreauth([("ok", w.ok_result())])
        code, verdict, merges, _, _ = self.run_main(stub, merge=True, patches={"verify_merge": verify})
        self.assertEqual(code, 0, verdict)
        self.assertEqual(seen, [True], "the ledger lock must stay held until verify_merge returns")
        self.assertFalse(w.lock_is_held(self.root), "and be released afterwards")

    def test_every_new_reason_is_a_named_lane_reason(self):
        lane = w.load_lane(w.StubPreauth())
        text = Path(w.LANE_PATH).read_text(encoding="utf-8")
        for reason in REASONS_C1:
            with self.subTest(reason=reason):
                self.assertIn('"%s"' % reason, text)
                self.assertNotIn(reason, lane.PREAUTH_REASONS, "lane-only reasons stay out of the checker set")


# --------------------------------------------------------------- AC-007 the real checker
class RealConditionTest(w.MainHarness):
    setUpClass = classmethod(w.RealCheckerTest.setUpClass.__func__)
    tearDownClass = classmethod(w.RealCheckerTest.tearDownClass.__func__)
    envelope = w.RealCheckerTest.envelope
    sign = w.RealCheckerTest.sign
    signed_store = w.RealCheckerTest.signed_store
    real_main = w.RealCheckerTest.real_main

    def test_a_signed_envelope_with_satisfied_conditions_merges_once(self):
        root = self.signed_store(self.envelope(conditions=[cond("head", w.HEAD), cond("verify_exact", True),
                                                           cond("review_exact", True), cond("pr", 50)]))
        code, verdict, merges, ledger, _ = self.real_main(root)
        self.assertEqual(code, 0, verdict)
        self.assertEqual(len(merges), 1)
        self.assertEqual([entry["envelope_id"] for entry in ledger["consumed"]], ["pa-1"])

    def test_signed_envelopes_that_fail_c1_never_merge(self):
        cases = (
            (dict(conditions=[cond("head", "e" * 40)]), "preauth_condition_failed"),
            (dict(review={"t3_reviewer_login": "reviewer[bot]"}), "preauth_review_mismatch"),
            (dict(review={"packet_sha256": "0" * 64}), "preauth_review_unproven"),
            (dict(contracts=[{"repo": w.REPO, "slice": "s", "contract_sha256": w.CONTRACT,
                              "source_rev": "e" * 40, "max_tier": "T3"}]), "preauth_source_rev_mismatch"),
            (dict(contracts=[{"repo": w.REPO, "slice": "t", "contract_sha256": w.CONTRACT,
                              "source_rev": w.BASE_TIP, "max_tier": "T3"}]), "preauth_slice_mismatch"),
            (dict(conditions=[cond("frozen_oracle_identical", True, name="P1")]), "preauth_conditions_unevaluated"),
        )
        for overrides, reason in cases:
            with self.subTest(reason=reason):
                root = self.signed_store(self.envelope(**overrides))
                code, verdict, merges, ledger, _ = self.real_main(root)
                self.assertEqual((code, merges), (1, []), verdict)
                self.assertEqual(ledger, w.LEDGER)
                self.assertEqual(verdict["preauth"]["refusals"], [{"envelope": "e0.json", "reason": reason}])


if __name__ == "__main__":
    unittest.main()
