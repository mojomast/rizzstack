"""W3: owner-comment contract approvals and the disclosed owner relay in the gate.

RED tests for the contract ``owner-comment-approvals``.

An approved frozen contract must carry an owner comment on the lease pull
request that carried it: the comment's trimmed body is exactly
``approved: <contract id> <64-hex contract sha256>``, lowercase, authored by
``mojomast``, fetched by the recorded comment id from the recorded pull request.
The recorded pull request must itself have been merged, and its merge commit must
be equal to or an ancestor of the base revision the gate resolves the contract
from, so an unmerged proposal can never satisfy the approval.  The merge result
must also show the contract introduced: the merge commit's change against its
first parent must list ``.rizzstack/contracts/<64-hex>.json`` as added, because a
pull request can list a file as added when the file was already on the target
branch before the merge.  A contract that carries neither approval field keeps
the legacy prose path, so every contract already on the base branch stays
runnable.

The gate's review predicate must also accept the owner-form approval that the
coordinator relayed as ``rizzstack-reviewer[bot]`` only when the body is the
owner's review byte for byte, a blank line, and exactly one disclosure line
naming that owner review at the same head.  This carries the merge-lane rule
(W1b) into the base gate in the same vendored change.

r7 (2026-12-07, after the host review of the r6 slice on rizzstack#118) moves
the owner-comment check out of the job that runs pull-request code. The
``lease-tamper`` job in gitleaks.yml checks out the pull request's merge tree and
hands the job token to that tree's own gate script, so it must not gain
``issues: read``; on the ``pull_request`` event it defers the owner-comment check
to the base-pinned ``gate-authority`` workflow, which runs the base branch's
script. Deferral reads no API and still requires the contract to be committed
on base. r7 also pins two merge-evidence defects the host found: a malformed
first parent next to a valid second one, and merge-commit files on a later page
(followed only on the API host, at most MAX_PAGES pages, every page naming the
same commit). The pull-request files listing follows next links only on the API
host as well. r7c: "the API host" means the API base URL's exact origin (scheme,
host and port, no user info), checked before the token is sent on any hop, and
approval lookups never follow an HTTP redirect. r7d: a next link must also name
the same endpoint (the same pull request's files, or the same merge commit),
checked before it is fetched.

r2 (2026-12-07) replaces the workflow permission check: it reads each job's parsed
permissions mapping, so a comment can no longer stand in for a grant, and the
gate-authority workflow must grant exactly contents, issues and pull-requests read.

Run: python3 -m unittest tests.test_owner_approvals  (pytest also works)
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE_SCRIPT = ROOT / ".github" / "scripts" / "lease_tamper.py"
LANE_SCRIPT = ROOT / "scripts" / "merge_lane_v5.py"
GATE_AUTHORITY = ROOT / ".github" / "workflows" / "gate-authority.yml"
GITLEAKS = ROOT / ".github" / "workflows" / "gitleaks.yml"

HEAD = "1a1d032f98691fb4121d5b9673b36562c77a5627"
BASE = "316087f7da8ea01a206b4c6417c2a1599e84b35c"
OWNER = "mojomast"
REVIEWER = "rizzstack-reviewer[bot]"
CONTRACT_ID = "owner-comment-approvals"
RELAY_LINE = (
    "Relayed by the coordinator as rizzstack-reviewer[bot] on the owner's "
    "typed yes; original review 6125733648 by mojomast."
)
OWNER_BODY = "APPROVE (independent review \u2014 owner, human) at " + HEAD
CANONICAL_BODY = (
    "APPROVE (independent review \u2014 rizzstack-reviewer, model family openai) at " + HEAD
)
COMMENT_ID = 6125733648
LEASE_PR = 90
MERGE_SHA = "c" * 40
MERGE_PARENT = "d" * 40


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GATE = _load(GATE_SCRIPT, "lease_tamper_owner_approvals_under_test")


def _contract_hash(document):
    return GATE._contract_sha256(document)


def _document(approval_pr=LEASE_PR, approval_comment_id=COMMENT_ID, **review_extra):
    document = {
        "contract_version": "acdd/1",
        "id": CONTRACT_ID,
        "source_rev": "0" * 40,
        "scope": {
            "assigned_files": [".github/scripts/lease_tamper.py"],
            "test_files": ["tests/test_owner_approvals.py"],
            "prohibited": ["policy/**"],
            "read_only": ["tests/test_lease_tamper.py"],
        },
    }
    body = "approved: %s %s" % (CONTRACT_ID, _contract_hash(document))
    review = {
        "status": "frozen",
        "approved_at": "2026-12-01T00:00:00Z",
        "approved_by": "Kyle (owner) typed: " + body,
    }
    if approval_pr is not None:
        review["approval_pr"] = approval_pr
    if approval_comment_id is not None:
        review["approval_comment_id"] = approval_comment_id
    review.update(review_extra)
    document["review"] = review
    return document


def _comment(document, login=OWNER, body=None, issue=LEASE_PR, comment_id=COMMENT_ID):
    return {
        "id": comment_id,
        "user": {"login": login},
        "body": body if body is not None else "approved: %s %s" % (document["id"], _contract_hash(document)),
        "issue_url": "https://api.github.com/repos/mojomast/rizzstack/issues/%d" % issue,
        "created_at": "2026-12-01T00:00:00Z",
    }


class FakeApi:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def __call__(self, url, token):
        self.calls.append((url, token))
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload, ""


def _verify(document, api, token="test-token", revision=BASE):
    return GATE.verify_owner_approval(
        "mojomast/rizzstack", document, revision=revision, token=token, http=api
    )


class RoutedApi:
    """Answer each call from a route table keyed by the URL's path suffix."""

    def __init__(self, *routes):
        self.routes = list(routes)
        self.calls = []

    def __call__(self, url, token):
        self.calls.append((url, token))
        path = url.split("?", 1)[0]
        for suffix, payload in self.routes:
            if path.endswith(suffix):
                if isinstance(payload, Exception):
                    raise payload
                return payload, ""
        raise AssertionError("unexpected URL: %s" % url)


