"""RED (relay-verdict r3; card t_7a18f3d6): a relayed owner review carries its disclosure line.

The coordinator relays a verdict as rizzstack-reviewer[bot] with
``skills/codex-outside-review/scripts/relay-verdict.py``. Until now that script lived
only on the Hermes host and posted the source review body unchanged, so an owner
review relayed through it carried no disclosure, which is the shape the merge lane's
relay-disclosure rule (``scripts/merge_lane_v5.py``) exists to refuse.

The owner chose (2026-12-07) to land the relay with the disclosure line. When the
source review's author is the owner (``--owner-login``, now required), the posted body
is the source body byte for byte, one blank line, then exactly the line the merge lane
recognises; the script checks the body GitHub returns equals that. A review by anyone
else is relayed unchanged. A source body that already carries a disclosure-shaped
line, from anyone, is refused before any credential is minted: relaying it could not
keep the body byte for byte and still end with exactly one disclosure. Every existing
refusal (no --confirm, head moved, body digest mismatch, first line not naming the
head) still holds, and the minted credential is always revoked.

r3 changes only the test style: the repository's required job collects ``tests/`` with
``python3 -m unittest discover`` and no pytest installed, so this module uses the
standard library alone. The assertions are r2's.

The script is loaded by path and every network and signing call is stubbed: no test
reaches GitHub or runs openssl. At the RED the script does not exist in the repo, so
every test fails (a test failure, not an import or setup error).
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "codex-outside-review" / "scripts" / "relay-verdict.py"
LANE = ROOT / "scripts" / "merge_lane_v5.py"
HEAD = "c" * 40
REVIEW_ID = 6216532377
OWNER = "mojomast"
SOURCE_BODY = f"APPROVE (independent review) at {HEAD}\n\nBlocking:\nnone\n"
LINE = ("Relayed by the coordinator as rizzstack-reviewer[bot] on the owner's typed yes; "
        f"original review {REVIEW_ID} by {OWNER}.")
REVOKE = ("DELETE", "https://api.github.com/installation/token")


class FakeGitHub:
    """Answers the five calls the relay makes; records every call and posted body."""

    def __init__(self, *, author: str = OWNER, commit: str = HEAD, head: str = HEAD,
                 echo=None, post_status: int = 200, body: str = SOURCE_BODY) -> None:
        self.author, self.commit, self.head, self.body = author, commit, head, body
        self.echo, self.post_status = echo, post_status
        self.calls: list[tuple[str, str]] = []
        self.posted: list[str] = []

    def __call__(self, url, method="GET", body=None, cred=None):
        self.calls.append((method, url))
        if method == "GET" and url.endswith(f"/reviews/{REVIEW_ID}"):
            return 200, {"id": REVIEW_ID, "user": {"login": self.author}, "state": "COMMENTED",
                         "commit_id": self.commit, "body": self.body}
        if method == "GET" and "/pulls/" in url:
            return 200, {"head": {"sha": self.head}}
        if method == "POST" and url.endswith("/access_tokens"):
            return 201, {"token": "stub-credential", "expires_at": "later", "permissions": {}}
        if method == "POST" and url.endswith("/reviews"):
            self.posted.append(body["body"])
            returned = self.echo(body["body"]) if self.echo else body["body"]
            return self.post_status, {"id": 1, "state": "COMMENTED",
                                      "user": {"login": "rizzstack-reviewer[bot]"},
                                      "commit_id": body["commit_id"], "body": returned}
        if method == "DELETE" and url.endswith("/installation/token"):
            return 204, {}
        raise AssertionError(f"unexpected call {method} {url}")

    def minted(self) -> bool:
        return any(url.endswith("/access_tokens") for _method, url in self.calls)


class RelayVerdictTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pem = Path(tmp.name) / "reviewer.pem"
        self.pem.write_text("not a real key; signing is stubbed\n", encoding="utf-8")

    def load(self, name: str, path: Path):
        if not path.is_file():
            self.fail(f"{path.relative_to(ROOT)} does not exist yet (RED)")
        spec = importlib.util.spec_from_file_location(name, path)
        self.assertTrue(spec and spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def run_relay(self, fake, *extra, owner=OWNER, confirm=True, out=None):
        relay = self.load("relay_verdict_under_test", SCRIPT)
        relay._call = fake
        relay._jwt = lambda app_id, key: "stub-jwt"
        argv = ["--repo", "mojomast/bundlebees", "--pr", "388", "--review-id", str(REVIEW_ID),
                "--app-id", "1", "--installation", "2", "--pem", str(self.pem), *extra]
        if owner is not None:
            argv += ["--owner-login", owner]
        if confirm:
            argv.append("--confirm")
        with contextlib.redirect_stdout(out if out is not None else io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            return relay.main(argv)

    # -------------------------------------------------------------- AC-001

    def test_an_owner_review_is_relayed_with_exactly_one_disclosure_line(self):
        fake = FakeGitHub()
        self.assertEqual(self.run_relay(fake), 0)
        self.assertEqual(fake.posted, [SOURCE_BODY + "\n\n" + LINE])

    def test_the_disclosure_line_is_the_one_the_merge_lane_recognises(self):
        fake = FakeGitHub()
        self.run_relay(fake)
        self.assertEqual(len(fake.posted), 1)
        lane = self.load("merge_lane_for_relay_test", LANE)
        self.assertEqual(lane._RELAY_DISCLOSURE.findall(fake.posted[0]), [str(REVIEW_ID)])

    def test_the_owner_login_is_matched_without_regard_to_case(self):
        # GitHub logins are case-insensitive: when in doubt, disclose.
        fake = FakeGitHub(author="MojoMast")
        self.assertEqual(self.run_relay(fake), 0)
        # the line names --owner-login, as the lane expects
        self.assertEqual(fake.posted, [SOURCE_BODY + "\n\n" + LINE])

    # -------------------------------------------------------------- AC-002

    def test_a_review_by_anyone_else_is_relayed_unchanged(self):
        fake = FakeGitHub(author="rizzstack-reviewer[bot]")
        self.assertEqual(self.run_relay(fake), 0)
        self.assertEqual(fake.posted, [SOURCE_BODY])

    def test_a_returned_body_that_differs_from_the_disclosed_body_fails(self):
        fake = FakeGitHub(echo=lambda sent: sent.rstrip("."))
        self.assertEqual(self.run_relay(fake), 4)
        self.assertIn(REVOKE, fake.calls)

    def test_the_owner_login_is_required(self):
        fake = FakeGitHub()
        with self.assertRaises(SystemExit) as stopped:
            self.run_relay(fake, owner=None)
        self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(fake.calls, [])

    # -------------------------------------------------------------- AC-003

    def refuses_existing_disclosure(self, author: str, existing: str) -> None:
        fake = FakeGitHub(author=author, body=SOURCE_BODY + "\n\n" + existing)
        self.assertEqual(self.run_relay(fake), 2)
        self.assertFalse(fake.minted())
        self.assertEqual(fake.posted, [])

    # One test per case rather than subTest: pytest reports a subTest parent as
    # passed when only its subtests fail, which would hide a RED failure.
    def test_an_owner_source_with_the_same_disclosure_is_refused(self):
        self.refuses_existing_disclosure(OWNER, LINE)

    def test_an_owner_source_with_another_reviews_disclosure_is_refused(self):
        self.refuses_existing_disclosure(OWNER, LINE.replace(str(REVIEW_ID), "1"))

    def test_an_owner_source_with_another_logins_disclosure_is_refused(self):
        self.refuses_existing_disclosure(OWNER, LINE.replace(OWNER, "someone-else"))

    def test_another_authors_source_with_the_same_disclosure_is_refused(self):
        self.refuses_existing_disclosure("rizzstack-reviewer[bot]", LINE)

    def test_another_authors_source_with_another_reviews_disclosure_is_refused(self):
        self.refuses_existing_disclosure("rizzstack-reviewer[bot]", LINE.replace(str(REVIEW_ID), "1"))

    def test_another_authors_source_with_another_logins_disclosure_is_refused(self):
        self.refuses_existing_disclosure("rizzstack-reviewer[bot]", LINE.replace(OWNER, "someone-else"))

    # -------------------------------------------------------------- AC-004

    def test_without_confirm_nothing_is_called(self):
        fake = FakeGitHub()
        self.assertEqual(self.run_relay(fake, confirm=False), 2)
        self.assertEqual(fake.calls, [])

    def test_a_review_at_a_moved_head_is_refused_before_any_credential(self):
        fake = FakeGitHub(commit="d" * 40)
        self.assertEqual(self.run_relay(fake), 2)
        self.assertFalse(fake.minted())
        self.assertEqual(fake.posted, [])

    def test_a_body_digest_mismatch_is_refused(self):
        fake = FakeGitHub()
        self.assertEqual(self.run_relay(fake, "--expect-body-sha256", "0" * 64), 2)
        self.assertEqual(fake.posted, [])

    def test_the_credential_is_revoked_even_when_the_post_fails(self):
        fake = FakeGitHub(post_status=422)
        self.assertEqual(self.run_relay(fake), 4)
        self.assertEqual(fake.calls[-1], REVOKE)

    def test_no_credential_value_is_printed(self):
        out = io.StringIO()
        self.run_relay(FakeGitHub(), out=out)
        self.assertNotIn("stub-credential", out.getvalue())


if __name__ == "__main__":
    unittest.main()
