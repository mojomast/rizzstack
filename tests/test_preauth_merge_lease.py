"""P6: merge one lease PR under a signed pre-authorization envelope (RED).

This is the test-first half of the W4 slice.  Every test here fails on the base
commit because the ``merge_lease_pr`` action class does not exist yet and the
module's refusal set does not carry the two reasons the class needs.

The rule under test, in one sentence: an envelope may merge one lease PR only
when the PR touches nothing but ``.rizzstack/**`` metadata, the added contract
and lease agree with each other and with their own bytes, and the owner's
approval plus the three gate checks plus the host verdict are all measured at
the PR head the lane is about to merge.

Nothing here mints, reads or trusts a key; the trust root is a throwaway file,
as in ``tests/test_preauth_envelope.py``.
"""

import base64
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "scripts" / "preauth.py"
SCRIPTS = ROOT / "scripts"

NOW = datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc)
REPO = "mojomast/bundlebees"
SIGNED_BASE = "a" * 40
CURRENT_BASE = "b" * 40
HEAD = "c" * 40
SOURCE_REV = "758e0b6e" + "0" * 32
NONCE = "4f1c2a9e8b7d6c5b4a39281706f5e4d3"
ENVELOPE_ID = "pa-20261202-p6"
SLICE = "sample-slice"
OWNER_LINE = "Kyle (owner) typed: approved 0123456789ab on 2026-12-02"
TEST_POLICY = b"# preauth policy under test\n"

HOST = "rizzstack-reviewer[bot]"


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical(value):
    """The contract hash: sha256 over the sorted compact JSON with ``review`` removed."""
    body = {key: item for key, item in value.items() if key != "review"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fingerprint(public_line):
    blob = base64.b64decode(public_line.split()[1])
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")


def _signers_bytes(path):
    return Path(path).read_bytes()


def load_module():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("preauth_under_test_p6", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Keys:
    """A throwaway owner key and trust root, in a temp dir."""

    def __init__(self, principal="kyle"):
        self.dir = Path(tempfile.mkdtemp(prefix="preauth-p6-"))
        self.key = self.dir / "owner"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test-owner",
                        "-f", str(self.key)], check=True, capture_output=True)
        self.public = (self.dir / "owner.pub").read_text().strip()
        self.fingerprint = fingerprint(self.public)
        parts = self.public.split()
        self.line = '%s namespaces="rizzstack-preauth" %s %s' % (principal, parts[0], parts[1])
        self.signers = self.dir / "allowed_signers"
        self.signers.write_text(self.line + "\n")

    def sign(self, data):
        message = self.dir / "envelope.json"
        message.write_bytes(data)
        signature = self.dir / "envelope.json.sig"
        if signature.exists():
            signature.unlink()
        subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(self.key),
                        "-n", "rizzstack-preauth", str(message)], check=True, capture_output=True)
        return signature.read_bytes()

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


CONTRACT_BODY = {
    "acceptance_criteria": [
        {"id": "AC-001", "statement": "an envelope with the merge_lease_pr class merges one lease PR",
         "tests": ["tests/test_placeholder.py::Placeholder::test_one"], "verification": "test"},
    ],
    "authorization": {
        "human_gates": ["merge", "tag", "release", "deploy", "publish"],
        "not_authorized": ["merge", "tag", "release", "deploy", "publish", "restart",
                           "force-push", "branch deletion", "edit approved tests"],
    },
    "contract_version": "acdd/1",
    "evidence_required": ["red", "green", "review"],
    "id": SLICE,
    "interfaces": [],
    "outcome": {"observable_behavior": ["one lease PR merges under an envelope"],
                "summary": "sample slice used only by these tests"},
    "risk": {"blast_radius": "one lease PR", "reasons": ["sample"], "tier": "medium"},
    "scope": {
        "assigned_files": ["docs/sample.md"],
        "prohibited": ["CHANGELOG.md", ".rizzstack/**"],
        "read_only": ["policy/outside-review.md"],
        "test_files": ["tests/test_placeholder.py"],
    },
    "source_rev": SOURCE_REV,
    "tdd": {"applicable": True},
    "title": "Sample slice",
    "verification": {"commands": ["python3 -m pytest -q tests/test_placeholder.py"],
                     "independent": True, "integration": False},
}


