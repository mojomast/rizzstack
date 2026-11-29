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

import test_merge_lane_v5 as ml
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


class RaisingDict(dict):
    def get(self, key, default=None):
        raise RuntimeError("boom")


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

    def test_other_p_names_are_unevaluated_even_with_a_valid_p2_fact_and_value(self):
        # C1-B1 (GROKCHAT C1-1, C6): only the name P2 is evaluated; P1/P3/P4/P5 and unknown names
        # stay refused even when their fact and value are a valid P2 pair.
        for name in ("P1", "P3", "P4", "P5", "P6", "P0"):
            for fact, value in (("head", w.HEAD), ("pr", 50), ("verify_exact", True), ("review_exact", True)):
                with self.subTest(name=name, fact=fact):
                    self.assert_refused(env(conditions=[cond(fact, value, name=name)]),
                                        "preauth_conditions_unevaluated", checked=False)

    def test_a_valid_p2_condition_next_to_another_p_name_is_still_refused(self):
        for name in ("P1", "P3", "P4", "P5"):
            with self.subTest(name=name):
                self.assert_refused(env(conditions=[cond("head", w.HEAD), cond("pr", 50, name=name)]),
                                    "preauth_conditions_unevaluated", checked=False)

    def test_near_miss_fact_names_are_unevaluated(self):
        # C1-B1 (C4): the fact must equal one of the four names exactly, not by prefix, case or padding.
        for fact in ("review_exact ", "verify_exact_", "verify_exactly", "review_exact2", "head2", "pr_", "heads",
                     "Review_exact", "review-exact", "review_exact\n", "review_exac"):
            with self.subTest(fact=fact):
                self.assert_refused(env(conditions=[cond(fact, True)]), "preauth_conditions_unevaluated",
                                    checked=False)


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
        self.assert_refused(data, "preauth_condition_failed", verdict=dict(w.slice_verdict(), review="carried"))
        for value in (None, "", "Exact", 1, "older", "other", w.MISSING):
            with self.subTest(review=repr(value)):
                verdict = w.slice_verdict()
                if value is w.MISSING:
                    del verdict["review"]
                else:
                    verdict["review"] = value
                self.assert_refused(data, "preauth_condition_unproven", verdict=verdict)

    def test_a_missing_or_empty_pr_fact_leaves_head_and_pr_conditions_unproven(self):
        # C1-B1 (B5) and advisory A4: the reason is preauth_condition_unproven, never an exception, never ok.
        for fact, value in (("head", w.HEAD), ("pr", 50)):
            for pr in (None, {}, [], "x"):
                with self.subTest(fact=fact, pr=repr(pr)):
                    facts = w.slice_facts()
                    if pr is None:
                        del facts["pr"]
                    else:
                        facts["pr"] = pr
                    self.assert_refused(env(conditions=[cond(fact, value)]), "preauth_condition_unproven",
                                        facts=facts)

    def test_a_fault_while_evaluating_never_authorizes(self):
        # C1-B1 (B2/B3/B6): a fault must raise (preauthorize() turns it into preauth_internal_error) or
        # refuse. It must never read as a satisfied condition.
        facts = facts_with()
        facts["pr"] = RaisingDict(facts["pr"])
        for conditions in ([cond("pr", 50)], [cond("head", w.HEAD)]):
            with self.subTest(conditions=repr(conditions)):
                try:
                    stub, decision = self.run_one(env(conditions=conditions), facts=facts)
                except RuntimeError:
                    continue
                self.assertFalse(decision.get("ok"), decision)

    def test_review_exact_is_not_proven_by_owner_review(self):
        # C1-B1 (A7): review_exact reads the reviewer verdict field only.
        verdict = w.slice_verdict()
        verdict["review"] = None
        verdict["owner_review"] = "exact"
        self.assert_refused(env(conditions=[cond("review_exact", True)]), "preauth_condition_unproven",
                            verdict=verdict)

    def sensitive_verdict(self):
        verdict = w.slice_verdict()
        verdict.update(sensitive_files=[".github/workflows/ci.yml"], owner_review="exact")
        return verdict

    def test_conditions_are_evaluated_for_a_sensitive_owner_reviewed_verdict(self):
        # C1-2-A1 (GROKCHAT N9): a verdict that carries sensitive files and an owner review must not
        # switch the condition evaluation off.
        verdict = self.sensitive_verdict()
        self.assert_refused(env(conditions=[cond("head", "e" * 40)]), "preauth_condition_failed", verdict=verdict)
        self.assert_refused(env(conditions=[cond("pr", 7)]), "preauth_condition_failed", verdict=verdict)
        self.assert_ok(env(conditions=[cond("head", w.HEAD)]), verdict=verdict)

    def test_a_t1_verdict_without_a_review_leaves_review_exact_unproven(self):
        # C1-2-A1: a T1 slice needs no review, so decide() leaves review None; that is unproven, never exact.
        verdict = w.slice_verdict(tier="T1")
        verdict["review"] = None
        self.assert_refused(env(conditions=[cond("review_exact", True)]), "preauth_condition_unproven",
                            verdict=verdict)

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


