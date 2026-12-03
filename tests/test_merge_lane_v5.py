"""Contract for merge-lane v5: slice and non-slice pull requests.

Owner-approved policy (2026-11-25): a non-slice PR merges on an independent
review at its exact head plus green checks; a slice PR additionally needs
verify evidence at the exact head (or blob equality for every changed file).
Neither class may merge on the other class's evidence, and the class must come
from the lease/tamper classifier -- an unknown class fails closed.
"""

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "merge_lane_v5.py"
sys.path.insert(0, str(ROOT / "scripts"))

import merge_lane_v5 as lane  # noqa: E402

HEAD = "a" * 40
OLDER = "b" * 40
BASE = "c" * 40
SLICE_SOURCE_REV = "8" * 40

#: The provenance a slice verify record must carry: the frozen base lease's
#: repo slug, slice id and contract sha256.
PROVENANCE = {
    "repo": "mojomast/workflow",
    "pr": 7,
    "slice": "wave-b-b3",
    "contract_sha256": "e" * 64,
    "lease": ".rizzstack/leases/wave-b-b3.json",
}

FIXTURES = Path(__file__).resolve().parent / "fixtures"

#: sha256 of the shared policy block and the shared fixtures.  The lease/tamper
#: gate (workflow, vendored into hyvv) asserts the same values, so the two
#: copies cannot drift silently.
# The pinned hash of the shared gate/lane policy block lives in one fixture both suites read.
SHARED_POLICY_SHA256 = (Path(__file__).resolve().parent / "fixtures" / "shared_policy.sha256").read_text(
    encoding="ascii").strip()
REVIEW_LINES_SHA256 = "ac2de684dd22fceed5aa2f18ac6d7d6f8c101c0fd67a619d2a2c6a663642311b"
CARRY_FIXTURES_SHA256 = "33435d738b84742c8e2b5cfa3e153cf20921fb7a1985f808bbde68603941165e"
SHARED_BLOCK_BEGIN = "# --- BEGIN SHARED GATE POLICY"
SHARED_BLOCK_END = "# --- END SHARED GATE POLICY -------------------------------------------------"


def shared_policy_block():
    text = SCRIPT.read_text(encoding="utf-8")
    start = text.index(SHARED_BLOCK_BEGIN)
    end = text.index(SHARED_BLOCK_END) + len(SHARED_BLOCK_END)
    return text[start:end]


def approve(head=HEAD, state="COMMENTED", body=None):
    return {
        "state": state,
        "commit_id": head,
        "author": "rizzstack-reviewer[bot]",
        "body": body
        if body is not None
        else "APPROVE (independent review at %s, hermes family)\n\nVERDICT: approve" % head,
    }


def owner_approve(head=HEAD, state="COMMENTED", body=None):
    return {
        "state": state,
        "commit_id": head,
        "author": "mojomast",
        "body": body
        if body is not None
        else "APPROVE (owner) at %s\n\nOne-time owner decision." % head,
    }


def gate_record(ok=True, ran=True, reason=None, tail=""):
    return {
        "ran": ran,
        "ok": ok,
        "reason": reason or ("gate_ok" if ok else "gate_failed"),
        "script_ref": "origin/main",
        "script_sha": "c" * 40,
        "base": "d" * 40,
        "head": HEAD,
        "exit_code": 0 if ok else 1,
        "output_tail": tail,
    }


def facts(**overrides):
    value = {
        "pr": {
            "state": "OPEN",
            "is_draft": False,
            "mergeable": True,
            "merge_state_status": "CLEAN",
            "head": HEAD,
            "files": ["bundlebees_plugin/example.py", "tests/test_example.py"],
        },
        "class": lane.NON_SLICE,
        "reviews": [approve()],
        "checks": [
            {"name": "ci-gate", "status": "completed", "conclusion": "success", "head": HEAD},
            {"name": "gitleaks", "status": "completed", "conclusion": "success", "head": HEAD},
        ],
        "required_checks": ["ci-gate"],
        "verify": {"records": [], "compare": {}, "provenance": dict(PROVENANCE)},
        "lease_tamper": gate_record(),
        "owner_held": False,
    }
    for key, override in overrides.items():
        if key == "pr" and isinstance(override, dict):
            value["pr"] = {**value["pr"], **override}
        else:
            value[key] = override
    return value


def verify(sha=HEAD, ok=True, record="verify-results/landed.json", **provenance):
    value = {
        "record": record,
        "sha": sha,
        "ok": ok,
        "repo": PROVENANCE["repo"],
        "slice": PROVENANCE["slice"],
        "contract_sha256": PROVENANCE["contract_sha256"],
    }
    value.update(provenance)
    return value


def carry(sha=OLDER, head=HEAD, ok=True, reason=None):
    """A lane-measured review carry-forward record for ``sha``."""
    return {
        sha: {
            "review_sha": sha,
            "base": "c" * 40,
            "head": head,
            "ok": ok,
            "reason": reason or (lane.CARRY_OK if ok else lane.CARRY_CONTENT_CHANGED),
            "detail": "",
        }
    }


class NonSliceTests(unittest.TestCase):
    def test_review_and_green_checks_merge_without_verify_evidence(self):
        verdict = lane.decide(facts())
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["class"], lane.NON_SLICE)
        self.assertEqual(verdict["reason"], "reviewed")
        self.assertIsNone(verdict["verify"])

    def test_leftover_verify_evidence_is_not_required_but_does_not_block(self):
        value = facts(verify={"records": [verify(OLDER)], "compare": {}})
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertIsNone(verdict["verify"])

    def test_missing_review_refuses_even_with_exact_verify(self):
        value = facts(reviews=[], verify={"records": [verify()], "compare": {}})
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_missing")

    def test_review_at_an_older_head_without_carry_evidence_is_not_an_approval(self):
        value = facts(reviews=[approve(OLDER)])
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_carry_unmeasured")

    def test_changes_requested_at_head_blocks_even_with_an_approve(self):
        value = facts(reviews=[
            approve(),
            {"state": "CHANGES_REQUESTED", "commit_id": HEAD, "body": "CHANGES REQUESTED"},
        ])
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_changes_requested")

    def test_github_approved_state_at_head_passes(self):
        value = facts(reviews=[{"state": "APPROVED", "commit_id": HEAD, "body": "", "author": "rizzstack-reviewer[bot]"}])
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)

    def test_commented_review_must_name_an_independent_review(self):
        value = facts(reviews=[approve(body="APPROVE\n\nlooks fine")])
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_missing")

    def test_approve_question_is_not_an_approval(self):
        value = facts(reviews=[approve(body="APPROVE? NO - not an independent review")])
        self.assertEqual(lane.decide(value)["reason"], "review_missing")

    def test_a_denial_is_not_an_approval(self):
        value = facts(reviews=[approve(body="APPROVE (not an independent review at %s)" % HEAD)])
        self.assertEqual(lane.decide(value)["reason"], "review_missing")

    def test_commented_approved_word_is_not_an_approval(self):
        value = facts(reviews=[approve(body="APPROVED (independent review at %s)" % HEAD)])
        self.assertEqual(lane.decide(value)["reason"], "review_missing")

    def test_textual_changes_requested_at_head_blocks(self):
        value = facts(reviews=[
            approve(),
            {"state": "COMMENTED", "commit_id": HEAD,
             "body": "CHANGES REQUESTED (independent review at %s)" % HEAD},
        ])
        self.assertEqual(lane.decide(value)["reason"], "review_changes_requested")

    def test_markdown_bold_approve_form_passes(self):
        value = facts(reviews=[approve(body="**APPROVE** (independent review at %s)" % HEAD)])
        self.assertTrue(lane.decide(value)["merge"])


class ReviewCarryForwardTests(unittest.TestCase):
    """Owner rule: a review at an earlier head carries over a base-merge-only update.

    The decision core consumes the lane-measured carry records; the git
    predicate itself is covered by ReviewCarryMeasurementTests below.
    """

    def test_a_carried_independent_review_merges(self):
        verdict = lane.decide(facts(reviews=[approve(OLDER)], review_carry=carry(OLDER)))
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["review"], lane.REVIEW_MATCH_CARRIED)
        self.assertEqual(verdict["reason"], "reviewed")

    def test_an_exact_head_review_is_preferred_and_needs_no_carry(self):
        verdict = lane.decide(facts(reviews=[approve(OLDER), approve()], review_carry={}))
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["review"], lane.REVIEW_MATCH_EXACT)

    def test_an_authored_commit_after_the_review_refuses_named(self):
        value = facts(reviews=[approve(OLDER)],
                      review_carry=carry(OLDER, ok=False, reason=lane.CARRY_AUTHORED_COMMIT))
        self.assertEqual(lane.decide(value)["reason"], "review_carry_authored_commit")

    def test_a_content_change_after_the_review_refuses_named(self):
        value = facts(reviews=[approve(OLDER)],
                      review_carry=carry(OLDER, ok=False, reason=lane.CARRY_CONTENT_CHANGED))
        self.assertEqual(lane.decide(value)["reason"], "review_carry_content_changed")

    def test_a_merge_of_an_unrelated_branch_refuses_named(self):
        value = facts(reviews=[approve(OLDER)],
                      review_carry=carry(OLDER, ok=False, reason=lane.CARRY_UNRELATED_MERGE))
        self.assertEqual(lane.decide(value)["reason"], "review_carry_unrelated_merge")

    def test_a_review_rewritten_away_refuses_named(self):
        value = facts(reviews=[approve(OLDER)],
                      review_carry=carry(OLDER, ok=False, reason=lane.CARRY_NOT_ANCESTOR))
        self.assertEqual(lane.decide(value)["reason"], "review_not_ancestor")

    def test_missing_carry_evidence_fails_closed(self):
        self.assertEqual(lane.decide(facts(reviews=[approve(OLDER)]))["reason"],
                         "review_carry_unmeasured")

    def test_a_record_measured_for_another_head_is_stale(self):
        value = facts(reviews=[approve(OLDER)], review_carry=carry(OLDER, head="e" * 40))
        self.assertEqual(lane.decide(value)["reason"], "review_carry_stale")

    def test_an_unknown_record_reason_is_invalid(self):
        value = facts(reviews=[approve(OLDER)], review_carry=carry(OLDER, ok=False, reason="because"))
        self.assertEqual(lane.decide(value)["reason"], "review_carry_invalid")

    def test_a_carried_review_still_needs_the_slice_verify_record(self):
        value = facts(reviews=[approve(OLDER)], review_carry=carry(OLDER))
        value["class"] = lane.SLICE
        value["verify"] = {"records": [], "compare": {}, "provenance": dict(PROVENANCE)}
        self.assertEqual(lane.decide(value)["reason"], "verify_evidence_missing")

    def test_a_carried_owner_review_satisfies_the_extra_gate(self):
        value = facts(pr={"files": [".github/workflows/ci.yml"]},
                      reviews=[approve(OLDER), owner_approve(OLDER)],
                      review_carry=carry(OLDER))
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["review"], lane.REVIEW_MATCH_CARRIED)
        self.assertEqual(verdict["owner_review"], lane.REVIEW_MATCH_CARRIED)

    def test_a_carried_owner_review_needs_its_own_carry_record(self):
        value = facts(pr={"files": [".github/workflows/ci.yml"]},
                      reviews=[approve(), owner_approve(OLDER)],
                      review_carry={})
        self.assertEqual(lane.decide(value)["reason"], "review_carry_unmeasured")

    def test_a_gate_change_still_needs_the_owner_review_when_the_independent_review_carries(self):
        value = facts(pr={"files": [".github/scripts/lease_tamper.py"]},
                      reviews=[approve(OLDER)], review_carry=carry(OLDER))
        self.assertEqual(lane.decide(value)["reason"], "owner_review_missing")