def _added_contract_file(document):
    return {
        "filename": ".rizzstack/contracts/%s.json" % _contract_hash(document),
        "status": "added",
    }


def _routed_api(document, *, pull_request=True, files=None, comment=None,
                merged=True, merge_sha=MERGE_SHA, ancestry="behind", compare_revision=BASE,
                merge_files=None, merge_commit=None):
    if files is None:
        files = [_added_contract_file(document)]
    if merge_files is None:
        merge_files = [_added_contract_file(document)]
    if merge_commit is None:
        merge_commit = {
            "sha": MERGE_SHA,
            "parents": [{"sha": MERGE_PARENT}],
            "files": merge_files,
        }
    issue = {"number": LEASE_PR, "title": "lease"}
    if pull_request:
        issue["pull_request"] = {
            "url": "https://api.github.com/repos/mojomast/rizzstack/pulls/%d" % LEASE_PR
        }
    pull = {
        "number": LEASE_PR,
        "merged": merged,
        "merge_commit_sha": merge_sha,
    }
    routes = [
        ("/repos/mojomast/rizzstack/issues/comments/%d" % COMMENT_ID,
         _comment(document) if comment is None else comment),
        ("/repos/mojomast/rizzstack/issues/%d" % LEASE_PR, issue),
        ("/repos/mojomast/rizzstack/pulls/%d/files" % LEASE_PR, files),
        ("/repos/mojomast/rizzstack/pulls/%d" % LEASE_PR, pull),
    ]
    if isinstance(merge_sha, str):
        routes.append((
            "/repos/mojomast/rizzstack/commits/%s" % MERGE_SHA,
            merge_commit,
        ))
    if isinstance(merge_sha, str) and isinstance(compare_revision, str):
        routes.append((
            "/repos/mojomast/rizzstack/compare/%s...%s" % (compare_revision, merge_sha),
            {"status": ancestry},
        ))
    return RoutedApi(*routes)