def envelope(**overrides):
    value = {
        "schema": "rizzstack.preauth/2",
        "id": ENVELOPE_ID,
        "issuer": "kyle",
        "issued_at": stamp(NOW - timedelta(hours=1)),
        "expires_at": stamp(NOW + timedelta(days=2)),
        "nonce": NONCE,
        "action_class": "merge_lease_pr",
        "repos": [REPO],
        "bases": {REPO: SIGNED_BASE},
        "contracts": [{"repo": REPO, "slice": SLICE, "contract_sha256": canonical(CONTRACT_BODY),
                       "source_rev": SOURCE_REV, "max_tier": "T3"}],
        "review": {"t3_reviewer_login": HOST},
        "budget": {"max_merges": 2, "max_bees": 3, "max_attempts_per_contract": 3},
        "conditions": [{"name": "P6", "fact": "lease_pr_shape", "value": "measured"}],
        "max_uses": 5,
        "created_from": "owner-chat:p6",
    }
    value.update(overrides)
    return value


def facts(**overrides):
    value = {"revoked": [], "consumed": [], "nonces": {}, "attempts": {}, "bees_in_flight": 0}
    value.update(overrides)
    return value


def lease_case(contract_body=None, lease_overrides=None, facts_overrides=None):
    """A consistent lease PR: contract bytes, lease bytes, the diff and the measured facts."""
    body = contract_body if contract_body is not None else CONTRACT_BODY
    contract_sha = canonical(body)
    contract_file = dict(body)
    contract_file["review"] = {
        "approved_at": "2026-12-02T00:00:00Z",
        "approved_by": OWNER_LINE,
        "contract_sha256": contract_sha,
        "status": "approved",
    }
    contract_bytes = json.dumps(contract_file, sort_keys=True, indent=2)
    contract_path = ".rizzstack/contracts/%s.json" % contract_sha
    lease = {
        "branch": "feat/%s" % body["id"],
        "contract_id": body["id"],
        "contract_sha256": contract_sha,
        "derived_from": {"approved_at": "2026-12-02T00:00:00Z", "approved_by": OWNER_LINE,
                         "contract": contract_path},
        "id": body["id"],
        "lease_version": "rizzstack.lease/1",
        "review": {"approved_at": "2026-12-02T00:00:00Z", "approved_by": OWNER_LINE,
                   "note": "contract_sha256 names the approved frozen contract", "status": "frozen"},
        "scope": body["scope"],
        "slice": body["id"],
        "source_rev": body["source_rev"],
        "verify_sha": body["source_rev"],
    }
    lease.update(lease_overrides or {})
    lease_path = ".rizzstack/leases/%s.json" % lease["slice"]
    lease_bytes = json.dumps(lease, sort_keys=True, indent=2)
    measured = facts(lease_pr={
        "repo": REPO,
        "number": 101,
        "head": HEAD,
        "base": CURRENT_BASE,
        "changed_paths": [contract_path, lease_path],
        "added": [contract_path, lease_path],
        "deleted": [],
        "modified": [],
        "contract_path": contract_path,
        "contract_bytes": contract_bytes,
        "lease_path": lease_path,
        "lease_bytes": lease_bytes,
        "owner_approval": {"state": "APPROVE", "at": HEAD, "review_id": 6160498622},
        "checks": {"lease_tamper": "success", "gate_authority": "success",
                   "ci_gate": "success", "at": HEAD},
        "host_review": {"state": "APPROVE", "at": HEAD, "login": HOST, "sources_complete": True},
    })
    measured.update(facts_overrides or {})
    value = envelope(contracts=[{"repo": REPO, "slice": body["id"], "contract_sha256": contract_sha,
                                 "source_rev": body["source_rev"], "max_tier": "T3"}])
    return value, measured


class LeaseCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = load_module()
        cls.keys = Keys()

    @classmethod
    def tearDownClass(cls):
        cls.keys.close()

    def decide(self, value, measured, *, contract=None, tier="T3"):
        data = json.dumps(value, sort_keys=True).encode("utf-8")
        signature = self.keys.sign(data)
        contract_sha = contract if contract is not None else canonical(CONTRACT_BODY)
        return self.pre._check_for_tests(
            data, signature, allowed_signers=str(self.keys.signers),
            allowed_signers_bytes=_signers_bytes(self.keys.signers), policy_bytes=TEST_POLICY,
            trusted_fingerprints=frozenset({self.keys.fingerprint}), repo=REPO,
            base_rev=CURRENT_BASE, contract_sha256=contract_sha, tier=tier, now=NOW,
            facts=measured,
            is_ancestor=lambda older, newer: older == SIGNED_BASE and newer == CURRENT_BASE)

    def refused(self, reason, value, measured, **kwargs):
        with self.assertRaises(self.pre.PreauthRefused) as caught:
            self.decide(value, measured, **kwargs)
        self.assertEqual(caught.exception.args, (reason,))
        self.assertEqual(caught.exception.reason, reason)