class SliceTests(unittest.TestCase):
    def test_slice_needs_verify_evidence_at_the_exact_head(self):
        value = facts(class_=None)
        value["class"] = lane.SLICE
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_evidence_missing")

    def test_slice_with_exact_verify_and_review_merges(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["verify"], "exact")

    def test_slice_with_blob_equal_verify_at_an_ancestor_merges(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "provenance": dict(PROVENANCE),
            "records": [verify(OLDER)],
            "compare": {OLDER: {"status": "ahead", "files": ["CHANGELOG.md"]}},
        }
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["verify"], "blob")

    def test_slice_blob_equality_fails_when_a_pr_file_changed(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "provenance": dict(PROVENANCE),
            "records": [verify(OLDER)],
            "compare": {OLDER: {"status": "ahead", "files": ["tests/test_example.py"]}},
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_at_older_head")

    def test_slice_truncated_compare_is_inconclusive(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "provenance": dict(PROVENANCE),
            "records": [verify(OLDER)],
            "compare": {OLDER: {"status": "ahead", "files": ["f%d" % n for n in range(300)]}},
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_blob_check_inconclusive")

    def test_slice_verify_record_not_ok_at_head_fails_closed(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify(ok=False)], "compare": {}}
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_failed_at_head")

    def test_slice_failed_verify_at_head_blocks_an_older_blob_match(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "provenance": dict(PROVENANCE),
            "records": [verify(HEAD, ok=False, record="verify-results/att_head.json"),
                        verify(OLDER)],
            "compare": {OLDER: {"status": "ahead", "files": ["CHANGELOG.md"]}},
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_failed_at_head")

    def test_slice_truncated_compare_does_not_shadow_a_later_proof(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "provenance": dict(PROVENANCE),
            "records": [verify(OLDER), verify("c" * 40)],
            "compare": {
                OLDER: {"status": "ahead", "files": ["f%d" % n for n in range(300)]},
                "c" * 40: {"status": "ahead", "files": ["CHANGELOG.md"]},
            },
        }
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["verify"], "blob")

    def test_slice_exact_verify_with_review_at_an_older_head_without_carry_refuses(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        value["reviews"] = [approve(OLDER)]
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_carry_unmeasured")

    def test_slice_explicit_null_compare_proves_identical_trees(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "provenance": dict(PROVENANCE),
            "records": [verify(OLDER)],
            "compare": {OLDER: {"status": "identical", "files": None}},
        }
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["verify"], "blob")

    def test_slice_compare_without_a_files_key_is_inconclusive(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "provenance": dict(PROVENANCE),
            "records": [verify(OLDER)],
            "compare": {OLDER: {"status": "ahead"}},
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_blob_check_inconclusive")

    def test_slice_still_needs_the_review(self):
        value = facts(reviews=[])
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_missing")

    def test_slice_t1_with_valid_verify_merges_without_review(self):
        value = facts(
            reviews=[],
            lease_tamper=gate_record(tail="lease-tamper: class=slice TIER=T1"),
        )
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["reason"], "t1_verified")
        self.assertEqual(verdict["tier"], "T1")
        self.assertIsNone(verdict["review"])

    def test_slice_t1_with_a_rejection_at_head_does_not_merge(self):
        value = facts(
            reviews=[{"state": "CHANGES_REQUESTED", "commit_id": HEAD, "author": "reviewer",
                      "body": "CHANGES REQUESTED at %s" % HEAD}],
            lease_tamper=gate_record(tail="lease-tamper: class=slice TIER=T1"),
        )
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"], verdict)
        self.assertEqual(verdict["reason"], "review_changes_requested")

    def test_slice_t1_with_a_head_approval_still_merges(self):
        value = facts(
            reviews=[approve()],
            lease_tamper=gate_record(tail="lease-tamper: class=slice TIER=T1"),
        )
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["review"], lane.REVIEW_MATCH_EXACT)

    def test_slice_t3_still_needs_the_review(self):
        value = facts(
            reviews=[],
            lease_tamper=gate_record(tail="lease-tamper: class=slice TIER=T3"),
        )
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        self.assertEqual(lane.decide(value)["reason"], "review_missing")

    def test_a_missing_tier_is_t3(self):
        value = facts(
            reviews=[],
            lease_tamper=gate_record(tail="lease-tamper: class=slice"),
        )
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [verify()], "compare": {}}
        verdict = lane.decide(value)
        self.assertEqual(verdict["reason"], "review_missing")
        self.assertEqual(verdict["tier"], "T3")

    def test_non_slice_t1_still_needs_the_review(self):
        value = facts(
            reviews=[],
            lease_tamper=gate_record(tail="lease-tamper: class=non-slice TIER=T1"),
        )
        self.assertEqual(lane.decide(value)["reason"], "review_missing")

    def test_slice_t1_without_verify_refuses(self):
        value = facts(
            reviews=[],
            lease_tamper=gate_record(tail="lease-tamper: class=slice TIER=T1"),
        )
        value["class"] = lane.SLICE
        value["verify"] = {"provenance": dict(PROVENANCE), "records": [], "compare": {}}
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_evidence_missing")

    def test_a_valid_record_from_another_repo_at_a_blob_equal_sha_is_refused(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "records": [verify(OLDER, repo="mojomast/bundlebees")],
            "compare": {OLDER: {"status": "ahead", "files": ["CHANGELOG.md"]}},
            "provenance": dict(PROVENANCE),
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_provenance_mismatch")

    def test_a_valid_record_from_another_slice_at_a_blob_equal_sha_is_refused(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "records": [verify(OLDER, slice="wave-c-c3")],
            "compare": {OLDER: {"status": "ahead", "files": ["CHANGELOG.md"]}},
            "provenance": dict(PROVENANCE),
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_provenance_mismatch")

    def test_a_record_for_another_contract_of_the_same_slice_is_refused(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "records": [verify(HEAD, contract_sha256="f" * 64)],
            "compare": {},
            "provenance": dict(PROVENANCE),
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_provenance_mismatch")

    def test_a_record_without_provenance_is_not_evidence(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "records": [{"record": "verify-results/att_legacy.json", "sha": HEAD, "ok": True}],
            "compare": {},
            "provenance": dict(PROVENANCE),
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_provenance_mismatch")

    def test_a_slice_without_a_base_lease_provenance_fails_closed(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {"records": [verify()], "compare": {}, "provenance": None}
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_provenance_missing")

    def test_a_foreign_failed_record_at_the_head_does_not_fail_this_slice(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "records": [verify(HEAD, ok=False, repo="mojomast/uirizz"), verify()],
            "compare": {},
            "provenance": dict(PROVENANCE),
        }
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["verify"], "exact")

    def test_a_record_naming_another_pr_is_refused(self):
        value = facts()
        value["class"] = lane.SLICE
        value["verify"] = {
            "records": [verify(HEAD, pr=99)],
            "compare": {},
            "provenance": dict(PROVENANCE),
        }
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_provenance_mismatch")


class GateTests(unittest.TestCase):
    def test_owner_gate_blocks_both_classes(self):
        for pull_class in (lane.SLICE, lane.NON_SLICE):
            value = facts(owner_held=True)
            value["class"] = pull_class
            self.assertEqual(lane.decide(value)["reason"], "owner_gate")

    def test_owner_gate_fact_must_be_explicit(self):
        value = facts()
        del value["owner_held"]
        self.assertEqual(lane.decide(value)["reason"], "owner_gate_unknown")
        self.assertEqual(lane.decide(facts(owner_held=None))["reason"], "owner_gate_unknown")

    def test_unknown_class_fails_closed(self):
        value = facts()
        value["class"] = None
        self.assertEqual(lane.decide(value)["reason"], "class_unknown")

    def test_checks_pending_and_failed_and_missing(self):
        pending = facts(checks=[
            {"name": "ci-gate", "status": "in_progress", "conclusion": None, "head": HEAD}])
        failed = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "failure", "head": HEAD}])
        missing = facts(checks=[])
        self.assertEqual(lane.decide(pending)["reason"], "checks_pending")
        self.assertEqual(lane.decide(failed)["reason"], "checks_failed")
        self.assertEqual(lane.decide(missing)["reason"], "checks_missing")

    def test_unattributed_or_unnamed_checks_are_not_evidence(self):
        unattributed = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "success"}])
        unnamed = facts(checks=[
            {"status": "completed", "conclusion": "success", "head": HEAD}])
        self.assertEqual(lane.decide(unattributed)["reason"], "checks_unattributed")
        self.assertEqual(lane.decide(unnamed)["reason"], "checks_invalid")

    def test_newest_run_per_check_name_wins(self):
        # An old failure is superseded by a newer success on the same name.
        green = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "failure", "head": HEAD,
             "completed_at": "2026-11-26T00:10:00Z"},
            {"name": "ci-gate", "status": "completed", "conclusion": "success", "head": HEAD,
             "completed_at": "2026-11-26T00:20:00Z"},
        ])
        # A newer pending run supersedes an old success.
        pending = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "success", "head": HEAD,
             "completed_at": "2026-11-26T00:10:00Z"},
            {"name": "ci-gate", "status": "in_progress", "conclusion": None, "head": HEAD,
             "completed_at": "2026-11-26T00:20:00Z"},
        ])
        self.assertTrue(lane.decide(green)["merge"])
        self.assertEqual(lane.decide(pending)["reason"], "checks_pending")

    def test_duplicate_check_names_without_distinct_timestamps_are_ambiguous(self):
        undated = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "failure", "head": HEAD},
            {"name": "ci-gate", "status": "completed", "conclusion": "success", "head": HEAD},
        ])
        equal = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "failure", "head": HEAD,
             "completed_at": "2026-11-26T00:10:00Z"},
            {"name": "ci-gate", "status": "completed", "conclusion": "success", "head": HEAD,
             "completed_at": "2026-11-26T00:10:00Z"},
        ])
        self.assertEqual(lane.decide(undated)["reason"], "checks_ambiguous")
        self.assertEqual(lane.decide(equal)["reason"], "checks_ambiguous")

    def test_a_required_check_missing_at_head_refuses(self):
        value = facts(checks=[
            {"name": "gitleaks", "status": "completed", "conclusion": "success", "head": HEAD}])
        self.assertEqual(lane.decide(value)["reason"], "checks_missing")

    def test_required_checks_fact_must_be_explicit(self):
        value = facts()
        del value["required_checks"]
        self.assertEqual(lane.decide(value)["reason"], "required_checks_missing")

    def test_newest_check_uses_timestamps_not_list_order(self):
        reversed_failure = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "failure", "head": HEAD,
             "completed_at": "2026-11-26T00:20:00Z"},
            {"name": "ci-gate", "status": "completed", "conclusion": "success", "head": HEAD,
             "completed_at": "2026-11-26T00:10:00Z"},
        ])
        self.assertEqual(lane.decide(reversed_failure)["reason"], "checks_failed")

    def test_a_green_check_at_an_older_head_does_not_count(self):
        value = facts(checks=[
            {"name": "ci-gate", "status": "completed", "conclusion": "success", "head": OLDER}])
        self.assertEqual(lane.decide(value)["reason"], "checks_missing")

    def test_pr_state_gates(self):
        self.assertEqual(lane.decide(facts(pr={"is_draft": True}))["reason"], "pr_draft")
        self.assertEqual(lane.decide(facts(pr={"is_draft": None}))["reason"], "pr_draft")
        self.assertEqual(lane.decide(facts(pr={"state": "CLOSED"}))["reason"], "pr_not_open")
        self.assertEqual(lane.decide(facts(pr={"mergeable": False}))["reason"], "pr_not_mergeable")
        self.assertEqual(
            lane.decide(facts(pr={"mergeable": "CONFLICTING"}))["reason"], "pr_not_mergeable")
        self.assertEqual(
            lane.decide(facts(pr={"mergeable": "UNKNOWN"}))["reason"], "pr_not_mergeable")
        self.assertEqual(lane.decide(facts(pr={"mergeable": "MERGEABLE"}))["merge"], True)
        self.assertEqual(
            lane.decide(facts(pr={"merge_state_status": "DIRTY"}))["reason"], "merge_state_dirty")
        self.assertEqual(
            lane.decide(facts(pr={"merge_state_status": "BEHIND"}))["reason"], "merge_state_behind")

    def test_absent_mergeable_or_draft_key_refuses(self):
        value = facts()
        del value["pr"]["mergeable"]
        self.assertEqual(lane.decide(value)["reason"], "pr_not_mergeable")
        value = facts()
        del value["pr"]["is_draft"]
        self.assertEqual(lane.decide(value)["reason"], "pr_draft")

    def test_reviews_must_be_a_list(self):
        self.assertEqual(lane.decide(facts(reviews=1))["reason"], "reviews_invalid")
        self.assertEqual(lane.decide(facts(reviews=None))["reason"], "reviews_invalid")

    def test_files_must_be_a_list_of_paths(self):
        self.assertEqual(lane.decide(facts(pr={"files": "a.py"}))["reason"], "files_invalid")
        self.assertEqual(lane.decide(facts(pr={"files": None}))["reason"], "files_invalid")

    def test_non_dict_facts_are_invalid(self):
        self.assertEqual(lane.decide([])["reason"], "facts_invalid")


class LeaseTamperGateTests(unittest.TestCase):
    def test_missing_gate_record_refuses(self):
        value = facts()
        del value["lease_tamper"]
        self.assertEqual(lane.decide(value)["reason"], "lease_tamper_not_run")

    def test_gate_not_run_refuses(self):
        value = facts(lease_tamper=gate_record(ran=False))
        self.assertEqual(lane.decide(value)["reason"], "lease_tamper_not_run")

    def test_failed_gate_refuses_even_when_every_other_fact_is_green(self):
        value = facts(lease_tamper=gate_record(ok=False))
        self.assertEqual(lane.decide(value)["reason"], "lease_tamper_failed")

    def test_green_gate_merges(self):
        self.assertTrue(lane.decide(facts())["merge"])

    def test_a_failed_gate_is_not_masked_by_an_unknown_class(self):
        value = facts(lease_tamper=gate_record(ok=False))
        value["class"] = None
        self.assertEqual(lane.decide(value)["reason"], "lease_tamper_failed")

    def test_refusal_names_the_gate_reason(self):
        verdict = lane.decide(facts(lease_tamper=gate_record(ok=False)))
        self.assertEqual(verdict["reason"], "lease_tamper_failed")
        self.assertEqual(verdict["lease_tamper"], "gate_failed")