class OwnerCommentApprovalTest(unittest.TestCase):
    def test_a_matching_owner_comment_is_accepted(self):
        document = _document()
        api = _routed_api(document)
        comment = _verify(document, api)
        self.assertIsInstance(comment, dict)
        self.assertEqual(comment["id"], COMMENT_ID)
        urls = [call[0] for call in api.calls]
        paths = [url.split("?", 1)[0] for url in urls]
        self.assertEqual(len(paths), 6, urls)
        self.assertIn(
            "https://api.github.com/repos/mojomast/rizzstack/issues/comments/%d" % COMMENT_ID,
            paths)
        self.assertIn(
            "https://api.github.com/repos/mojomast/rizzstack/issues/%d" % LEASE_PR,
            paths)
        self.assertIn(
            "https://api.github.com/repos/mojomast/rizzstack/pulls/%d" % LEASE_PR,
            paths)
        self.assertTrue(any(
            path.endswith("/repos/mojomast/rizzstack/pulls/%d/files" % LEASE_PR)
            for path in paths))
        self.assertTrue(any(
            path.endswith("/repos/mojomast/rizzstack/compare/%s...%s" % (BASE, MERGE_SHA))
            for path in paths))
        self.assertIn(
            "https://api.github.com/repos/mojomast/rizzstack/commits/%s" % MERGE_SHA,
            paths)
        files_url = [url for url in urls
                     if url.split("?", 1)[0].endswith("/files")][0]
        self.assertIn("per_page=100", files_url)

    def test_the_comment_body_is_trimmed_before_comparison(self):
        document = _document()
        body = " \n " + "approved: %s %s" % (document["id"], _contract_hash(document)) + "\n\n "
        api = _routed_api(document, comment=_comment(document, body=body))
        self.assertIsInstance(_verify(document, api), dict)

    def test_a_different_body_is_refused(self):
        document = _document()
        for body in (
            "approved: %s %s" % (document["id"], "f" * 64),
            "approved: %s %s" % ("some-other-contract", _contract_hash(document)),
            "APPROVED: %s %s" % (document["id"], _contract_hash(document)),
            "approved: %s %s please merge" % (document["id"], _contract_hash(document)),
            "approved %s %s" % (document["id"], _contract_hash(document)),
        ):
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, FakeApi(_comment(document, body=body)))
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", body)

    def test_a_non_owner_author_is_refused(self):
        document = _document()
        for login in (REVIEWER, "rizzstack-coordinator[bot]", "", None):
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, FakeApi(_comment(document, login=login)))
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", login)

    def test_a_comment_on_another_pull_request_is_refused(self):
        document = _document()
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, FakeApi(_comment(document, issue=LEASE_PR + 1)))
        self.assertEqual(caught.exception.reason, "contract_approval_mismatch")

    def test_a_matching_comment_on_a_plain_issue_is_refused(self):
        document = _document()
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, _routed_api(document, pull_request=False))
        self.assertEqual(caught.exception.reason, "contract_approval_mismatch")

    def test_a_matching_comment_on_a_pr_that_did_not_add_the_contract_is_refused(self):
        document = _document()
        sha = _contract_hash(document)
        for files in (
            [],
            [{"filename": ".rizzstack/contracts/%s.json" % ("f" * 64), "status": "added"}],
            [{"filename": ".rizzstack/contracts/%s.json" % sha, "status": "modified"}],
            [{"filename": ".rizzstack/contracts/%s.json" % sha, "status": "removed"}],
            [{"filename": "docs/%s.json" % sha, "status": "added"}],
        ):
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, _routed_api(document, files=files))
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", files)

    def test_approved_by_must_quote_the_comment_verbatim(self):
        document = _document()
        document["review"]["approved_by"] = "Kyle (owner) typed: yes, ship it"
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, FakeApi(_comment(document)))
        self.assertEqual(caught.exception.reason, "contract_approval_mismatch")

    def test_approved_by_must_use_the_literal_owner_prefix(self):
        document = _document()
        body = "approved: %s %s" % (document["id"], _contract_hash(document))
        document["review"]["approved_by"] = "Kyle (owner) typed 2026-12-01: " + body
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, FakeApi(_comment(document)))
        self.assertEqual(caught.exception.reason, "contract_approval_mismatch")

    def test_one_field_without_the_other_is_refused(self):
        for kwargs in ({"approval_pr": None}, {"approval_comment_id": None}):
            document = _document(**kwargs)
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, FakeApi(_comment(document)))
            self.assertEqual(caught.exception.reason, "contract_approval_missing", kwargs)

    def test_a_contract_without_the_fields_keeps_the_legacy_path(self):
        document = _document(approval_pr=None, approval_comment_id=None)
        api = FakeApi(AssertionError("no API call may be made for a legacy contract"))
        self.assertIsNone(_verify(document, api))
        self.assertEqual(api.calls, [])

    def test_a_missing_token_refuses_before_any_call(self):
        document = _document()
        api = FakeApi(_comment(document))
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, api, token="")
        self.assertEqual(caught.exception.reason, "contract_approval_unreadable")
        self.assertEqual(api.calls, [])

    def test_a_transport_failure_refuses(self):
        document = _document()
        for exc in (OSError("boom"), ValueError("bad json")):
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, FakeApi(exc))
            self.assertEqual(caught.exception.reason, "contract_approval_unreadable")

    def test_a_non_object_response_refuses(self):
        document = _document()
        for payload in ([], "nope", 7, None):
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, FakeApi(payload))
            self.assertEqual(caught.exception.reason, "contract_approval_unreadable", payload)

    def test_a_malformed_comment_id_refuses_without_raising(self):
        document = _document()
        for value in ("\u00b2", "9" * 5000, "-5", "12 3", "", None, 1.5, True):
            document["review"]["approval_comment_id"] = value
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, FakeApi(_comment(document)))
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", repr(value))

    def test_an_unmerged_approval_pr_is_refused(self):
        document = _document()
        for merged in (False, None):
            api = _routed_api(document, merged=merged)
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", merged)
            self.assertFalse(
                [call[0] for call in api.calls if "/compare/" in call[0]],
                "an unmerged pull request must refuse before any ancestry query")

    def test_a_merge_commit_not_on_the_base_revision_is_refused(self):
        document = _document()
        for ancestry in ("ahead", "diverged", "unknown", None):
            api = _routed_api(document, ancestry=ancestry)
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", repr(ancestry))
        for ancestry in ("behind", "identical"):
            self.assertIsInstance(
                _verify(document, _routed_api(document, ancestry=ancestry)), dict, ancestry)

    def test_a_malformed_merge_commit_sha_refuses_without_raising(self):
        document = _document()
        for value in ("F" * 40, "c" * 39, "c" * 41, "c" * 64, "", None, 7):
            api = _routed_api(document, merge_sha=value)
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", repr(value))
            self.assertFalse(
                [call[0] for call in api.calls if "/compare/" in call[0]],
                "a malformed merge sha must refuse before any ancestry query")

    def test_a_strict_contract_without_a_base_revision_is_refused(self):
        document = _document()
        api = FakeApi(AssertionError("no API call may be made without a base revision"))
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, api, revision=None)
        self.assertEqual(caught.exception.reason, "contract_approval_mismatch")
        self.assertEqual(api.calls, [])

    def test_a_malformed_approval_pr_refuses_without_raising(self):
        document = _document()
        for value in ("\u00b2", "9" * 21, "9" * 5000, "-5", "12 3", "", None, 1.5, True, 0, "0", "090"):
            document["review"]["approval_pr"] = value
            api = FakeApi(AssertionError("no API call may be made for a malformed approval_pr"))
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", repr(value))
            self.assertEqual(api.calls, [])
        document["review"]["approval_pr"] = "90"
        self.assertIsInstance(_verify(document, _routed_api(document)), dict)

    def test_the_merge_commit_must_add_the_contract_to_its_first_parent(self):
        document = _document()
        api = _routed_api(document)
        self.assertIsInstance(_verify(document, api), dict)
        paths = [call[0].split("?", 1)[0] for call in api.calls]
        self.assertIn(
            "https://api.github.com/repos/mojomast/rizzstack/commits/%s" % MERGE_SHA,
            paths,
            "the gate must read the merge result, not only the pull request file list")

    def test_an_unreadable_merge_commit_refuses_without_raising(self):
        document = _document()
        for merge_commit in (
            {"sha": MERGE_SHA, "parents": [{"sha": MERGE_PARENT}]},
            {"sha": MERGE_SHA, "files": [_added_contract_file(document)]},
            {"sha": MERGE_SHA, "parents": [], "files": []},
            {"sha": MERGE_SHA, "parents": "nope", "files": []},
            {"sha": MERGE_SHA, "parents": [{"sha": "not-a-sha"}], "files": []},
            {"sha": "f" * 40, "parents": [{"sha": MERGE_PARENT}],
             "files": [_added_contract_file(document)]},
            [],
        ):
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, _routed_api(document, merge_commit=merge_commit))
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch",
                             repr(merge_commit))

    def test_a_merge_that_did_not_introduce_the_contract_is_refused(self):
        document = _document()
        sha = _contract_hash(document)
        for merge_files in (
            [],
            [{"filename": ".rizzstack/contracts/%s.json" % sha, "status": "modified"}],
            [{"filename": ".rizzstack/contracts/%s.json" % sha, "status": "removed"}],
            [{"filename": "docs/%s.json" % sha, "status": "added"}],
            [{"filename": ".rizzstack/contracts/%s.json" % ("f" * 64), "status": "added"}],
        ):
            api = _routed_api(document, merge_files=merge_files)
            with self.assertRaises(GATE.GateError) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_mismatch", merge_files)
            self.assertTrue(
                [call[0] for call in api.calls if "/commits/" in call[0]],
                "the merge result must be consulted before refusing")