class MergeLeasePrAcceptTest(LeaseCase):
    def test_merge_lease_pr_merges_one_lease_pr(self):
        value, measured = lease_case()
        decision = self.decide(value, measured)
        self.assertTrue(decision["ok"])
        self.assertEqual(decision["contract_sha256"], canonical(CONTRACT_BODY))

    def test_merge_lease_pr_is_an_allowed_action_class(self):
        self.assertIn("merge_lease_pr", self.pre.ALLOWED_ACTION_CLASSES)


class MergeLeasePrBudgetTest(LeaseCase):
    def test_more_than_five_uses_is_forbidden(self):
        value, measured = lease_case()
        # the positive control: the class itself works at the ceiling, so the refusal below is
        # about the count and not about the class being unknown to the module
        self.assertTrue(self.decide(envelope(max_uses=5, contracts=value["contracts"]), measured)["ok"])
        self.refused("envelope_action_forbidden", envelope(max_uses=6, contracts=value["contracts"]),
                     measured)

    def test_five_uses_is_the_ceiling(self):
        value, measured = lease_case()
        decision = self.decide(envelope(max_uses=5, contracts=value["contracts"]), measured)
        self.assertTrue(decision["ok"])

    def test_four_prior_uses_decide_ok_and_the_fifth_is_recorded(self):
        # the boundary is five prior uses, not the fifth request: with four recorded inside the
        # window this request is the fifth use and must succeed
        value, measured = lease_case()
        measured["consumed"] = self._spent(stamp(NOW - timedelta(days=1)), count=4)
        decision = self.decide(self._roomy(value), measured)
        self.assertTrue(decision["ok"])

    def _spent(self, used_at, count=5):
        return [{"envelope_id": ENVELOPE_ID,
                 "contract_sha256": hashlib.sha256(("use-%d" % n).encode()).hexdigest(),
                 "used_at": used_at}
                for n in range(count)]

    def _roomy(self, value):
        # the lease class's cap is five uses; give the envelope a merge budget that does not
        # bite first, so a refusal here is the five-use window and nothing else
        return envelope(max_uses=5, contracts=value["contracts"],
                        budget={"max_merges": 6, "max_bees": 3, "max_attempts_per_contract": 3})

    def test_a_sixth_use_inside_the_seven_day_window_is_refused(self):
        value, measured = lease_case()
        measured["consumed"] = self._spent(stamp(NOW - timedelta(days=1)))
        self.refused("envelope_budget_exhausted", self._roomy(value), measured)

    def test_uses_older_than_the_window_do_not_count(self):
        value, measured = lease_case()
        measured["consumed"] = self._spent(stamp(NOW - timedelta(days=8)))
        decision = self.decide(self._roomy(value), measured)
        self.assertTrue(decision["ok"])