class SensitivePathOwnerReviewTests(unittest.TestCase):
    def test_github_workflow_needs_an_owner_review(self):
        value = facts(pr={"files": [".github/workflows/ci.yml"]})
        self.assertEqual(lane.decide(value)["reason"], "owner_review_missing")

    def test_rizzstack_lease_needs_an_owner_review(self):
        value = facts(pr={"files": [".rizzstack/leases/wave-c-c2.json"]})
        self.assertEqual(lane.decide(value)["reason"], "owner_review_missing")

    def test_lane_code_needs_an_owner_review(self):
        value = facts(pr={"files": ["scripts/merge_lane_v5.py"]})
        self.assertEqual(lane.decide(value)["reason"], "owner_review_missing")

    def test_gate_code_needs_an_owner_review(self):
        value = facts(pr={"files": ["scripts/check_ci_gate.py"]})
        self.assertEqual(lane.decide(value)["reason"], "owner_review_missing")

    def test_policy_needs_an_owner_review(self):
        value = facts(pr={"files": ["policy/merge-lane-v5.md"]})
        self.assertEqual(lane.decide(value)["reason"], "owner_review_missing")

    def test_owner_review_at_head_satisfies_the_extra_gate(self):
        value = facts(pr={"files": [".github/workflows/ci.yml"]},
                      reviews=[approve(), owner_approve()])
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["sensitive_files"], [".github/workflows/ci.yml"])

    def test_owner_review_at_an_older_head_without_carry_evidence_does_not(self):
        value = facts(pr={"files": [".github/workflows/ci.yml"]},
                      reviews=[approve(), owner_approve(OLDER)])
        self.assertEqual(lane.decide(value)["reason"], "review_carry_unmeasured")

    def test_independent_review_does_not_satisfy_the_owner_gate(self):
        value = facts(pr={"files": [".github/scripts/lease_tamper.py"]})
        self.assertEqual(lane.decide(value)["reason"], "owner_review_missing")

    def test_owner_review_does_not_replace_the_independent_review(self):
        value = facts(pr={"files": [".github/workflows/ci.yml"]}, reviews=[owner_approve()])
        self.assertEqual(lane.decide(value)["reason"], "review_missing")

    def test_docs_only_change_needs_no_owner_review(self):
        value = facts(pr={"files": ["docs/readme.md", "README.md"]})
        self.assertTrue(lane.decide(value)["merge"])

    def test_delegate_named_file_is_not_gate_code(self):
        value = facts(pr={"files": ["bundlebees_plugin/delegate.py"]})
        self.assertTrue(lane.decide(value)["merge"])

    def test_owner_changes_requested_at_head_blocks(self):
        value = facts(pr={"files": [".github/workflows/ci.yml"]}, reviews=[
            approve(), owner_approve(),
            {"state": "COMMENTED", "commit_id": HEAD, "body": "CHANGES REQUESTED (owner)"},
        ])
        self.assertEqual(lane.decide(value)["reason"], "review_changes_requested")

    def test_sensitive_paths_are_reported_for_both_classes(self):
        for pull_class in (lane.SLICE, lane.NON_SLICE):
            value = facts(pr={"files": [".rizzstack/contracts/c.json"]},
                          reviews=[approve(), owner_approve()])
            value["class"] = pull_class
            if pull_class == lane.SLICE:
                value["verify"] = {"records": [verify()], "compare": {},
                                   "provenance": dict(PROVENANCE)}
            verdict = lane.decide(value)
            self.assertTrue(verdict["merge"], verdict)
            self.assertEqual(verdict["sensitive_files"], [".rizzstack/contracts/c.json"])


class LeaseTamperRunnerTests(unittest.TestCase):
    """The runner must execute the trusted base copy, never the PR's copy."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self._git("init", "-q")
        self._git("config", "user.email", "t@example.invalid")
        self._git("config", "user.name", "test")
        self.script = self.repo / ".github" / "scripts" / "lease_tamper.py"
        self.script.parent.mkdir(parents=True)
        self.script.write_text("import sys\nprint('trusted gate ok')\nsys.exit(0)\n", encoding="utf-8")
        self._git("add", "-A")
        self._git("commit", "-qm", "trusted gate")
        self.main_sha = self._git("rev-parse", "HEAD").stdout.strip()
        self._git("update-ref", "refs/remotes/origin/main", self.main_sha)
        self.script.write_text("import sys\nprint('head gate must not run')\nsys.exit(1)\n",
                               encoding="utf-8")
        self._git("commit", "-qam", "head edits the gate")
        self.head_sha = self._git("rev-parse", "HEAD").stdout.strip()

    def tearDown(self):
        self._tmp.cleanup()

    def _git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            capture_output=True, text=True, timeout=30, check=True)

    def test_runs_the_trusted_main_copy_not_the_head_copy(self):
        record = lane.run_lease_tamper(
            str(self.repo), self.head_sha, base=self.main_sha,
            number=7, branch="feat/x", fetch=False)
        self.assertTrue(record["ran"], record)
        self.assertTrue(record["ok"], record)
        self.assertEqual(record["script_sha"], self.main_sha)
        self.assertIn("trusted gate ok", record["output_tail"])
        self.assertNotIn("head gate must not run", record["output_tail"])

    def test_a_failing_trusted_gate_refuses(self):
        self.script.write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
        self._git("commit", "-qam", "trusted gate now fails")
        failing_sha = self._git("rev-parse", "HEAD").stdout.strip()
        self._git("update-ref", "refs/remotes/origin/main", failing_sha)
        record = lane.run_lease_tamper(
            str(self.repo), self.head_sha, base=self.main_sha, fetch=False)
        self.assertTrue(record["ran"], record)
        self.assertFalse(record["ok"], record)
        self.assertEqual(record["reason"], "gate_failed")
        self.assertEqual(record["script_sha"], failing_sha)

    def test_a_gate_ref_other_than_origin_main_is_refused(self):
        record = lane.run_lease_tamper(
            str(self.repo), self.head_sha, base=self.main_sha,
            script_ref="origin/dead", fetch=False)
        self.assertFalse(record["ran"], record)
        self.assertFalse(record["ok"], record)
        self.assertEqual(record["reason"], "gate_ref_not_pinned")

    def test_an_unresolvable_pinned_ref_is_not_green_by_absence(self):
        record = lane.run_lease_tamper(
            str(self.repo), self.head_sha, base=self.main_sha,
            script_ref="origin/dead", fetch=False, allow_unpinned=True)
        self.assertFalse(record["ran"], record)
        self.assertFalse(record["ok"], record)
        self.assertEqual(record["reason"], "gate_ref_unresolved")

    def test_the_pinned_gate_sha_is_recorded(self):
        record = lane.run_lease_tamper(
            str(self.repo), self.head_sha, base=self.main_sha, fetch=False)
        self.assertTrue(record["ran"], record)
        self.assertEqual(record["script_sha"], self.main_sha)
        self.assertTrue(record["script_blob"], record)


class ReviewCarryMeasurementTests(unittest.TestCase):
    """The lane's git predicate must match the gate's, case by case."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self._git("init", "-q", "-b", "main")
        self._git("config", "user.email", "t@example.invalid")
        self._git("config", "user.name", "test")
        self._write(".github/scripts/lease_tamper.py", "import sys\nsys.exit(0)\n")
        self._write("src/slice.py", "base\n")
        self.base = self._commit("base")
        self._git("update-ref", "refs/remotes/origin/main", self.base)
        self._git("checkout", "-q", "-b", "feat/x")
        self._write("src/slice.py", "reviewed\n")
        self.reviewed = self._commit("implement the slice")

    def tearDown(self):
        self._tmp.cleanup()

    def _git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            capture_output=True, text=True, timeout=30, check=True)

    def _write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _commit(self, message):
        self._git("add", "-A")
        self._git("commit", "-qm", message)
        return self._git("rev-parse", "HEAD").stdout.strip()

    def _advance_base(self, name="src/base.py", text="base advance\n"):
        self._git("checkout", "-q", "main")
        self._write(name, text)
        tip = self._commit("main advances")
        self._git("checkout", "-q", "feat/x")
        return tip

    def _merge(self, ref="main", message="merge the base"):
        self._git("merge", "--no-ff", "-m", message, ref)
        return self._git("rev-parse", "HEAD").stdout.strip()

    def test_base_merge_only_update_measures_ok(self):
        new_base = self._advance_base()
        head = self._merge()

        record = lane.measure_review_carry(str(self.repo), self.reviewed, new_base, head)

        self.assertTrue(record["ok"], record)
        self.assertEqual(record["reason"], lane.CARRY_OK)
        self.assertEqual(record["base"], new_base)
        self.assertEqual(record["head"], head)

    def test_an_authored_commit_measures_refused(self):
        self._write("src/slice.py", "changed\n")
        head = self._commit("change it after the review")

        record = lane.measure_review_carry(str(self.repo), self.reviewed, self.base, head)

        self.assertFalse(record["ok"], record)
        self.assertEqual(record["reason"], lane.CARRY_AUTHORED_COMMIT)

    def test_a_merge_of_an_unrelated_branch_measures_refused(self):
        self._git("checkout", "-q", "-b", "side", "main")
        self._write("src/side.py", "side\n")
        self._commit("side work")
        self._git("checkout", "-q", "feat/x")
        head = self._merge("side", "merge side")

        record = lane.measure_review_carry(str(self.repo), self.reviewed, self.base, head)

        self.assertEqual(record["reason"], lane.CARRY_UNRELATED_MERGE)

    def test_a_conflict_resolution_that_changes_content_measures_refused(self):
        self._git("checkout", "-q", "main")
        self._write("src/slice.py", "main side\n")
        new_base = self._commit("main edits the same line")
        self._git("checkout", "-q", "feat/x")
        conflicted = subprocess.run(
            ["git", "-C", str(self.repo), "merge", "main"], capture_output=True, text=True)
        self.assertNotEqual(conflicted.returncode, 0, "the fixture must produce a conflict")
        self._write("src/slice.py", "resolution\n")
        head = self._commit("resolve differently")

        record = lane.measure_review_carry(str(self.repo), self.reviewed, new_base, head)

        self.assertEqual(record["reason"], lane.CARRY_CONTENT_CHANGED)

    def test_a_rewritten_away_review_measures_refused(self):
        self._git("checkout", "-q", "-b", "stale", "main")
        self._write("src/slice.py", "stale\n")
        stale = self._commit("a reviewed variant")
        self._git("checkout", "-q", "feat/x")
        self._write("src/slice.py", "rewritten\n")
        head = self._commit("rewrite the branch")

        record = lane.measure_review_carry(str(self.repo), stale, self.base, head)

        self.assertEqual(record["reason"], lane.CARRY_NOT_ANCESTOR)

    def test_measure_review_carry_facts_keys_every_non_head_review(self):
        new_base = self._advance_base()
        head = self._merge()
        reviews = [
            {"commit_id": self.reviewed},
            {"commit_id": head},
            {"commit_id": "not-a-sha"},
        ]

        records = lane.measure_review_carry_facts(
            str(self.repo), {"head": head, "base_ref": new_base}, reviews)

        self.assertEqual(list(records), [self.reviewed])
        self.assertTrue(records[self.reviewed]["ok"], records)

    # -- end-to-end through main() ----------------------------------------

    def _facts_payload(self, head, base_ref):
        return {
            "pr": {
                "state": "OPEN", "is_draft": False, "mergeable": True,
                "merge_state_status": "CLEAN", "head": head,
                "number": 12, "branch": "feat/x", "base_ref": base_ref,
                "files": ["src/slice.py"],
            },
            "class": lane.NON_SLICE,
            "reviews": [
                {"state": "COMMENTED", "commit_id": self.reviewed, "author": "rizzstack-reviewer[bot]",
                 "body": "APPROVE (independent review at %s)" % self.reviewed}
            ],
            "checks": [{"name": "ci-gate", "status": "completed",
                        "conclusion": "success", "head": head}],
            "required_checks": ["ci-gate"],
            "lease_tamper": gate_record(),
            "owner_held": False,
        }

    def _measured_decide(self, payload):
        """What main() does after collecting facts: measure the carry, decide."""
        payload["review_carry"] = lane.measure_review_carry_facts(
            str(self.repo), payload["pr"], payload["reviews"])
        return lane.decide(
            payload, lambda older, newer: lane._is_ancestor(str(self.repo), older, newer))

    def test_main_measures_the_carry_and_merges(self):
        new_base = self._advance_base()
        head = self._merge()

        verdict = self._measured_decide(self._facts_payload(head, new_base))

        self.assertEqual(verdict["review"], "carried")
        self.assertTrue(verdict["merge"], verdict)

    def test_a_caller_supplied_carry_record_cannot_vouch_for_a_review(self):
        # main() re-measures and the authored commit wins over the claimed "ok".
        self._write("src/slice.py", "changed after the review\n")
        head = self._commit("authored after the review")
        payload = self._facts_payload(head, self.base)
        payload["review_carry"] = carry(self.reviewed)

        verdict = self._measured_decide(payload)

        self.assertEqual(verdict["reason"], "review_carry_authored_commit")
        self.assertIsNone(verdict["review"])