class ApprovedContractWiringTest(unittest.TestCase):
    """The gate itself must call the check: a helper only tests call proves nothing."""

    def _repo_with(self, document):
        directory = tempfile.mkdtemp(prefix="w3-owner-")
        subprocess.run(["git", "init", "-q", directory], check=True)
        for key, value in (("user.email", "test@example.invalid"), ("user.name", "test")):
            subprocess.run(["git", "-C", directory, "config", key, value], check=True)
        sha = _contract_hash(document)
        path = os.path.join(directory, ".rizzstack", "contracts", sha + ".json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(document, handle)
        subprocess.run(["git", "-C", directory, "add", "."], check=True)
        subprocess.run(["git", "-C", directory, "commit", "-q", "-m", "contract"], check=True)
        commit = subprocess.check_output(["git", "-C", directory, "rev-parse", "HEAD"]).decode().strip()
        return directory, commit, sha

    def _lease(self, document, sha):
        return {
            "id": document["id"],
            "contract_sha256": sha,
            "source_rev": document["source_rev"],
            "scope": {
                key: document["scope"][key]
                for key in ("assigned_files", "test_files", "prohibited", "read_only")
            },
        }

    def test_approved_contract_runs_the_owner_comment_check(self):
        document = _document()
        directory, commit, sha = self._repo_with(document)
        lease = self._lease(document, sha)
        with self.assertRaises(GATE.GateError) as caught:
            GATE.approved_contract(
                directory, commit, lease, token="test-token", http=FakeApi(_comment(document, login="someone-else"))
            )
        self.assertEqual(caught.exception.reason, "contract_approval_mismatch")
        accepted = GATE.approved_contract(
            directory, commit, lease, token="test-token",
            http=_routed_api(document, compare_revision=commit)
        )
        self.assertIsInstance(accepted, tuple)
        self.assertEqual(accepted[0]["id"], CONTRACT_ID)

    def test_approved_contract_without_a_token_refuses_for_a_strict_contract(self):
        document = _document()
        directory, commit, sha = self._repo_with(document)
        lease = self._lease(document, sha)
        with self.assertRaises(GATE.GateError) as caught:
            GATE.approved_contract(directory, commit, lease)
        self.assertEqual(caught.exception.reason, "contract_approval_unreadable")


def _review(login, body, commit=HEAD, review_id=None):
    review = {"state": "COMMENTED", "body": body, "commit_id": commit,
              "submitted_at": "2026-12-01T00:00:00Z"}
    if login is not None:
        review["user"] = {"login": login}
    if review_id is not None:
        review["id"] = review_id
    return review


def _owner_review(**kwargs):
    return _review(OWNER, OWNER_BODY, review_id=COMMENT_ID, **kwargs)


def _relay(*extra_lines, body=None):
    if body is None:
        body = OWNER_BODY + "\n\n" + RELAY_LINE + ("".join("\n" + line for line in extra_lines))
    return _review(REVIEWER, body)


def _accepted(reviews):
    review, _match, _refusal = GATE.independent_review(None, reviews, BASE, HEAD)
    return review


class RelayedOwnerApprovalTest(unittest.TestCase):
    def test_a_disclosed_relay_is_accepted_and_an_undisclosed_one_is_refused(self):
        self.assertIsNotNone(_accepted([_owner_review(), _relay()]))
        self.assertIsNone(_accepted([_owner_review(), _review(REVIEWER, OWNER_BODY, review_id=99)]))

    def test_two_disclosure_lines_are_refused(self):
        self.assertIsNone(_accepted([_owner_review(), _relay(RELAY_LINE)]))

    def test_a_disclosure_naming_another_commit_is_refused(self):
        other = _owner_review(commit="b" * 40)
        self.assertIsNone(_accepted([other, _relay()]))

    def test_a_disclosure_naming_a_non_owner_review_is_refused(self):
        candidate = _review(REVIEWER, OWNER_BODY, review_id=COMMENT_ID)
        self.assertIsNone(_accepted([candidate, _relay()]))

    def test_a_relay_body_edited_above_the_disclosure_is_refused(self):
        edited = OWNER_BODY + " (edited)\n\n" + RELAY_LINE
        self.assertIsNone(_accepted([_owner_review(), _relay(body=edited)]))

    def test_the_bot_canonical_form_still_counts(self):
        self.assertIsNotNone(_accepted([_review(REVIEWER, CANONICAL_BODY)]))


class SharedPolicyAndWorkflowTest(unittest.TestCase):
    def test_the_shared_policy_block_is_byte_identical(self):
        pin = (ROOT / "tests" / "fixtures" / "shared_policy.sha256").read_text().strip()
        for path in (GATE_SCRIPT, LANE_SCRIPT):
            text = path.read_text(encoding="utf-8")
            begin = text.index("# --- BEGIN SHARED GATE POLICY")
            end_marker = "# --- END SHARED GATE POLICY -------------------------------------------------"
            end = text.index(end_marker) + len(end_marker)
            block = text[begin:end].encode("utf-8")
            self.assertEqual(hashlib.sha256(block).hexdigest(), pin, path.name)

    # r2: the permission checks read the parsed permissions mapping of each job.
    # The r1 check took the text up to the first indented child, so a comment on
    # the job's label line satisfied it whether or not the grant existed.
    def test_the_gate_authority_workflow_grants_exactly_the_three_reads(self):
        perms = workflow_permissions(GATE_AUTHORITY.read_text(encoding="utf-8"), ())
        self.assertEqual(perms, {"contents": "read", "issues": "read", "pull-requests": "read"})

    def test_the_pr_tree_lease_tamper_job_grants_no_issues_read(self):
        # The job runs the pull request's own code with the job token: its grants
        # stay exactly what main gives it, and the owner-comment read lives only in
        # the base-pinned gate-authority workflow.
        perms = workflow_permissions(GITLEAKS.read_text(encoding="utf-8"), ("jobs", "lease-tamper"))
        self.assertEqual(perms, {"contents": "read", "pull-requests": "read", "checks": "read"})

    def test_a_comment_cannot_stand_in_for_a_grant(self):
        text = (
            "jobs:\n"
            "  lease-tamper: # issues: read\n"
            "    name: lease-tamper\n"
            "    # issues: read\n"
            "    permissions:\n"
            "      contents: read # issues: read\n"
            "      # issues: read\n"
            "    steps:\n"
            "      - run: echo 'issues: read'\n"
        )
        self.assertEqual(workflow_permissions(text, ("jobs", "lease-tamper")), {"contents": "read"})
        self.assertEqual(workflow_permissions("on: push\n", ()), {})


def _strip_comment(line):
    stripped = line.lstrip()
    if stripped.startswith("#"):
        return ""
    cut = line.find(" #")
    return line if cut == -1 else line[:cut]


def _child_block(lines, key, indent):
    """The lines nested under ``key:`` written at exactly ``indent`` spaces, comments removed."""
    out, inside = [], False
    for raw in lines:
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        depth = len(line) - len(line.lstrip(" "))
        if inside:
            if depth <= indent:
                break
            out.append(line)
        elif depth == indent and line.strip() == key + ":":
            inside = True
    return out


def workflow_permissions(text, path):
    """The ``permissions`` mapping at ``path`` (top level when empty), from the parsed block.

    Two-space indentation, as the repository's workflows use. Comments never count.
    """
    lines, indent = text.splitlines(), 0
    for key in path:
        lines = _child_block(lines, key, indent)
        indent += 2
    perms = {}
    for line in _child_block(lines, "permissions", indent):
        if len(line) - len(line.lstrip(" ")) != indent + 2:
            continue
        name, sep, value = line.strip().partition(":")
        if sep:
            perms[name.strip()] = value.strip()
    return perms


class DeferredOwnerApprovalTest(unittest.TestCase):
    """r7: the pull-request-tree job defers the owner-comment check to gate-authority."""

    def test_only_the_pull_request_event_defers(self):
        self.assertTrue(GATE.owner_approval_deferred({"GITHUB_EVENT_NAME": "pull_request"}))
        for event in ("pull_request_target", "pull_request_review", "merge_group", "push", "", "PULL_REQUEST"):
            self.assertFalse(GATE.owner_approval_deferred({"GITHUB_EVENT_NAME": event}), event)
        self.assertFalse(GATE.owner_approval_deferred({}))

    def test_a_deferred_check_reads_no_api_and_accepts_the_contract_on_base(self):
        wiring = ApprovedContractWiringTest()
        document = _document()
        directory, commit, sha = wiring._repo_with(document)
        api = RoutedApi()
        accepted = GATE.approved_contract(
            directory, commit, wiring._lease(document, sha), defer_owner_approval=True, http=api
        )
        self.assertEqual(accepted[0]["id"], CONTRACT_ID)
        self.assertEqual(api.calls, [])

    def test_a_deferred_check_still_requires_the_contract_on_base(self):
        wiring = ApprovedContractWiringTest()
        document = _document()
        directory, commit, sha = wiring._repo_with(document)
        lease = wiring._lease(document, "e" * 64)
        with self.assertRaises(GATE.GateError) as caught:
            GATE.approved_contract(directory, commit, lease, defer_owner_approval=True, http=RoutedApi())
        self.assertEqual(caught.exception.reason, "lease_contract_not_approved")

    def test_resolve_contract_defers_only_on_the_pull_request_event(self):
        wiring = ApprovedContractWiringTest()
        document = _document()
        directory, commit, sha = wiring._repo_with(document)
        lease_path = os.path.join(directory, ".rizzstack", "leases", "fixture.json")
        os.makedirs(os.path.dirname(lease_path), exist_ok=True)
        with open(lease_path, "w", encoding="utf-8") as handle:
            json.dump(wiring._lease(document, sha), handle)
        subprocess.run(["git", "-C", directory, "add", "."], check=True)
        subprocess.run(["git", "-C", directory, "commit", "-q", "-m", "lease"], check=True)
        base = subprocess.check_output(["git", "-C", directory, "rev-parse", "HEAD"]).decode().strip()
        target = GATE.Target(base, base, [], "", number=12, branch="feat/fixture")
        seen = []
        real = GATE.approved_contract

        def spy(*args, **kwargs):
            seen.append(kwargs)
            return real(*args, **{**kwargs, "defer_owner_approval": True})

        GATE.approved_contract = spy
        try:
            for event, expected in (("pull_request", True), ("pull_request_target", False)):
                environ = {"GITHUB_EVENT_NAME": event, "GITHUB_TOKEN": "test-token",
                           "GITHUB_REPOSITORY": "mojomast/rizzstack"}
                GATE.resolve_contract(directory, target, ".rizzstack/leases/fixture.json",
                                      environ=environ, http=RoutedApi())
                self.assertEqual(seen[-1].get("defer_owner_approval", False), expected, event)
                # the authoritative (non-deferred) call must carry the token and repository
                self.assertEqual(seen[-1].get("token"), "test-token", event)
                self.assertEqual(seen[-1].get("repo_name"), "mojomast/rizzstack", event)
        finally:
            GATE.approved_contract = real


class MergeEvidenceTest(unittest.TestCase):
    """r7: the merge-result evidence the host found under-checked."""

    def test_a_malformed_first_parent_is_refused_even_with_a_valid_second(self):
        document = _document()
        merge_commit = {
            "sha": MERGE_SHA,
            "parents": [{"sha": "not-a-sha"}, {"sha": MERGE_PARENT}],
            "files": [_added_contract_file(document)],
        }
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, _routed_api(document, merge_commit=merge_commit))
        self.assertEqual(caught.exception.reason, "contract_approval_mismatch")

    def _paged(self, document, pages, later_sha=None):
        """A routed API whose merge-commit lookup answers *pages* in order: (files, next_url)."""
        base = _routed_api(document)
        merge_path = "/repos/mojomast/rizzstack/commits/%s" % MERGE_SHA
        state = {"page": 0}

        class Paged(RoutedApi):
            def __call__(self, url, token):
                if url.split("?", 1)[0].endswith(merge_path):
                    self.calls.append((url, token))
                    index = state["page"]
                    state["page"] += 1
                    files, next_url = pages[min(index, len(pages) - 1)]
                    sha = MERGE_SHA if index == 0 or later_sha is None else later_sha
                    payload = {"sha": sha, "parents": [{"sha": MERGE_PARENT}], "files": files}
                    link = '<%s>; rel="next"' % next_url if next_url else ""
                    return payload, link
                return RoutedApi.__call__(self, url, token)

        return Paged(*base.routes)

    def test_merge_commit_files_on_a_later_page_are_read(self):
        document = _document()
        page2 = "https://api.github.com/repos/mojomast/rizzstack/commits/%s?page=2" % MERGE_SHA
        api = self._paged(document, [([{"filename": "README.md", "status": "modified"}], page2),
                                     ([_added_contract_file(document)], None)])
        comment = _verify(document, api)
        self.assertEqual(comment["id"], COMMENT_ID)
        self.assertIn(page2, [call[0] for call in api.calls])

    def test_a_merge_commit_listing_that_does_not_end_is_unreadable(self):
        document = _document()
        again = "https://api.github.com/repos/mojomast/rizzstack/commits/%s?page=2" % MERGE_SHA
        api = self._paged(document, [([{"filename": "README.md", "status": "modified"}], again)])
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, api)
        self.assertEqual(caught.exception.reason, "contract_approval_unreadable")
        merge_calls = [c for c in api.calls if "/commits/%s" % MERGE_SHA in c[0]]
        self.assertLessEqual(len(merge_calls), GATE.MAX_PAGES)

    def test_a_next_page_on_another_host_is_unreadable_and_never_fetched(self):
        document = _document()
        foreign = "https://evil.example.invalid/repos/mojomast/rizzstack/commits/%s?page=2" % MERGE_SHA
        api = self._paged(document, [([{"filename": "README.md", "status": "modified"}], foreign)])
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, api)
        self.assertEqual(caught.exception.reason, "contract_approval_unreadable")
        self.assertNotIn(foreign, [call[0] for call in api.calls])

    def test_a_merge_file_page_for_another_commit_is_refused(self):
        document = _document()
        page2 = "https://api.github.com/repos/mojomast/rizzstack/commits/%s?page=2" % MERGE_SHA
        api = self._paged(document, [([{"filename": "README.md", "status": "modified"}], page2),
                                     ([_added_contract_file(document)], None)], later_sha="e" * 40)
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, api)
        self.assertEqual(caught.exception.reason, "contract_approval_unreadable")

    def test_a_pr_files_next_page_on_another_host_is_unreadable_and_never_fetched(self):
        document = _document()
        foreign = "https://evil.example.invalid/repos/mojomast/rizzstack/pulls/%d/files?page=2" % LEASE_PR
        base = _routed_api(document)
        files_path = "/repos/mojomast/rizzstack/pulls/%d/files" % LEASE_PR

        class ForeignFiles(RoutedApi):
            def __call__(self, url, token):
                if url.split("?", 1)[0].endswith(files_path):
                    self.calls.append((url, token))
                    return [{"filename": "README.md", "status": "modified"}], '<%s>; rel="next"' % foreign
                return RoutedApi.__call__(self, url, token)

        api = ForeignFiles(*base.routes)
        with self.assertRaises(GATE.GateError) as caught:
            _verify(document, api)
        self.assertEqual(caught.exception.reason, "contract_approval_unreadable")
        self.assertNotIn(foreign, [call[0] for call in api.calls])