class MergeLeasePrShapeTest(LeaseCase):
    def test_a_change_outside_the_lease_metadata_refuses(self):
        value, measured = lease_case()
        lease_pr = measured["lease_pr"]
        lease_pr["changed_paths"] = lease_pr["changed_paths"] + ["policy/preauth.md"]
        lease_pr["modified"] = ["policy/preauth.md"]
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_two_added_contracts_refuse(self):
        value, measured = lease_case()
        extra = ".rizzstack/contracts/%s.json" % ("f" * 64)
        measured["lease_pr"]["changed_paths"].append(extra)
        measured["lease_pr"]["added"].append(extra)
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_an_added_lease_whose_contract_sha256_is_wrong_refuses(self):
        value, measured = lease_case(lease_overrides={"contract_sha256": "f" * 64})
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_contract_without_the_owner_approved_by_refuses(self):
        body = json.loads(json.dumps(CONTRACT_BODY))
        value, measured = lease_case(contract_body=body)
        contract = json.loads(measured["lease_pr"]["contract_bytes"])
        contract["review"]["approved_by"] = ""
        measured["lease_pr"]["contract_bytes"] = json.dumps(contract, sort_keys=True, indent=2)
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_contract_with_a_placeholder_approver_refuses(self):
        # a non-empty placeholder is not an approval: the field must carry the owner's line
        value, measured = lease_case()
        contract = json.loads(measured["lease_pr"]["contract_bytes"])
        contract["review"]["approved_by"] = "PENDING — owner line not yet given"
        measured["lease_pr"]["contract_bytes"] = json.dumps(contract, sort_keys=True, indent=2)
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_lease_whose_approval_record_differs_from_the_contract_refuses(self):
        value, measured = lease_case(lease_overrides={"review": {
            "approved_at": "2026-12-02T00:00:00Z",
            "approved_by": "someone else typed: approved",
            "note": "contract_sha256 names the approved frozen contract",
            "status": "frozen",
        }})
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_hand_edited_contract_refuses(self):
        value, measured = lease_case()
        contract = json.loads(measured["lease_pr"]["contract_bytes"])
        contract["title"] = "Edited after the owner approved the hash"
        measured["lease_pr"]["contract_bytes"] = json.dumps(contract, sort_keys=True, indent=2)
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_lease_whose_scope_differs_from_the_contract_refuses(self):
        scope = json.loads(json.dumps(CONTRACT_BODY["scope"]))
        scope["assigned_files"] = ["docs/other.md"]
        value, measured = lease_case(lease_overrides={"scope": scope})
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_lease_whose_source_rev_differs_from_the_contract_refuses(self):
        value, measured = lease_case(lease_overrides={"source_rev": "9" * 40})
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_lease_whose_id_differs_from_the_contract_refuses(self):
        value, measured = lease_case(lease_overrides={"id": "another-slice"})
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_lease_whose_verify_sha_names_another_commit_refuses(self):
        value, measured = lease_case(lease_overrides={"verify_sha": "9" * 40})
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_lease_that_deletes_a_contract_refuses(self):
        value, measured = lease_case()
        gone = ".rizzstack/contracts/%s.json" % ("e" * 64)
        measured["lease_pr"]["changed_paths"].append(gone)
        measured["lease_pr"]["deleted"].append(gone)
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_modified_existing_lease_refuses(self):
        # a looser detector that only counts added paths under .rizzstack/** passes this one
        value, measured = lease_case()
        touched = ".rizzstack/leases/preauth-envelope.json"
        measured["lease_pr"]["changed_paths"].append(touched)
        measured["lease_pr"]["modified"].append(touched)
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_an_extra_added_metadata_file_refuses(self):
        # a looser detector that accepts any added path under .rizzstack/** passes this one
        value, measured = lease_case()
        extra = ".rizzstack/notes/coordinator.md"
        measured["lease_pr"]["changed_paths"].append(extra)
        measured["lease_pr"]["added"].append(extra)
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_an_extra_changed_protected_path_refuses_as_a_shape_error(self):
        # precedence: a diff that is not exactly the two added metadata files is refused by the
        # shape rule first, even when the extra path is one AC-004 would also protect
        value, measured = lease_case()
        self.assertTrue(self.decide(value, measured)["ok"])
        measured["lease_pr"]["added"].append("scripts/preauth.py")
        measured["lease_pr"]["changed_paths"].append("scripts/preauth.py")
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_a_second_added_lease_refuses(self):
        # a looser detector that pins only the contract count passes this one
        value, measured = lease_case()
        extra = ".rizzstack/leases/another-slice.json"
        measured["lease_pr"]["changed_paths"].append(extra)
        measured["lease_pr"]["added"].append(extra)
        self.refused("envelope_lease_shape_invalid", value, measured)


NEVER_PREAUTHORIZABLE = (
    "policy/preauth.md",
    "policy/allowed_signers",
    "policy/outside-review.md",
    "scripts/preauth.py",
    "scripts/preauth_verify.py",
    "scripts/merge_lane_v5.py",
    "schemas/preauth.schema.json",
    ".github/scripts/lease_tamper.py",
    ".github/workflows/slop-lint.yml",
    ".rizzstack/leases/another-lease.json",
    "tests/test_preauth_merge_lease.py",
    "tests/test_preauth_envelope.py",
    "tests/test_merge_lane_v5.py",
    "tests/test_gate_authority.py",
    "tests/test_lease_tamper.py",
)