class CommandLineTests(unittest.TestCase):
    """The CLI is a replay tool for recorded facts; the live path fetches."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.repo = Path(cls._tmp.name)
        script = cls.repo / ".github" / "scripts" / "lease_tamper.py"
        script.parent.mkdir(parents=True)
        script.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(cls.repo), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(cls.repo), "config", "user.email", "t@example.invalid"],
                       check=True)
        subprocess.run(["git", "-C", str(cls.repo), "config", "user.name", "test"], check=True)
        subprocess.run(["git", "-C", str(cls.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(cls.repo), "commit", "-qm", "gate"], check=True)
        sha = subprocess.run(["git", "-C", str(cls.repo), "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", str(cls.repo), "update-ref", "refs/remotes/origin/main", sha],
                       check=True)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def _run(self, payload, extra=()):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "facts.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(SCRIPT), "--facts", str(path),
                 "--repo", str(self.repo), *extra],
                capture_output=True, text=True, timeout=60)

    def test_cli_exit_zero_on_merge_and_one_on_refusal(self):
        merged = self._run(facts())
        refused = self._run(facts(reviews=[]))
        self.assertEqual(merged.returncode, 0, merged.stderr)
        self.assertTrue(json.loads(merged.stdout)["merge"])
        self.assertEqual(refused.returncode, 1, refused.stderr)
        self.assertEqual(json.loads(refused.stdout)["reason"], "review_missing")

    def test_cli_reads_facts_from_stdin_with_dash(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--facts", "-", "--repo", str(self.repo)],
            input=json.dumps(facts()),
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(json.loads(proc.stdout)["merge"])

    def test_replay_refuses_when_the_facts_omit_the_gate(self):
        payload = facts()
        del payload["lease_tamper"]
        proc = self._run(payload)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["reason"], "lease_tamper_not_run")

    def test_cli_has_no_gate_ref_option(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo),
             "--gate-ref", "origin/main"],
            input=json.dumps(facts()),
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("unrecognized arguments", proc.stderr)

    def test_cli_has_no_verify_dir_option(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo),
             "--verify-dir", "/tmp/records"],
            input=json.dumps(facts()),
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("unrecognized arguments", proc.stderr)

    def test_cli_has_no_plan_option(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo),
             "--plan", "/tmp/plan.json"],
            input=json.dumps(facts()),
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("unrecognized arguments", proc.stderr)

    def test_no_environment_can_point_the_lane_at_another_store(self):
        """Both local stores are pinned: only function parameters inject them."""
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("BUNDLEBEES_VERIFY_DIR", source)
        self.assertNotIn("BUNDLEBEES_PLAN", source)

    def test_a_facts_file_may_never_merge(self):
        proc = self._run(facts(), extra=("--merge",))
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["reason"], "facts_merge_forbidden")

    def test_cli_refuses_duplicate_json_keys(self):
        payload = json.dumps(facts())[:-1] + ', "owner_held": false}'
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--facts", "-", "--repo", str(self.repo)],
            input=payload,
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["reason"], "facts_unreadable")

    def test_cli_refuses_a_non_object_facts_document(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--facts", "-", "--repo", str(self.repo)],
            input="[]",
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["reason"], "facts_invalid")

    def test_live_mode_requires_a_pull_request(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--repo-slug", "o/r"],
            input="",
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["reason"], "pr_missing")


# -- shared policy, fixtures and the phase-2 rules --------------------------


class SharedPolicyContractTests(unittest.TestCase):
    """The lane and the gate must run the same parser, carry and path rules."""

    def test_shared_policy_block_is_byte_identical(self):
        self.assertEqual(
            hashlib.sha256(shared_policy_block().encode("utf-8")).hexdigest(),
            SHARED_POLICY_SHA256,
            "the shared policy block changed; vendor the identical block into "
            "workflow .github/scripts/lease_tamper.py and update the hash in both suites",
        )

    def test_shared_review_line_fixtures(self):
        fixture = FIXTURES / "review_lines.json"
        self.assertEqual(hashlib.sha256(fixture.read_bytes()).hexdigest(), REVIEW_LINES_SHA256)
        document = json.loads(fixture.read_text(encoding="utf-8"))
        for case in document["cases"]:
            kind, sha = lane.parse_review_line(case["body"])
            self.assertEqual(kind, case["kind"], case["name"])
            self.assertEqual(sha, case["sha"], case["name"])

    def test_shared_carry_scenarios(self):
        fixture = FIXTURES / "carry_scenarios.py"
        self.assertEqual(hashlib.sha256(fixture.read_bytes()).hexdigest(), CARRY_FIXTURES_SHA256)
        spec = importlib.util.spec_from_file_location("carry_scenarios", fixture)
        scenarios = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scenarios)
        with tempfile.TemporaryDirectory() as tmp:
            for name, review_sha, base, head, reason, ok in scenarios.build_all(Path(tmp)):
                got_ok, got_reason, detail = lane.review_carry_forward(
                    str(Path(tmp) / name), review_sha, base, head
                )
                self.assertEqual((got_ok, got_reason), (ok, reason), "%s: %s" % (name, detail))

    def test_canonical_review_forms_are_accepted(self):
        for body, kind in (
            ("APPROVE (independent review) at %s" % HEAD, lane.REVIEW_APPROVE_INDEPENDENT),
            ("APPROVE (owner) at %s" % HEAD, lane.REVIEW_APPROVE_OWNER),
            ("CHANGES REQUESTED (why) at %s" % HEAD, lane.REVIEW_CHANGES_REQUESTED),
            ("APPROVE — independent review (outside reviewer) at %s" % HEAD,
             lane.REVIEW_APPROVE_INDEPENDENT),
        ):
            self.assertEqual(lane.parse_review_line(body)[0], kind, body)

    def test_owner_body_never_satisfies_the_independent_rule(self):
        review = {"state": "APPROVED", "commit_id": HEAD, "author": "mojomast",
                  "body": "APPROVE (owner) at %s" % HEAD}
        self.assertEqual(lane.review_form(review)[0], lane.REVIEW_APPROVE_OWNER)
        self.assertFalse(lane.review_is_approval(review, lane.REVIEW_APPROVE_INDEPENDENT))

    def test_only_a_completed_success_is_green(self):
        self.assertTrue(lane.check_run_is_success({"status": "completed", "conclusion": "success"}))
        for conclusion in ("neutral", "skipped", "failure", "cancelled", "stale", ""):
            self.assertFalse(
                lane.check_run_is_success({"status": "completed", "conclusion": conclusion}),
                conclusion,
            )
        self.assertFalse(lane.check_run_is_success({"status": "in_progress", "conclusion": None}))

    def test_sensitive_paths_include_the_explicit_list(self):
        required = {
            "bundlebees_plugin/verify_local.py",
            "bundlebees_plugin/contract.py",
            "bundlebees_plugin/approval.py",
            "bundlebees_plugin/tdd.py",
            "bundlebees_plugin/acdd_cli.py",
            "bundlebees_plugin/subversion_scan.py",
            "bundlebees_plugin/test_receipts.py",
            "bundlebees_plugin/transport.py",
            "bundlebees_plugin/return_report.py",
            "tests/test_lease_tamper.py",
            "tests/test_merge_lane_v5.py",
        }
        self.assertLessEqual(required, set(lane.SENSITIVE_PATHS))
        for path in required:
            self.assertEqual(lane.sensitive_paths([path]), [path], path)
        self.assertEqual(lane.sensitive_paths(["bundlebees_plugin/delegate.py"]), [])


class RejectionGovernsTests(unittest.TestCase):
    """A rejection submitted after the approval being used refuses it."""

    def review(self, sha, state="COMMENTED", body=None, submitted_at="2026-11-26T00:00:00Z"):
        return {
            "state": state,
            "commit_id": sha,
            "body": body if body is not None else "APPROVE (independent review) at %s" % sha,
            "submitted_at": submitted_at,
            "author": "rizzstack-reviewer[bot]",
        }

    def test_rejection_at_the_approved_commit_refuses_the_carried_review(self):
        value = facts(
            reviews=[self.review(OLDER),
                     self.review(OLDER, state="CHANGES_REQUESTED", body="no",
                                 submitted_at="2026-11-26T01:00:00Z")],
            review_carry=carry(OLDER),
        )
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_changes_requested")

    def test_rejection_at_the_new_head_refuses_the_carried_review(self):
        value = facts(
            reviews=[self.review(OLDER),
                     self.review(HEAD, body="CHANGES REQUESTED (unsound) at %s" % HEAD,
                                 submitted_at="2026-11-26T01:00:00Z")],
            review_carry=carry(OLDER),
        )
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_changes_requested")

    def test_rejection_at_the_same_head_refuses_the_exact_review(self):
        value = facts(
            reviews=[self.review(HEAD),
                     self.review(HEAD, state="CHANGES_REQUESTED", body="no",
                                 submitted_at="2026-11-26T01:00:00Z")],
        )
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "review_changes_requested")

    def test_a_later_reapproval_supersedes_the_rejection(self):
        value = facts(
            reviews=[self.review(HEAD),
                     self.review(HEAD, state="CHANGES_REQUESTED", body="no",
                                 submitted_at="2026-11-26T01:00:00Z"),
                     self.review(HEAD, submitted_at="2026-11-26T02:00:00Z")],
        )
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["review"], lane.REVIEW_MATCH_EXACT)


class ChecksSuccessOnlyTests(unittest.TestCase):
    def test_a_skipped_or_neutral_required_check_is_not_green(self):
        for conclusion in ("skipped", "neutral"):
            value = facts(checks=[{"name": "ci-gate", "status": "completed",
                                   "conclusion": conclusion, "head": HEAD}])
            verdict = lane.decide(value)
            self.assertFalse(verdict["merge"], conclusion)
            self.assertEqual(verdict["reason"], "checks_not_success", conclusion)

    def test_success_is_green(self):
        self.assertTrue(lane.decide(facts())["merge"])


class SensitivePathPolicyTests(unittest.TestCase):
    def test_verification_code_needs_the_owner_review(self):
        for path in (
            "bundlebees_plugin/verify_local.py",
            "bundlebees_plugin/contract.py",
            "bundlebees_plugin/approval.py",
            "bundlebees_plugin/tdd.py",
            "bundlebees_plugin/acdd_cli.py",
            "bundlebees_plugin/subversion_scan.py",
            "bundlebees_plugin/test_receipts.py",
            "tests/test_lease_tamper.py",
        ):
            value = facts(pr={"files": [path]})
            verdict = lane.decide(value)
            self.assertFalse(verdict["merge"], path)
            self.assertEqual(verdict["reason"], "owner_review_missing", path)
            self.assertEqual(verdict["sensitive_files"], [path], path)


# -- self-fetched REST facts ------------------------------------------------


def pull_request(head=HEAD, mergeable=True, draft=False, state="open", labels=None):
    return {
        "number": 7,
        "state": state,
        "draft": draft,
        "mergeable": mergeable,
        "mergeable_state": "clean",
        "head": {"sha": head, "ref": "feat/x"},
        "base": {"ref": "main", "sha": BASE},
        "labels": labels or [],
    }


class FakeGitHub:
    """A callable ``http`` for collect_facts: routes by REST path."""

    def __init__(self):
        self.pull = pull_request()
        self.reviews = []
        self.files = []
        self.check_runs = []
        self.compares = {}
        self.calls = []

    def __call__(self, url, token):
        path = urllib.parse.urlparse(url).path
        self.calls.append(path)
        if re.fullmatch(r"/repos/[^/]+/[^/]+/pulls/\d+", path):
            return self.pull, ""
        if re.fullmatch(r"/repos/[^/]+/[^/]+/pulls/\d+/reviews", path):
            return self.reviews, ""
        if re.fullmatch(r"/repos/[^/]+/[^/]+/pulls/\d+/files", path):
            return self.files, ""
        match = re.fullmatch(r"/repos/[^/]+/[^/]+/commits/([0-9a-f]+)/check-runs", path)
        if match:
            return {"check_runs": self.check_runs}, ""
        match = re.fullmatch(r"/repos/[^/]+/[^/]+/compare/([0-9a-f]+)\.\.\.([0-9a-f]+)", path)
        if match:
            return self.compares.get(match.group(1), {"status": "ahead", "files": []}), ""
        raise AssertionError("unexpected REST path: " + path)


class FetchFactsTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeGitHub()
        self.api.files = [{"filename": "bundlebees_plugin/example.py"},
                          {"filename": "tests/test_example.py"}]
        self.api.reviews = [
            {"state": "COMMENTED", "commit_id": OLDER, "body": "APPROVE (independent review) at " + OLDER,
             "submitted_at": "2026-11-26T00:00:00Z", "user": {"login": "rizzstack-reviewer[bot]"}},
        ]
        self.api.check_runs = [
            {"name": "ci-gate", "status": "completed", "conclusion": "success",
             "head_sha": HEAD, "completed_at": "2026-11-26T00:10:00Z"},
        ]
        self.api.compares = {OLDER: {"status": "ahead", "files": [{"filename": "CHANGELOG.md"}]}}
        self.tmp = tempfile.TemporaryDirectory()
        self.verify_dir = Path(self.tmp.name) / "verify-results"
        self.verify_dir.mkdir()
        (self.verify_dir / ("landed-%s.json" % OLDER)).write_text(
            json.dumps({
                "sha": OLDER,
                "ok": True,
                "repo": "mojomast/workflow",
                "slice": "wave-b-b3",
                "contract_sha256": "e" * 64,
                "pr": 7,
            }), encoding="utf-8")
        self.plan = Path(self.tmp.name) / "plan.json"
        self.plan.write_text(json.dumps({"owner_held": {"prs": []}}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, **overrides):
        gate = overrides.pop("gate", {
            "ran": True, "ok": True, "reason": "gate_ok", "head": HEAD,
            "output_tail": "lease-tamper: class=non-slice\n",
        })
        repo = overrides.pop("repo_path", self.tmp.name)
        return lane.collect_facts(
            "mojomast/workflow", 7, repo, "test-token",
            api_url="https://api.test", http=self.api, gate_record=gate,
            verify_dir=self.verify_dir, plan_path=self.plan,
            required_checks=("ci-gate",), **overrides)

    def _lease_repo(self, docs):
        """A checkout whose ``origin/main`` carries the given base leases."""
        repo = Path(self.tmp.name) / "lease-repo"
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.invalid"],
                       check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "test"], check=True)
        for name, doc in docs.items():
            path = repo / ".rizzstack" / "leases" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(doc), encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-qm", "leases"], check=True)
        sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", str(repo), "update-ref", "refs/remotes/origin/main", sha],
                       check=True)
        return repo

    @staticmethod
    def _lease(**overrides):
        doc = {
            "id": "wave-b-b3",
            "slice": "wave-b-b3",
            "pull_request": 7,
            "branch": "feat/x",
            "contract_sha256": "e" * 64,
            "review": {"status": "frozen", "approved_by": "owner"},
        }
        doc.update(overrides)
        return doc

    def test_a_slice_reads_its_provenance_from_the_frozen_base_lease(self):
        repo = self._lease_repo({"wave-b-b3.json": self._lease()})
        facts = self.collect(repo_path=str(repo), gate={
            "ran": True, "ok": True, "reason": "gate_ok",
            "output_tail": "lease-tamper: class=slice\n",
        })
        provenance = facts["verify"]["provenance"]
        self.assertEqual(provenance["repo"], "mojomast/workflow")
        self.assertEqual(provenance["slice"], "wave-b-b3")
        self.assertEqual(provenance["contract_sha256"], "e" * 64)
        self.assertEqual(provenance["lease"], ".rizzstack/leases/wave-b-b3.json")
        facts["review_carry"] = carry(OLDER)
        verdict = lane.decide(facts)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["verify"], "blob")

    def test_a_lease_from_another_pr_does_not_provide_provenance(self):
        repo = self._lease_repo({"wave-b-b3.json": self._lease(pull_request=8, branch="feat/y")})
        facts = self.collect(repo_path=str(repo), gate={
            "ran": True, "ok": True, "reason": "gate_ok",
            "output_tail": "lease-tamper: class=slice\n",
        })
        self.assertIsNone(facts["verify"]["provenance"])
        self.assertEqual(facts["verify"]["provenance_reason"], "lease_provenance_missing")
        facts["review_carry"] = carry(OLDER)
        self.assertEqual(lane.decide(facts)["reason"], "verify_provenance_missing")

    def test_an_unfrozen_lease_is_not_provenance(self):
        repo = self._lease_repo({"wave-b-b3.json": self._lease(review={"status": "draft"})})
        self.assertIsNone(self.collect(repo_path=str(repo), gate={
            "ran": True, "ok": True, "reason": "gate_ok",
            "output_tail": "lease-tamper: class=slice\n",
        })["verify"]["provenance"])

    def test_a_record_from_another_repo_is_refused_even_at_a_blob_equal_sha(self):
        repo = self._lease_repo({"wave-b-b3.json": self._lease()})
        (self.verify_dir / ("landed-%s.json" % OLDER)).write_text(
            json.dumps({
                "sha": OLDER, "ok": True, "repo": "mojomast/bundlebees",
                "slice": "wave-b-b3", "contract_sha256": "e" * 64, "pr": 7,
            }), encoding="utf-8")
        facts = self.collect(repo_path=str(repo), gate={
            "ran": True, "ok": True, "reason": "gate_ok",
            "output_tail": "lease-tamper: class=slice\n",
        })
        facts["review_carry"] = carry(OLDER)
        verdict = lane.decide(facts)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "verify_provenance_mismatch")

    def test_collects_the_pull_request_state_reviews_and_checks(self):
        facts = self.collect()
        self.assertEqual(facts["pr"]["state"], "OPEN")
        self.assertFalse(facts["pr"]["is_draft"])
        self.assertTrue(facts["pr"]["mergeable"])
        self.assertEqual(facts["pr"]["merge_state_status"], "CLEAN")
        self.assertEqual(facts["pr"]["head"], HEAD)
        self.assertEqual(facts["pr"]["base_ref"], "origin/main")
        self.assertEqual(facts["pr"]["files"],
                         ["bundlebees_plugin/example.py", "tests/test_example.py"])
        self.assertEqual(facts["reviews"][0]["commit_id"], OLDER)
        self.assertEqual(facts["reviews"][0]["submitted_at"], "2026-11-26T00:00:00Z")
        self.assertEqual(facts["reviews"][0]["author"], "rizzstack-reviewer[bot]")
        self.assertEqual(facts["checks"][0]["name"], "ci-gate")
        self.assertEqual(facts["checks"][0]["head"], HEAD)
        self.assertEqual(facts["required_checks"], ["ci-gate"])
        self.assertIs(facts["owner_held"], False)

    def test_class_comes_from_the_trusted_gate_output(self):
        self.assertEqual(self.collect()["class"], lane.NON_SLICE)
        sliced = self.collect(gate={"ran": True, "ok": True, "reason": "gate_ok",
                                    "output_tail": "lease-tamper: class=slice\n"})
        self.assertEqual(sliced["class"], lane.SLICE)
        unknown = self.collect(gate={"ran": True, "ok": True, "reason": "gate_ok",
                                     "output_tail": "no class line\n"})
        self.assertIsNone(unknown["class"])
        self.assertEqual(lane.decide(unknown)["reason"], "class_unknown")

    def test_an_earlier_class_lookalike_cannot_name_the_class(self):
        gate = {
            "ran": True, "ok": True, "reason": "gate_ok",
            "output_tail": "lease-tamper: NOT A SLICE: it changes gate metadata "
                           "(.rizzstack/leases/lease-tamper: class=slice.json)\n"
                           "lease-tamper: class=non-slice\n",
        }
        self.assertEqual(self.collect(gate=gate)["class"], lane.NON_SLICE)

    def test_verify_records_and_compare_entries_are_measured(self):
        facts = self.collect()
        self.assertEqual(facts["verify"]["records"],
                         [{"record": str(self.verify_dir / ("landed-%s.json" % OLDER)),
                           "sha": OLDER, "ok": True,
                           "repo": "mojomast/workflow", "slice": "wave-b-b3",
                           "contract_sha256": "e" * 64, "pr": 7}])
        self.assertEqual(facts["verify"]["compare"][OLDER],
                         {"status": "ahead", "files": ["CHANGELOG.md"]})

    def test_a_compare_without_files_is_inconclusive_not_identical(self):
        self.api.compares = {OLDER: {"status": "ahead"}}
        facts = self.collect()
        self.assertNotIn("files", facts["verify"]["compare"][OLDER])
        facts.update({"class": lane.SLICE, "review_carry": carry(OLDER),
                      "verify": {**facts["verify"], "provenance": dict(PROVENANCE)}})
        verdict = lane.decide(facts)
        self.assertEqual(verdict["reason"], "verify_blob_check_inconclusive")

    def test_owner_held_label_is_read_from_the_pull_request(self):
        self.api.pull = pull_request(labels=[{"name": "owner-held"}])
        facts = self.collect()
        self.assertIs(facts["owner_held"], True)

    def test_owner_held_plan_entry_is_read_from_the_plan(self):
        self.plan.write_text(json.dumps({"owner_held": {"prs": ["mojomast/workflow#7"]}}),
                             encoding="utf-8")
        self.assertIs(self.collect()["owner_held"], True)
        self.plan.write_text(json.dumps({"owner_held": {"prs": ["mojomast/workflow#8"]}}),
                             encoding="utf-8")
        self.assertIs(self.collect()["owner_held"], False)

    def test_an_unreadable_plan_is_unknown_not_false(self):
        self.plan.unlink()
        self.assertIsNone(self.collect()["owner_held"])
        self.assertEqual(lane.decide(self.collect())["reason"], "owner_gate_unknown")

    def test_a_plan_without_the_owner_held_key_is_unknown(self):
        self.plan.write_text(json.dumps({}), encoding="utf-8")
        self.assertIsNone(self.collect()["owner_held"])

    def test_a_missing_token_fails_closed(self):
        with self.assertRaises(lane.FetchError):
            lane.collect_facts("mojomast/workflow", 7, ".", "", api_url="https://api.test",
                               http=self.api, required_checks=("ci-gate",))

    def test_ruleset_is_read_from_origin_main_not_the_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.invalid"],
                           check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "test"], check=True)
            path = repo / "policy" / "rulesets" / "workflow.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"rules": [{"type": "required_status_checks", "parameters": {
                "required_status_checks": [{"context": "ci-gate"}, {"context": "gitleaks"}]}}]}),
                encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-qm", "policy"], check=True)
            sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                                 capture_output=True, text=True, check=True).stdout.strip()
            subprocess.run(["git", "-C", str(repo), "update-ref", "refs/remotes/origin/main", sha],
                           check=True)
            # A pull request in the lane's checkout could edit the worktree copy;
            # the lane must still read origin/main's file.
            path.write_text(json.dumps({"rules": [{"type": "required_status_checks", "parameters": {
                "required_status_checks": [{"context": "ci-gate"}]}}]}), encoding="utf-8")
            self.assertEqual(
                lane.required_checks_from_rulesets("mojomast/workflow", repo=str(repo)),
                ("ci-gate", "gitleaks"))

    def test_ruleset_required_checks_are_read_from_the_policy_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "policy" / "rulesets").mkdir(parents=True)
            (root / "policy" / "rulesets" / "workflow.json").write_text(json.dumps({
                "rules": [{"type": "required_status_checks", "parameters": {
                    "required_status_checks": [{"context": "ci-gate"}, {"context": "gitleaks"}]}}],
            }), encoding="utf-8")
            self.assertEqual(
                lane.required_checks_from_rulesets("mojomast/workflow", root=root),
                ("ci-gate", "gitleaks"))
            self.assertEqual(
                lane.required_checks_from_rulesets("mojomast/unknown", root=root),
                ("ci-gate",))


class MergeExecutionTests(unittest.TestCase):
    def test_the_merge_matches_the_measured_head(self):
        self.assertEqual(
            lane.merge_command("mojomast/workflow", 7, HEAD),
            ["gh", "pr", "merge", "7", "--repo", "mojomast/workflow",
             "--squash", "--match-head-commit", HEAD],
        )

    def test_merge_runs_under_the_lane_guard(self):
        seen = {}

        def run(argv, **kwargs):
            seen["argv"] = argv
            seen["env"] = kwargs["env"]
            return types.SimpleNamespace(returncode=0, stdout="merged", stderr="")

        record = lane.merge_pull_request("mojomast/workflow", 7, HEAD, run=run)
        self.assertTrue(record["merged"], record)
        self.assertEqual(seen["argv"], lane.merge_command("mojomast/workflow", 7, HEAD))
        self.assertEqual(seen["env"][lane.MERGE_LANE_ENV], "1")

    def test_a_failed_merge_is_not_reported_as_merged(self):
        def run(argv, **kwargs):
            return types.SimpleNamespace(returncode=1, stdout="", stderr="head moved")

        record = lane.merge_pull_request("mojomast/workflow", 7, HEAD, run=run)
        self.assertFalse(record["merged"], record)
        self.assertIn("head moved", record["output"])

    def test_the_merge_is_verified_at_the_exact_head(self):
        api = FakeGitHub()
        api.pull = pull_request()
        api.pull["merged"] = True
        api.pull["merge_commit_sha"] = "e" * 40
        record = lane.verify_merge("mojomast/workflow", 7, HEAD, "token",
                                   api_url="https://api.test", http=api)
        self.assertTrue(record["verified"], record)
        self.assertEqual(record["merge_sha"], "e" * 40)

    def test_a_merge_at_another_head_is_not_verified(self):
        api = FakeGitHub()
        api.pull = pull_request(head=OLDER)
        api.pull["merged"] = True
        record = lane.verify_merge("mojomast/workflow", 7, HEAD, "token",
                                   api_url="https://api.test", http=api)
        self.assertFalse(record["verified"], record)
        self.assertEqual(record["reason"], "merge_unverified")


class GateClassLineTests(unittest.TestCase):
    """The lane reads the class (and tier) from the gate's final line only."""

    def record(self, *lines):
        return {"ran": True, "ok": True, "exit_code": 0, "output_tail": "\n".join(lines)}

    def test_old_gate_line_without_a_tier_still_parses(self):
        record = self.record("lease-tamper: OK: clean", "lease-tamper: class=slice")
        self.assertEqual(lane.class_from_gate(record), lane.SLICE)
        self.assertIsNone(lane.tier_from_gate(record))

    def test_tier_is_read_next_to_the_class(self):
        record = self.record("lease-tamper: OK: clean", "lease-tamper: class=slice TIER=T1")
        self.assertEqual(lane.class_from_gate(record), lane.SLICE)
        self.assertEqual(lane.tier_from_gate(record), "T1")

    def test_non_slice_tier_three(self):
        record = self.record("lease-tamper: class=non-slice TIER=T3")
        self.assertEqual(lane.class_from_gate(record), lane.NON_SLICE)
        self.assertEqual(lane.tier_from_gate(record), "T3")

    def test_the_last_anchored_line_governs(self):
        record = self.record(
            "lease-tamper: class=non-slice TIER=T3",
            "lease-tamper: OK: a path named class=non-slice earlier",
            "lease-tamper: class=slice TIER=T1",
        )
        self.assertEqual(lane.class_from_gate(record), lane.SLICE)
        self.assertEqual(lane.tier_from_gate(record), "T1")

    def test_a_lookalike_line_is_not_the_class(self):
        for line in (
            "lease-tamper: class=slice TIER=T1 extra",
            "prefix lease-tamper: class=slice TIER=T1",
            "lease-tamper: class=unknown TIER=T1",
            "lease-tamper: class=slice TIER=T2",
        ):
            record = self.record(line)
            self.assertIsNone(lane.class_from_gate(record), line)
            self.assertIsNone(lane.tier_from_gate(record), line)