class DecideDriftTest(C1Case):
    """Advisory A3: the strings _measured_condition reads are the ones the real decide() writes.

    main() tests stub decide(); here the verdict comes from the real decide(), so a renamed
    "exact"/"blob"/"carried" string breaks this test instead of silently turning every condition
    into "unproven".
    """

    def real_verdict(self, verify, review):
        value = ml.facts(**review)
        value["class"] = ml.lane.SLICE
        value["verify"] = verify
        verdict = ml.lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        return verdict

    EXACT_VERIFY = {"provenance": dict(ml.PROVENANCE), "records": [ml.verify()], "compare": {}}
    BLOB_VERIFY = {"provenance": dict(ml.PROVENANCE), "records": [ml.verify(ml.OLDER)],
                   "compare": {ml.OLDER: {"status": "ahead", "files": ["CHANGELOG.md"]}}}

    def verdicts(self):
        return {
            "exact": self.real_verdict(self.EXACT_VERIFY, {}),
            "blob": self.real_verdict(self.BLOB_VERIFY, {}),
            "carried": self.real_verdict(self.EXACT_VERIFY, {"reviews": [ml.approve(ml.OLDER)],
                                                              "review_carry": ml.carry(ml.OLDER)}),
        }

    def test_the_real_decide_strings_are_what_the_conditions_expect(self):
        verdicts = self.verdicts()
        self.assertEqual((verdicts["exact"]["verify"], verdicts["exact"]["review"]), ("exact", "exact"))
        self.assertEqual(verdicts["blob"]["verify"], "blob")
        self.assertEqual(verdicts["carried"]["review"], "carried")
        exact_both = env(conditions=[cond("head", w.HEAD), cond("verify_exact", True), cond("review_exact", True)])
        self.assert_ok(exact_both, verdict=verdicts["exact"])

    def test_a_blob_verify_fails_verify_exact_and_a_carried_review_fails_review_exact(self):
        verdicts = self.verdicts()
        self.assert_refused(env(conditions=[cond("verify_exact", True)]), "preauth_condition_failed",
                            verdict=verdicts["blob"])
        self.assert_refused(env(conditions=[cond("review_exact", True)]), "preauth_condition_failed",
                            verdict=verdicts["carried"])
        self.assert_ok(env(conditions=[cond("verify_exact", True)]), verdict=verdicts["carried"])
        self.assert_ok(env(conditions=[cond("review_exact", True)]), verdict=verdicts["blob"])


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


    def test_an_absent_or_non_object_review_block_is_unproven(self):
        # C1-B1 (E11): the stub checker does not demand a review object, so the lane must.
        value = document()
        del value["review"]
        self.assert_refused(encode(value), "preauth_review_unproven")
        for review in (None, [], "", REVIEWER, 0):
            with self.subTest(review=repr(review)):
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

    def two_envelopes(self, first, second):
        stub = w.StubPreauth([("ok", w.ok_result()), ("ok", w.ok_result())])
        return self.authorize(stub, envelopes=(("e0.json", first), ("e1.json", second)))

    def test_binding_is_evaluated_for_every_envelope_not_only_the_first(self):
        # C1-B1 (H4): a refused first envelope must not switch off the binding for a later one.
        bad_review = env(review={"t3_reviewer_login": "reviewer[bot]"})
        bad_condition = env(conditions=[cond("head", "e" * 40)])
        unknown_condition = env(conditions=[cond("never_true_fact", True)])
        for label, first in (("bad_review", bad_review), ("bad_condition", bad_condition),
                             ("unknown_condition", unknown_condition)):
            for second, reason in ((bad_review, "preauth_review_mismatch"),
                                   (bad_condition, "preauth_condition_failed")):
                with self.subTest(first=label, reason=reason):
                    decision = self.two_envelopes(first, second)
                    self.assertFalse(decision.get("ok"), decision)
                    self.assertEqual(decision["refusals"][-1], {"envelope": "e1.json", "reason": reason})

    def test_zero_or_three_matching_entries_are_ambiguous(self):
        # C1-B1 (F1/F4): exactly one entry, not none and not more than two.
        for label, contracts in (
                ("none", []),
                ("another_repo_only", [self.entry(repo="x/y")]),
                ("three_identical", [self.entry(), self.entry(), self.entry()]),
                ("three_different", [self.entry(), self.entry(slice="t"), self.entry(slice="u")])):
            with self.subTest(case=label):
                self.assert_refused(env(contracts=contracts), "preauth_entry_ambiguous")

    def test_entry_matching_is_exact_not_prefix_case_or_substring(self):
        # C1-B1 (F5-F8): near-miss repo or contract values are other entries and are ignored.
        for label, decoy in (
                ("contract_prefix", self.entry(contract_sha256=w.CONTRACT[:8] + "0" * 56)),
                ("contract_upper", self.entry(contract_sha256=w.CONTRACT.upper())),
                ("repo_upper", self.entry(repo=w.REPO.upper())),
                ("repo_suffix", self.entry(repo=w.REPO + "-evil")),
                ("repo_prefix", self.entry(repo="evil-" + w.REPO))):
            with self.subTest(decoy=label):
                self.assert_ok(env(contracts=[decoy, self.entry()]))
                self.assert_ok(env(contracts=[self.entry(), decoy]))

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

    def test_the_lease_source_rev_ignores_other_lease_fields(self):
        # C1-B1 (G5): only the lease's own source_rev counts, never another sha-looking field.
        other = {"head": w.HEAD, "contract_source_rev": w.HEAD, "base": w.HEAD, "rev": w.HEAD}
        for value in (w.MISSING, None, "bad"):
            with self.subTest(source_rev=repr(value)):
                provenance = self.provenance(self.lease(source_rev=value, **other))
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

    def test_a_fault_in_each_c1_helper_is_an_internal_error_and_merges_nothing(self):
        # C1-B1 (B2/B3/B6) at main(): a fault in the evaluation never merges, records nothing and
        # releases the lock; the output carries only the named reason.
        def boom(*args, **kwargs):
            raise RuntimeError("boom")

        for name in ("_conditions_reason", "_review_reason", "_entry_reason", "_measured_condition"):
            with self.subTest(helper=name):
                stub = w.StubPreauth([("ok", w.ok_result())])
                code, verdict, merges, ledger, text = self.run_main(
                    stub, merge=True, envelopes=(("e1.json", env(conditions=[cond("pr", 50)])),),
                    patches={name: boom})
                self.assertEqual(code, 1, verdict)
                self.assertEqual(merges, [])
                self.assertEqual(ledger, w.LEDGER)
                self.assertEqual(verdict["preauth"], {"ok": False, "reason": "preauth_internal_error"})
                self.assertNotIn("boom", text)
                self.assertFalse(w.lock_is_held(self.root))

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

    # ----------------------------------------------- narrow-only: conditions never widen decide()
    def decide_main(self, root, facts):
        """main() with the REAL decide(): only the network, the gate run and the review carry are replaced."""
        return self.run_main(self.checker, merge=True, store=root, repo=self.repo.path, facts=facts,
                             patches=lambda lane: {"measure_base_rev": self.need(lane, "measure_base_rev"),
                                                   "decide": lane.decide})

    def decide_facts(self, records=True, reviews=None, files=("scripts/x.py",)):
        value = ml.facts(reviews=reviews if reviews is not None else [ml.approve()])
        value["class"] = ml.lane.SLICE
        base = w.slice_facts()
        value["pr"].update(base["pr"], files=list(files))
        value["verify"] = {
            "provenance": base["verify"]["provenance"], "compare": {},
            "records": [ml.verify(w.HEAD, repo=w.REPO, slice="s", contract_sha256=w.CONTRACT)] if records else [],
        }
        return value

    SATISFIED = [cond("head", w.HEAD), cond("pr", 50), cond("verify_exact", True), cond("review_exact", True)]

    def test_the_real_decide_verdict_plus_a_satisfied_signed_envelope_merges_once(self):
        # control for the narrow-only test below: these facts do pass decide()
        root = self.signed_store(self.envelope(conditions=self.SATISFIED))
        code, verdict, merges, ledger, _ = self.decide_main(root, self.decide_facts())
        self.assertEqual((code, len(merges), verdict.get("reason")), (0, 1, "reviewed"), verdict)
        self.assertEqual([entry["envelope_id"] for entry in ledger["consumed"]], ["pa-1"])

    def test_a_satisfied_signed_envelope_never_widens_what_decide_refuses(self):
        # Conditions only narrow: a correctly signed, fully satisfied envelope cannot merge a PR that
        # decide() refuses, and nothing is recorded.
        rejection = dict(ml.approve(), state="CHANGES_REQUESTED", body="no", submitted_at="2026-11-26T01:00:00Z")
        approval = dict(ml.approve(), submitted_at="2026-11-26T00:00:00Z")
        cases = (
            ("verify_evidence_missing", self.decide_facts(records=False)),
            ("review_changes_requested", self.decide_facts(reviews=[approval, rejection])),
            ("owner_review_missing", self.decide_facts(files=(".github/workflows/ci.yml",))),
        )
        for conditions in (self.SATISFIED, []):
            for reason, facts in cases:
                with self.subTest(refused_by=reason, conditions=len(conditions)):
                    root = self.signed_store(self.envelope(conditions=conditions))
                    code, verdict, merges, ledger, _ = self.decide_main(root, facts)
                    self.assertEqual((code, merges), (1, []), verdict)
                    self.assertEqual(verdict["reason"], reason)
                    self.assertFalse(verdict["merge"])
                    self.assertEqual(ledger, w.LEDGER, "no use may be recorded")
                    self.assertFalse((verdict.get("preauth") or {}).get("ok"), verdict)


if __name__ == "__main__":
    unittest.main()