class MergeLeasePrNeverPreauthorizableTest(LeaseCase):
    def test_a_lease_for_the_preauth_system_itself_cannot_be_preauthorized(self):
        # the positive control: an ordinary slice's lease merges, so each refusal below is the rule
        value, measured = lease_case()
        self.assertTrue(self.decide(value, measured)["ok"])
        for path in NEVER_PREAUTHORIZABLE:
            body = json.loads(json.dumps(CONTRACT_BODY))
            body["scope"]["assigned_files"] = [path]
            value, measured = lease_case(contract_body=body)
            self.refused("envelope_action_forbidden", value, measured)

    def test_a_lease_that_assigns_the_merge_lane_cannot_be_preauthorized(self):
        # the lane decides whether to proceed and calls the checker, so it protects itself
        value, measured = lease_case()
        self.assertTrue(self.decide(value, measured)["ok"])
        body = json.loads(json.dumps(CONTRACT_BODY))
        body["scope"]["assigned_files"] = ["scripts/merge_lane_v5.py"]
        value, measured = lease_case(contract_body=body)
        self.refused("envelope_action_forbidden", value, measured)

    def test_a_lease_that_assigns_a_workflow_cannot_be_preauthorized(self):
        value, measured = lease_case()
        self.assertTrue(self.decide(value, measured)["ok"])
        body = json.loads(json.dumps(CONTRACT_BODY))
        body["scope"]["assigned_files"] = [".github/workflows/perf.yml"]
        value, measured = lease_case(contract_body=body)
        self.refused("envelope_action_forbidden", value, measured)


class MergeLeasePrEvidenceTest(LeaseCase):
    def test_owner_approval_must_be_at_the_exact_head(self):
        value, measured = lease_case()
        measured["lease_pr"]["owner_approval"]["at"] = "d" * 40
        self.refused("envelope_merge_evidence_unproven", value, measured)

    def test_a_missing_owner_approval_refuses(self):
        value, measured = lease_case()
        measured["lease_pr"]["owner_approval"] = {"state": "NONE", "at": HEAD, "review_id": 0}
        self.refused("envelope_merge_evidence_unproven", value, measured)

    def test_every_gate_check_must_be_green_at_the_head(self):
        for name in ("lease_tamper", "gate_authority", "ci_gate"):
            value, measured = lease_case()
            measured["lease_pr"]["checks"][name] = "failure"
            self.refused("envelope_merge_evidence_unproven", value, measured)

    def test_the_gate_checks_must_be_measured_at_the_head(self):
        value, measured = lease_case()
        measured["lease_pr"]["checks"]["at"] = "d" * 40
        self.refused("envelope_merge_evidence_unproven", value, measured)

    def test_the_host_verdict_must_be_an_approval_at_the_head(self):
        value, measured = lease_case()
        measured["lease_pr"]["host_review"]["state"] = "CHANGES_REQUESTED"
        self.refused("envelope_merge_evidence_unproven", value, measured)
        value, measured = lease_case()
        measured["lease_pr"]["host_review"]["at"] = "d" * 40
        self.refused("envelope_merge_evidence_unproven", value, measured)

    def test_the_host_verdict_must_carry_complete_sources(self):
        value, measured = lease_case()
        measured["lease_pr"]["host_review"]["sources_complete"] = False
        self.refused("envelope_merge_evidence_unproven", value, measured)


class MergeLeasePrFactsFailClosedTest(LeaseCase):
    def test_a_missing_lease_pr_block_refuses(self):
        value, measured = lease_case()
        del measured["lease_pr"]
        self.refused("envelope_facts_unproven", value, measured)

    def test_a_repo_other_than_the_measured_one_refuses(self):
        value, measured = lease_case()
        measured["lease_pr"]["repo"] = "mojomast/hyvv"
        self.refused("envelope_lease_shape_invalid", value, measured)

    def test_merge_slice_does_not_read_the_lease_pr_facts(self):
        # the class is additive: nothing else changes for the five existing classes
        value = envelope(action_class="merge_slice", max_uses=2,
                         contracts=envelope()["contracts"])
        decision = self.decide(value, facts())
        self.assertTrue(decision["ok"])


if __name__ == "__main__":
    unittest.main()