class _FakeApi:
    """Minimal GitHub HTTP double: first URL substring match wins, else 404."""

    def __init__(self, responses=None):
        self.responses = dict(responses or {})
        self.calls = []

    def __call__(self, url, token):
        self.calls.append(url)
        for marker, value in self.responses.items():
            if marker in url:
                if isinstance(value, Exception):
                    raise value
                return value
        raise lane.FetchError("%s: HTTP Error 404: Not Found" % url)


class TestVerifyRecordScope(unittest.TestCase):
    """ACDD merge-lane-verify-scope-r5: only a same-repository record is fetched.

    collect_compare() used to compare every ok record in the shared store, so a
    record written for another repository — or one with no repo field at all,
    which record_provenance_matches() refuses anyway — could abort the whole
    lane with facts_unavailable on a 404.  The fix skips those before any
    compare call; every compare it does make still fails closed.
    """

    REPO = "mojomast/rizzstack"

    def collect(self, records, responses=None, repo=None):
        api = _FakeApi(responses)
        compare = lane.collect_compare(
            repo or self.REPO, HEAD, records, "test-token", api_url="https://api.test", http=api
        )
        return compare, api

    def test_record_without_repo_is_skipped(self):
        compare, api = self.collect([{"sha": OLDER, "ok": True}])
        self.assertEqual(compare, {})
        self.assertEqual(api.calls, [])

    def test_foreign_repo_record_is_skipped(self):
        compare, api = self.collect(
            [{"sha": OLDER, "ok": True, "repo": "mojomast/bundlebees"}]
        )
        self.assertEqual(compare, {})
        self.assertEqual(api.calls, [])

    def test_same_repo_compare_errors_still_raise(self):
        for message in ("HTTP Error 404: Not Found", "HTTP Error 502: Bad Gateway"):
            with self.subTest(message=message):
                with self.assertRaises(lane.FetchError):
                    self.collect(
                        [{"sha": OLDER, "ok": True, "repo": "mojomast/rizzstack"}],
                        {"compare": lane.FetchError("https://api.test: " + message)},
                    )

    def test_same_repo_record_keeps_its_entry(self):
        compare, _api = self.collect(
            [{"sha": OLDER, "ok": True, "repo": "mojomast/rizzstack"}],
            {"compare": ({"status": "ahead", "files": [{"filename": "CHANGELOG.md"}]}, "")},
        )
        self.assertEqual(compare[OLDER]["status"], "ahead")
        self.assertEqual(compare[OLDER]["files"], ["CHANGELOG.md"])

    def test_repo_matching_is_case_insensitive(self):
        compare, api = self.collect(
            [{"sha": OLDER, "ok": True, "repo": "MojoMast/Rizzstack"}],
            {"compare": ({"status": "ahead", "files": None}, "")},
        )
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(compare[OLDER]["status"], "ahead")
        self.assertIsNone(compare[OLDER]["files"])

    def test_record_with_empty_repo_is_skipped(self):
        for value in ("", "   ", "\t"):
            with self.subTest(repo=value):
                compare, api = self.collect([{"sha": OLDER, "ok": True, "repo": value}])
                self.assertEqual(compare, {})
                self.assertEqual(api.calls, [])

    def test_padded_record_repo_is_compared(self):
        compare, api = self.collect(
            [{"sha": OLDER, "ok": True, "repo": " MojoMast/Rizzstack "}],
            {"compare": ({"status": "ahead", "files": None}, "")},
        )
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(compare[OLDER]["status"], "ahead")

    def test_caller_repo_is_normalised_too(self):
        compare, api = self.collect(
            [{"sha": OLDER, "ok": True, "repo": "mojomast/rizzstack"}],
            {"compare": ({"status": "ahead", "files": None}, "")},
            repo="MojoMast/Rizzstack",
        )
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(compare[OLDER]["status"], "ahead")

    def test_padded_caller_repo_is_normalised(self):
        compare, api = self.collect(
            [{"sha": OLDER, "ok": True, "repo": "mojomast/rizzstack"}],
            {"compare": ({"status": "ahead", "files": None}, "")},
            repo=" MojoMast/Rizzstack ",
        )
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(compare[OLDER]["status"], "ahead")