#: Next links that share a prefix-looking spelling with the API host but are not its origin.
LOOKALIKE_ORIGINS = (
    "http://api.github.com",
    "https://api.github.com:8443",
    "https://api.github.com.evil.example",
    "https://api.github.com@evil.example",
    "https://user@api.github.com",
    "HTTPS://evil.example",
)


class TrustedOriginTest(unittest.TestCase):
    """r7c: the token only ever goes to the API base URL's exact origin, and never across a redirect."""

    def test_merge_file_next_links_off_the_exact_origin_are_never_fetched(self):
        document = _document()
        for origin in LOOKALIKE_ORIGINS:
            url = "%s/repos/mojomast/rizzstack/commits/%s?page=2" % (origin, MERGE_SHA)
            api = MergeEvidenceTest()._paged(document, [([{"filename": "README.md", "status": "modified"}], url)])
            with self.assertRaises(GATE.GateError, msg=origin) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_unreadable", origin)
            self.assertNotIn(url, [call[0] for call in api.calls], origin)

    def test_pr_file_next_links_off_the_exact_origin_are_never_fetched(self):
        document = _document()
        files_path = "/repos/mojomast/rizzstack/pulls/%d/files" % LEASE_PR
        for origin in LOOKALIKE_ORIGINS:
            url = "%s/repos/mojomast/rizzstack/pulls/%d/files?page=2" % (origin, LEASE_PR)
            base = _routed_api(document)

            class Files(RoutedApi):
                def __call__(self, called, token, _url=url):
                    if called.split("?", 1)[0].endswith(files_path) and called != _url:
                        self.calls.append((called, token))
                        return [{"filename": "README.md", "status": "modified"}], '<%s>; rel="next"' % _url
                    return RoutedApi.__call__(self, called, token)

            api = Files(*base.routes)
            with self.assertRaises(GATE.GateError, msg=origin) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_unreadable", origin)
            self.assertNotIn(url, [call[0] for call in api.calls], origin)

    def test_the_approval_client_refuses_every_redirect(self):
        import email.message
        import urllib.error
        import urllib.request

        handler = GATE._NoRedirect()
        request = urllib.request.Request("https://api.github.com/repos/mojomast/rizzstack/issues/comments/1",
                                         headers={"Authorization": "Bearer test-token"})
        for target in ("https://evil.example/x", "https://api.github.com/repos/mojomast/rizzstack/issues/comments/2"):
            with self.assertRaises(urllib.error.HTTPError, msg=target):
                handler.redirect_request(request, None, 302, "Found", email.message.Message(), target)

    def test_approval_lookups_without_a_client_use_the_no_redirect_client(self):
        document = _document()
        seen = []

        def fake(url, token):
            seen.append(url)
            raise GATE.GateError("stop here")

        real = GATE._approval_http
        GATE._approval_http = fake
        try:
            with self.assertRaises(GATE.GateError):
                GATE.verify_owner_approval("mojomast/rizzstack", document, revision=BASE, token="test-token")
        finally:
            GATE._approval_http = real
        self.assertTrue(seen, "the default approval client was not used")
        self.assertTrue(seen[0].startswith("https://api.github.com/"), seen)