class TestRelayDisclosure(unittest.TestCase):
    """ACDD merge-lane-relay-disclosure: a relayed owner-form approval must be disclosed.

    The bot posts the owner's approval verbatim plus exactly one line naming the
    original review.  The merge lane has never checked that line, so an
    undisclosed owner-form approval by the bot, one naming some other review, a
    review by a different login, or a body that was edited above the disclosure
    all count as independent approvals at the head.
    """

    HEAD = "a" * 40
    OTHER = "b" * 40
    OWNER = "mojomast"
    BOT = "rizzstack-reviewer[bot]"
    OWNER_REVIEW_ID = 6125733648

    def owner_review(self, commit=None, review_id=None, login=None):
        commit = commit or self.HEAD
        return {
            "id": review_id or self.OWNER_REVIEW_ID,
            "user": {"login": login or self.OWNER},
            "state": "COMMENTED",
            "body": "APPROVE (independent review \u2014 owner, human) at " + commit,
            "commit_id": commit,
            "submitted_at": "2026-12-01T05:38:23Z",
        }

    def disclosure(self, named_id=None):
        named_id = self.OWNER_REVIEW_ID if named_id is None else named_id
        return (
            "Relayed by the coordinator as rizzstack-reviewer[bot] on the owner's typed yes; "
            "original review %d by mojomast." % named_id
        )

    def relay(self, lines=1, named_id=None, original=None):
        original = original or self.owner_review()
        line = self.disclosure(named_id)
        return {
            "id": 6125737606,
            "user": {"login": self.BOT},
            "state": "COMMENTED",
            "body": original["body"] + "\n\n" + "\n".join([line] * lines),
            "commit_id": self.HEAD,
            "submitted_at": "2026-12-01T05:38:54Z",
        }

    def bot_form(self):
        return {
            "id": 6125737607,
            "user": {"login": self.BOT},
            "state": "COMMENTED",
            "body": "APPROVE (independent review \u2014 rizzstack-reviewer, model family openai) at "
            + self.HEAD,
            "commit_id": self.HEAD,
            "submitted_at": "2026-12-01T05:38:55Z",
        }

    def approvals(self, reviews):
        return lane.approvals_at_head(reviews, self.HEAD, lane.REVIEW_APPROVE_INDEPENDENT)

    def logins(self, reviews):
        return [item.get("user", {}).get("login") for item in self.approvals(reviews)]

    def test_undisclosed_relay_is_refused(self):
        self.assertEqual(self.logins([self.owner_review(), self.relay(lines=0)]), [])

    def test_disclosure_naming_another_review_is_refused(self):
        self.assertEqual(self.logins([self.owner_review(), self.relay(named_id=999)]), [])

    def test_disclosure_naming_a_review_off_head_is_refused(self):
        off = self.owner_review(commit=self.OTHER, review_id=6125000000)
        self.assertEqual(self.logins([off, self.relay(named_id=6125000000)]), [])

    def test_two_disclosure_lines_are_refused(self):
        self.assertEqual(self.logins([self.owner_review(), self.relay(lines=2)]), [])

    def test_disclosure_naming_a_bot_review_is_refused(self):
        other = self.owner_review(review_id=6125000001, login="rizzstack-coordinator[bot]")
        self.assertEqual(self.logins([other, self.relay(named_id=6125000001)]), [])

    def test_disclosure_naming_another_human_review_is_refused(self):
        other = self.owner_review(review_id=6125000002, login="someone-else")
        self.assertEqual(self.logins([other, self.relay(named_id=6125000002)]), [])

    def test_edited_relay_body_is_refused(self):
        original = self.owner_review()
        edited = dict(original)
        edited["body"] = original["body"].replace("human", "hurnan")
        self.assertEqual(self.logins([original, self.relay(original=edited)]), [])

    def test_correct_relay_is_accepted(self):
        self.assertEqual(self.logins([self.owner_review(), self.relay()]), [self.BOT])

    def test_bot_form_approval_is_accepted(self):
        self.assertEqual(self.logins([self.bot_form()]), [self.BOT])


class HeadGateTrustTests(unittest.TestCase):
    """W1c: a trusted gate-authority run at the head is not hostile evidence.

    The repo's gate runs on ``pull_request_target`` and checks out the base
    commit, but GitHub attaches that run's check run to the pull request's head
    sha.  The lane must tell that apart from a same-named check produced by
    anything else before it calls the gate unproven.
    """

    PATH = ".github/workflows/gate-authority.yml"

    def check_run(self, suite=111, app="github-actions", name="gate-authority"):
        return {"name": name, "head_sha": HEAD, "check_suite": {"id": suite}, "app": {"slug": app}}

    def workflow_run(self, suite=111, path=None, event="pull_request_target"):
        return {"id": 9, "check_suite_id": suite, "path": path or self.PATH, "event": event}

    def test_a_trusted_pull_request_target_run_at_head_is_accepted(self):
        """The #71 shape: the gate's own run at the head must not block a merge."""
        runs = [self.check_run()]
        workflow_runs = [self.workflow_run()]
        self.assertFalse(lane.head_gate_check_untrusted(runs, workflow_runs))
        gate = {"demanded": False, "error": False, "number": 71, "repo": "mojomast/rizzstack",
                "base_ref": "main", "base_tip": BASE, "head_check_present": False, "runs": []}
        self.assertEqual(lane.gate_authority_state(gate, HEAD, []), (True, None, None))

    def test_a_same_named_check_from_another_workflow_or_event_still_refuses(self):
        for workflow_runs in (
            [self.workflow_run(path=".github/workflows/ci-gate.yml")],
            [self.workflow_run(event="pull_request")],
            [],
        ):
            self.assertTrue(lane.head_gate_check_untrusted([self.check_run()], workflow_runs))
        self.assertTrue(
            lane.head_gate_check_untrusted([self.check_run(app="some-other-app")], [self.workflow_run()])
        )

    def test_unreadable_run_metadata_refuses(self):
        self.assertTrue(lane.head_gate_check_untrusted([self.check_run()], None))
        self.assertTrue(lane.head_gate_check_untrusted([self.check_run()], "not-a-list"))
        self.assertTrue(lane.head_gate_check_untrusted([self.check_run()], [{"id": 9}]))
        self.assertTrue(lane.head_gate_check_untrusted([self.check_run(suite=None)], [self.workflow_run()]))
        self.assertTrue(lane.head_gate_check_untrusted([{"name": "gate-authority", "head_sha": HEAD}], [self.workflow_run()]))


class CollectFactsGateTests(unittest.TestCase):
    """W1c r2: the veto is decided inside collect_facts(), not by the helper alone.

    The helper is only half the rule.  These cases drive the whole fact
    collector through an HTTP double, so a malformed or mixed check-run
    response cannot clear the veto by being filtered out before it is read.
    """

    REPO = "mojomast/rizzstack"
    SUITE = 111
    TRUSTED_RUN = {"id": 9, "check_suite_id": SUITE,
                   "path": ".github/workflows/gate-authority.yml", "event": "pull_request_target"}

    def facts(self, check_runs, workflow_runs=None):
        api = _FakeApi({
            "/pulls/71/reviews": [],
            "/pulls/71/files": [],
            "/pulls/71": {"number": 71, "head": {"sha": HEAD}, "base": {"ref": "main", "sha": BASE}},
            "/commits/%s/check-runs" % HEAD: {"check_runs": check_runs},
            "/actions/runs": {"workflow_runs": workflow_runs if workflow_runs is not None else []},
        })
        out = lane.collect_facts(
            self.REPO, 71, None, "test-token", api_url="https://api.test", http=api,
            pr={"number": 71, "head": {"sha": HEAD}, "base": {"ref": "main", "sha": BASE}},
            required_checks=[],
        )
        return out, api

    def gate(self, check_runs, workflow_runs=None):
        out, _ = self.facts(check_runs, workflow_runs)
        gate = out["gate_authority"] if isinstance(out, dict) else None
        self.assertIsNotNone(gate, "collect_facts returned no gate facts")
        return gate.get("head_check_present")

    def trusted_check(self, suite=SUITE, app="github-actions"):
        return {"name": "gate-authority", "head_sha": HEAD, "check_suite": {"id": suite},
                "app": {"slug": app}}

    def test_a_malformed_gate_record_holds_the_veto(self):
        """A gate-named record with no readable head_sha is untrusted, not absent."""
        malformed = {"name": "gate-authority", "head_sha": None,
                     "check_suite": {"id": self.SUITE}, "app": {"slug": "github-actions"}}
        self.assertTrue(self.gate([malformed]))

    def test_a_malformed_record_beside_a_trusted_run_still_holds_the_veto(self):
        """The veto-overwrite case: one malformed record must not be erased by a trusted one."""
        malformed = {"name": "gate-authority", "head_sha": "not-a-sha",
                     "check_suite": {"id": self.SUITE}, "app": {"slug": "github-actions"}}
        self.assertTrue(self.gate([self.trusted_check(), malformed], [self.TRUSTED_RUN]))

    def test_mixed_trusted_and_untrusted_records_refuse(self):
        untrusted = self.trusted_check(suite=222)
        runs = [self.TRUSTED_RUN, dict(self.TRUSTED_RUN, check_suite_id=222, event="pull_request")]
        self.assertTrue(self.gate([self.trusted_check(), untrusted], runs))

    def test_a_trusted_head_run_clears_only_the_head_check_veto(self):
        out, _ = self.facts([self.trusted_check()], [self.TRUSTED_RUN])
        self.assertFalse(out["gate_authority"]["head_check_present"])

    def test_the_workflow_lookup_is_bounded_to_the_candidate_suites(self):
        """No whole-history scan: the lookup names the suite it is joining."""
        _, api = self.facts([self.trusted_check()], [self.TRUSTED_RUN])
        scans = [url for url in api.calls if "/actions/runs" in url]
        self.assertTrue(scans, "collect_facts made no workflow-run lookup")
        for url in scans:
            self.assertIn("check_suite_id=%d" % self.SUITE, url)
            self.assertNotIn("per_page=100", url.replace("check_suite_id=%d" % self.SUITE, ""))



class GateLookupHardeningTests(unittest.TestCase):
    """The three defects review round 1 found in the new attribution helper."""

    def test_a_non_integer_suite_id_refuses(self):
        """Suite ids are integers: a numeric string is not a validated id."""
        check = {"name": "gate-authority", "head_sha": HEAD, "check_suite": {"id": "111"},
                 "app": {"slug": "github-actions"}}
        runs = [{"id": 9, "check_suite_id": 111,
                 "path": ".github/workflows/gate-authority.yml", "event": "pull_request_target"}]
        self.assertTrue(lane.head_gate_check_untrusted([check], runs))

    def test_the_page_walk_terminates_and_refuses(self):
        """An endless Link: rel=next must end in a refusal, never an unbounded walk."""
        class Endless:
            def __init__(self):
                self.calls = 0
            def __call__(self, url, token):
                self.calls += 1
                payload = {"workflow_runs": [{"id": 9, "check_suite_id": 111,
                                              "path": ".github/workflows/gate-authority.yml",
                                              "event": "pull_request_target"}]}
                link = '<https://api.test%s>; rel="next"' % url
                return payload, link
        api = Endless()
        with self.assertRaises(lane.FetchError):
            lane.fetch_workflow_runs("mojomast/rizzstack", "t", api_url="https://api.test", http=api)
        self.assertLessEqual(api.calls, 10, "the walk must stop at the page bound")

    def test_an_unreadable_name_is_not_silently_dropped(self):
        """A record with no readable name cannot be excluded before validation."""
        class Api:
            def __init__(self):
                self.calls = []
            def __call__(self, url, token):
                self.calls.append(url)
                if "/reviews" in url: return [], None
                if "/files" in url: return [], None
                if "/check-runs" in url:
                    return {"check_runs": [{"name": None, "head_sha": HEAD,
                                            "check_suite": {"id": 111},
                                            "app": {"slug": "github-actions"}}]}, None
                if "/actions/runs" in url: return {"workflow_runs": []}, None
                return {"number": 71, "head": {"sha": HEAD},
                        "base": {"ref": "main", "sha": BASE}}, None
        out = lane.collect_facts("mojomast/rizzstack", 71, None, "t", api_url="https://api.test",
                                 http=Api(), pr={"number": 71, "head": {"sha": HEAD},
                                                 "base": {"ref": "main", "sha": BASE}},
                                 required_checks=[])
        self.assertTrue(out["gate_authority"]["head_check_present"])


class GateAuthorityCompareDirectionTests(unittest.TestCase):
    """W1d: the gated head must contain the current base tip.

    The trusted ``pull_request_target`` run's ``head_sha`` is the pull-request
    head, not a base commit.  Proving that the run judged the current base
    therefore means comparing ``base_tip...run.head_sha``: ``ahead`` says the
    gated head contains the base tip, ``identical`` says it is the tip.  The
    reverse compare reports ``behind`` for every normal PR whose branch has
    moved past the base, which is the shape that refused rizzstack#73 while its
    gate run was green and pinned to exactly the current main.
    """

    REPO = "mojomast/rizzstack"
    SUITE = 111
    RUN_ID = 9
    PR = 73
    WORKFLOW = ".github/workflows/gate-authority.yml"

    def base(self):
        return "c" * 40

    def head(self):
        return "a" * 40

    def workflow_run(self, run_base=None):
        head = self.head()
        base = self.base()
        return {
            "id": self.RUN_ID,
            "check_suite_id": self.SUITE,
            "path": self.WORKFLOW,
            "event": "pull_request_target",
            "head_sha": head,
            "status": "completed",
            "conclusion": "success",
            "created_at": "2026-12-02T01:30:38Z",
            "run_started_at": "2026-12-02T01:30:36Z",
            "pull_requests": [
                {
                    "number": self.PR,
                    "head": {"sha": head},
                    "base": {"ref": "main", "sha": run_base or base},
                }
            ],
            "repository": {"full_name": self.REPO},
            "head_repository": {"full_name": self.REPO},
        }

    def pr(self):
        return {
            "number": self.PR,
            "head": {"sha": self.head()},
            "base": {"ref": "main", "sha": self.base()},
        }

    def facts(self, base_status="ahead", head_status="behind", compare_error=None,
              compare_files=None, run_base=None, files_present=True, base_sha_missing=False):
        """Drive gate_authority_facts through a GitHub double in both directions.

        The base-first key is the direction the fix must request; the head-first
        key reproduces GitHub's real answer for the reversed direction, so the
        old code reaches a measured ``behind`` instead of an unreadable fact.
        """
        head = self.head()
        base = self.base()
        responses = {
            "git/ref/heads/main": {"object": {"sha": base}},
            "check-suites/%d" % self.SUITE: {"app": {"slug": "github-actions"}},
            "compare/%s...%s" % (base, head): (
                compare_error
                if compare_error is not None
                else {
                    "status": base_status,
                    "files": compare_files
                    if compare_files is not None
                    else [{"filename": "scripts/merge_lane_v5.py", "status": "modified"}],
                }
            ),
            "compare/%s...%s" % (head, base): (
                compare_error
                if compare_error is not None
                else {"status": head_status, "files": []}
            ),
        }
        if not files_present:
            responses["compare/%s...%s" % (base, head)] = {"status": base_status}
        run = self.workflow_run(run_base=run_base)
        if base_sha_missing:
            run["pull_requests"][0]["base"].pop("sha", None)
        api = _FakeApi(responses)
        out = lane.gate_authority_facts(
            self.REPO,
            self.PR,
            self.pr(),
            [run],
            "test-token",
            api_url="https://api.test",
            http=api,
            demanded=True,
        )
        return out, api

    def identical_facts(self):
        """The equal-SHA case: the run's head is the base tip itself."""
        sha = "d" * 40
        run = self.workflow_run()
        run["head_sha"] = sha
        run["pull_requests"][0]["head"]["sha"] = sha
        run["pull_requests"][0]["base"]["sha"] = sha
        pr = {"number": self.PR, "head": {"sha": sha}, "base": {"ref": "main", "sha": sha}}
        api = _FakeApi({
            "git/ref/heads/main": {"object": {"sha": sha}},
            "check-suites/%d" % self.SUITE: {"app": {"slug": "github-actions"}},
            "compare/%s...%s" % (sha, sha): {"status": "identical", "files": []},
        })
        out = lane.gate_authority_facts(
            self.REPO, self.PR, pr, [run], "test-token",
            api_url="https://api.test", http=api, demanded=True,
        )
        return out, api

    def test_a_gate_run_at_the_head_is_proven_against_an_ancestor_base(self):
        """The #73 shape: run head == PR head, base an ancestor, all green."""
        facts, _api = self.facts()
        self.assertEqual(
            lane.gate_authority_state(facts, self.head(), []),
            (True, None, self.RUN_ID),
        )

    def test_the_compare_is_directed_from_the_base_tip_to_the_gated_head(self):
        """The lane must ask GitHub for base_tip...head, not head...base_tip."""
        _facts, api = self.facts()
        compares = [url for url in api.calls if "/compare/" in url]
        self.assertEqual(len(compares), 1)
        self.assertIn("compare/%s...%s" % (self.base(), self.head()), compares[0])

    def test_a_changed_gate_path_in_the_compare_still_refuses(self):
        """The base-first compare's file list still feeds the gate-code check."""
        entries = (
            {"filename": ".github/scripts/lease_tamper.py", "status": "modified"},
            {"filename": ".github/workflows/gate-authority.yml", "status": "modified"},
            {"filename": "docs/moved.md", "previous_filename": ".github/scripts/lease_tamper.py", "status": "renamed"},
        )
        for entry in entries:
            with self.subTest(entry=entry["filename"]):
                facts, _api = self.facts(compare_files=[entry])
                self.assertEqual(
                    lane.gate_authority_state(facts, self.head(), []),
                    (False, "gate_authority_stale_gate", self.RUN_ID),
                )

    def payload_facts(self, tip, payload_base, run_base=None, base_status="ahead", compare_files=None):
        """A run whose entry and PR payload are older than the fetched tip.

        ``tip`` is what the base ref resolves to now; ``payload_base`` is the
        PR payload's recorded base sha; ``run_base`` is the run entry's base
        sha.  The base-first compare is against the tip.
        """
        head = self.head()
        responses = {
            "git/ref/heads/main": {"object": {"sha": tip}},
            "check-suites/%d" % self.SUITE: {"app": {"slug": "github-actions"}},
            "compare/%s...%s" % (tip, head): {
                "status": base_status,
                "files": compare_files
                if compare_files is not None
                else [{"filename": "scripts/merge_lane_v5.py", "status": "modified"}],
            },
            "compare/%s...%s" % (head, tip): {"status": "behind", "files": []},
        }
        pr = {"number": self.PR, "head": {"sha": head}, "base": {"ref": "main", "sha": payload_base}}
        run = self.workflow_run(run_base=run_base or payload_base)
        api = _FakeApi(responses)
        out = lane.gate_authority_facts(
            self.REPO, self.PR, pr, [run], "test-token",
            api_url="https://api.test", http=api, demanded=True,
        )
        return out, api

    def test_a_run_whose_entry_names_an_older_base_sha_before_a_moved_tip_is_refused(self):
        """The payload and the entry agree on an older sha; the tip moved on."""
        older = self.base()
        facts, _api = self.payload_facts(tip="e" * 40, payload_base=older, run_base=older)
        self.assertEqual(
            lane.gate_authority_state(facts, self.head(), []),
            (False, "gate_authority_wrong_base", self.RUN_ID),
        )

    def test_a_run_whose_entry_names_the_current_tip_is_proven_even_when_the_payload_is_older(self):
        """The mirror: the entry names the current tip while the payload lags."""
        facts, _api = self.payload_facts(tip=self.base(), payload_base="b" * 40, run_base=self.base())
        self.assertEqual(
            lane.gate_authority_state(facts, self.head(), []),
            (True, None, self.RUN_ID),
        )

    def test_a_run_tied_to_an_older_base_is_refused(self):
        """Ancestry alone is not proof: the run must have judged the base tip."""
        facts, _api = self.facts(run_base="b" * 40)
        self.assertEqual(
            lane.gate_authority_state(facts, self.head(), []),
            (False, "gate_authority_wrong_base", self.RUN_ID),
        )

    def test_a_run_without_a_base_sha_is_refused(self):
        """A run with no entry base sha has not proved which base it judged."""
        facts, _api = self.facts(base_sha_missing=True)
        self.assertEqual(
            lane.gate_authority_state(facts, self.head(), []),
            (False, "gate_authority_wrong_base", self.RUN_ID),
        )

    def test_an_incomplete_or_malformed_file_list_is_refused(self):
        """No readable, complete change set can ever prove the gate."""
        cases = {
            "non_list": dict(compare_files="not-a-list"),
            "limit": dict(compare_files=[{"filename": "docs/f%03d.md" % index, "status": "modified"} for index in range(300)]),
            "missing_key": dict(files_present=False),
            "malformed_entry": dict(compare_files=[{"status": "modified"}]),
            "mixed_list": dict(compare_files=[{"filename": "docs/readme.md", "status": "modified"}, {"status": "modified"}]),
        }
        for name, kwargs in cases.items():
            with self.subTest(case=name):
                facts, _api = self.facts(**kwargs)
                self.assertEqual(
                    lane.gate_authority_state(facts, self.head(), []),
                    (False, "gate_authority_stale_gate", self.RUN_ID),
                )

    def test_a_base_that_moved_past_the_gated_head_is_refused(self):
        """A base the gated head does not contain is still a wrong base."""
        for status, reverse in (("diverged", "diverged"), ("behind", "ahead")):
            with self.subTest(status=status):
                facts, _api = self.facts(base_status=status, head_status=reverse)
                self.assertEqual(
                    lane.gate_authority_state(facts, self.head(), []),
                    (False, "gate_authority_wrong_base", self.RUN_ID),
                )

    def test_an_unreadable_compare_refuses(self):
        """An unreadable compare is flagged unreadable and refused as unproven."""
        facts, _api = self.facts(compare_error=lane.FetchError("compare unavailable"))
        self.assertTrue(facts["error"])
        self.assertIsNone(facts["runs"][0]["compare_status"])
        self.assertEqual(
            lane.gate_authority_state(facts, self.head(), []),
            (False, "gate_authority_unproven", None),
        )

    def test_an_identical_compare_is_accepted(self):
        """A run whose head is the base tip is proven (equal SHA, identical)."""
        facts, api = self.identical_facts()
        sha = "d" * 40
        self.assertIn("compare/%s...%s" % (sha, sha), " ".join(api.calls))
        self.assertEqual(
            lane.gate_authority_state(facts, sha, []),
            (True, None, self.RUN_ID),
        )