class SameEndpointTest(unittest.TestCase):
    """r7d: a same-origin next link must still name the same pull request or the same commit."""

    def test_a_pr_files_next_link_for_another_pull_request_is_never_fetched(self):
        document = _document()
        files_path = "/repos/mojomast/rizzstack/pulls/%d/files" % LEASE_PR
        for other in ("https://api.github.com/repos/mojomast/rizzstack/pulls/%d/files?page=2" % (LEASE_PR + 1),
                      "https://api.github.com/repos/mojomast/other/pulls/%d/files?page=2" % LEASE_PR,
                      "https://api.github.com/repos/mojomast/rizzstack/commits/%s?page=2" % MERGE_SHA):
            base = _routed_api(document)

            class Files(RoutedApi):
                def __call__(self, called, token, _url=other):
                    if called.split("?", 1)[0].endswith(files_path) and called != _url:
                        self.calls.append((called, token))
                        return [{"filename": "README.md", "status": "modified"}], '<%s>; rel="next"' % _url
                    return RoutedApi.__call__(self, called, token)

            api = Files(*base.routes)
            with self.assertRaises(GATE.GateError, msg=other) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_unreadable", other)
            self.assertNotIn(other, [call[0] for call in api.calls], other)

    def test_a_merge_files_next_link_for_another_commit_is_never_fetched(self):
        document = _document()
        for other in ("https://api.github.com/repos/mojomast/rizzstack/commits/%s?page=2" % ("e" * 40),
                      "https://api.github.com/repos/mojomast/other/commits/%s?page=2" % MERGE_SHA,
                      "https://api.github.com/repos/mojomast/rizzstack/pulls/%d/files?page=2" % LEASE_PR):
            api = MergeEvidenceTest()._paged(document, [([{"filename": "README.md", "status": "modified"}], other)])
            with self.assertRaises(GATE.GateError, msg=other) as caught:
                _verify(document, api)
            self.assertEqual(caught.exception.reason, "contract_approval_unreadable", other)
            self.assertNotIn(other, [call[0] for call in api.calls], other)