if __name__ == "__main__":
    unittest.main()


# --- W4 lane half: a lease PR reaches the checker (OR-0015 re-cut) ----------

LEASE_CONTRACT_BODY = {
    "acceptance_criteria": [
        {"id": "AC-001", "statement": "the sample slice does one thing",
         "tests": ["tests/test_sample.py::test_one"], "verification": "test"},
    ],
    "authorization": {"human_gates": ["merge", "tag", "release", "deploy", "publish"],
                      "not_authorized": ["merge", "tag", "release", "deploy", "publish"]},
    "contract_version": "acdd/1",
    "evidence_required": ["red", "green", "review"],
    "id": "lease-sample",
    "interfaces": [],
    "outcome": {"observable_behavior": ["one thing"], "summary": "one thing"},
    "risk": {"blast_radius": "none", "reasons": ["sample"], "tier": "medium"},
    "scope": {"assigned_files": ["bundlebees_plugin/example.py"],
              "prohibited": ["CHANGELOG.md"],
              "read_only": [],
              "test_files": ["tests/test_sample.py"]},
    "source_rev": "9" * 40,
    "tdd": {"applicable": True},
    "title": "sample slice",
    "verification": {"commands": ["python3 -m pytest -q"], "independent": True, "integration": True},
}


def lease_contract_sha():
    body = {key: value for key, value in LEASE_CONTRACT_BODY.items() if key != "review"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def lease_pr_facts(**overrides):
    """A lease PR measured by the lane: one added contract and one added lease."""
    contract_sha = lease_contract_sha()
    contract = dict(LEASE_CONTRACT_BODY)
    contract["review"] = {"approved_at": "2026-12-02T00:00:00Z", "approved_by": "Kyle typed",
                          "contract_sha256": contract_sha, "status": "approved"}
    contract_path = ".rizzstack/contracts/%s.json" % contract_sha
    lease = {
        "branch": "feat/lease-sample", "contract_id": "lease-sample",
        "contract_sha256": contract_sha,
        "derived_from": {"approved_at": "2026-12-02T00:00:00Z", "approved_by": "Kyle typed",
                         "contract": contract_path},
        "id": "lease-sample", "lease_version": "rizzstack.lease/1",
        "review": {"approved_at": "2026-12-02T00:00:00Z", "approved_by": "Kyle typed",
                   "note": "frozen", "status": "frozen"},
        "scope": LEASE_CONTRACT_BODY["scope"], "slice": "lease-sample",
        "source_rev": LEASE_CONTRACT_BODY["source_rev"],
    }
    lease_path = ".rizzstack/leases/lease-sample.json"
    block = {
        "repo": "mojomast/example", "number": 101, "head": HEAD, "base": BASE,
        "changed_paths": [contract_path, lease_path], "added": [contract_path, lease_path],
        "deleted": [], "modified": [],
        "contract_path": contract_path,
        "contract_bytes": json.dumps(contract, sort_keys=True, indent=2),
        "lease_path": lease_path,
        "lease_bytes": json.dumps(lease, sort_keys=True, indent=2),
        "owner_approval": {"state": "APPROVE", "at": HEAD, "review_id": 42},
        "checks": {"lease_tamper": "success", "gate_authority": "success",
                   "ci_gate": "success", "at": HEAD},
        "host_review": {"state": "APPROVE", "at": HEAD, "login": "rizzstack-reviewer[bot]",
                        "sources_complete": True},
    }
    block.update(overrides)
    value = facts(lease_pr=block)
    value["class"] = lane.LEASE_PR
    value["pr"]["files"] = [contract_path, lease_path]
    return value


class _FakePreauth:
    """Stand-in for scripts/preauth.py: records the check call, never signs."""

    class PreauthRefused(Exception):
        def __init__(self, reason):
            self.reason = reason

    def __init__(self):
        self.calls = []

    def check(self, data, signature, repo, base_rev, contract_sha256, tier, now, facts, is_ancestor):
        document = json.loads(data.decode("utf-8"))
        self.calls.append({"repo": repo, "base": base_rev, "contract": contract_sha256,
                           "tier": tier, "facts": facts,
                           "action": document.get("action_class")})
        return {"ok": True, "contract_sha256": contract_sha256,
                "envelope_id": document.get("id"), "reason": "preauth_ok"}


def _store(action="merge_slice", contract=None, slice_id=None, source_rev=None):
    contract = contract or PROVENANCE["contract_sha256"]
    document = {"action_class": action, "id": "pa-1", "nonce": "n" * 32, "conditions": [],
                "review": {"t3_reviewer_login": lane.REVIEWER_LOGIN},
                "contracts": [{"repo": "mojomast/example", "contract_sha256": contract,
                               "slice": slice_id or PROVENANCE["slice"],
                               "source_rev": source_rev or SLICE_SOURCE_REV}]}
    data = json.dumps(document, sort_keys=True).encode("utf-8")
    return {"envelopes": [{"name": "e.json", "data": data, "signature": b"sig"}],
            "ledger": {"revoked": [], "consumed": [], "nonces": {}, "attempts": {},
                       "bees_in_flight": 0}}


class LeasePrLaneTests(unittest.TestCase):
    def setUp(self):
        self.fake = _FakePreauth()
        self._saved = lane.preauth
        lane.preauth = self.fake

    def tearDown(self):
        lane.preauth = self._saved

    def authorize(self, value, verdict, action="merge_slice"):
        return lane.authorize_merge(verdict, value, _store(action), "mojomast/example", BASE,
                                    None, lambda older, newer: True)

    def test_a_lease_pr_reaches_the_checker_as_merge_lease_pr(self):
        value = lease_pr_facts()
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["class"], lane.LEASE_PR)
        decision = self.authorize(value, verdict, "merge_lease_pr")
        self.assertTrue(decision["ok"], decision)
        self.assertEqual(len(self.fake.calls), 1)
        self.assertEqual(self.fake.calls[0]["contract"], lease_contract_sha())
        self.assertEqual(self.fake.calls[0]["facts"]["lease_pr"]["head"], HEAD)
        self.assertEqual(self.fake.calls[0]["tier"], verdict["tier"])

    def test_any_other_non_slice_pr_still_refuses_contract_unknown(self):
        value = facts()
        verdict = {"merge": True, "class": lane.NON_SLICE, "tier": "T2", "head": HEAD}
        decision = self.authorize(value, verdict)
        self.assertFalse(decision["ok"])
        self.assertEqual(decision["reason"], "preauth_contract_unknown")
        self.assertEqual(self.fake.calls, [])

    def test_an_unmeasured_lease_fact_refuses(self):
        value = lease_pr_facts()
        value["lease_pr"]["checks"] = {"lease_tamper": "success", "gate_authority": "success",
                                       "ci_gate": "success", "at": OLDER}
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "lease_pr_evidence_unproven")

        value = lease_pr_facts(owner_approval={"state": "NONE", "at": HEAD, "review_id": 0})
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "lease_pr_evidence_unproven")

        value = lease_pr_facts(modified=["policy/preauth.md"])
        verdict = lane.decide(value)
        self.assertFalse(verdict["merge"])
        self.assertEqual(verdict["reason"], "lease_pr_shape_invalid")

    def test_one_use_is_recorded_exactly_once(self):
        value = lease_pr_facts()
        verdict = lane.decide(value)
        recorded = []
        saved = (lane.preauth_lock, lane.load_preauth_store, lane.measure_base_rev,
                 lane.authorize_merge, lane.record_preauth_use)
        lane.preauth_lock = lambda directory: __import__("contextlib").nullcontext(Path(directory))
        lane.load_preauth_store = lambda directory: _store()
        lane.measure_base_rev = lambda repo, base_ref: BASE
        lane.authorize_merge = lambda *args, **kwargs: {"ok": True, "contract_sha256": lease_contract_sha(),
                                                        "envelope_id": "fake"}
        lane.record_preauth_use = lambda *args, **kwargs: recorded.append(args) or True
        try:
            args = types.SimpleNamespace(merge=True, repo=".", repo_slug="mojomast/example", pr=101)
            import contextlib
            with contextlib.ExitStack() as stack:
                lane.preauthorize(verdict, value, {"base": {"ref": "main"}}, HEAD, args, None, stack)
        finally:
            (lane.preauth_lock, lane.load_preauth_store, lane.measure_base_rev,
             lane.authorize_merge, lane.record_preauth_use) = saved
        self.assertTrue(verdict["preauth"]["ok"])
        self.assertEqual(len(recorded), 1)

    def test_a_slice_still_takes_the_existing_merge_slice_path(self):
        value = facts(verify={"records": [verify()], "compare": {},
                              "provenance": dict(PROVENANCE, source_rev=SLICE_SOURCE_REV)})
        value["class"] = lane.SLICE
        value["lease_tamper"] = gate_record(tail="lease-tamper: class=slice TIER=T3\n")
        verdict = lane.decide(value)
        self.assertTrue(verdict["merge"], verdict)
        self.assertEqual(verdict["class"], lane.SLICE)
        decision = self.authorize(value, verdict)
        self.assertTrue(decision["ok"], decision)
        self.assertEqual(self.fake.calls[0]["contract"], PROVENANCE["contract_sha256"])
