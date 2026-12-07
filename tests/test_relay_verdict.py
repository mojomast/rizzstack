"""RED (relay-verdict; card t_7a18f3d6): a relayed owner review carries its disclosure line.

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
line, from anyone, is refused before any token is minted: relaying it could not keep
the body byte for byte and still end with exactly one disclosure. Every existing refusal (no --confirm, head moved, body
digest mismatch, first line not naming the head) still holds, and the minted token is
always revoked.

The script is loaded by path and every network and signing call is stubbed: no test
reaches GitHub or runs openssl. At the RED the script does not exist in the repo, so
every test fails.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "codex-outside-review" / "scripts" / "relay-verdict.py"
LANE = ROOT / "scripts" / "merge_lane_v5.py"
HEAD = "c" * 40
REVIEW_ID = 6216532377
OWNER = "mojomast"
SOURCE_BODY = f"APPROVE (independent review) at {HEAD}\n\nBlocking:\nnone\n"
LINE = ("Relayed by the coordinator as rizzstack-reviewer[bot] on the owner's typed yes; "
        f"original review {REVIEW_ID} by {OWNER}.")


def load(name: str, path: Path):
    if not path.is_file():
        pytest.fail(f"{path.relative_to(ROOT)} does not exist yet (RED)")
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeGitHub:
    """Answers the five calls the relay makes; records every call and posted body."""

    def __init__(self, *, author: str = OWNER, commit: str = HEAD, head: str = HEAD,
                 echo=None, post_status: int = 200, body: str = SOURCE_BODY) -> None:
        self.author, self.commit, self.head, self.body = author, commit, head, body
        self.echo, self.post_status = echo, post_status
        self.calls: list[tuple[str, str]] = []
        self.posted: list[str] = []

    def __call__(self, url, method="GET", body=None, token=None):
        self.calls.append((method, url))
        if method == "GET" and url.endswith(f"/reviews/{REVIEW_ID}"):
            return 200, {"id": REVIEW_ID, "user": {"login": self.author}, "state": "COMMENTED",
                         "commit_id": self.commit, "body": self.body}
        if method == "GET" and "/pulls/" in url:
            return 200, {"head": {"sha": self.head}}
        if method == "POST" and url.endswith("/access_tokens"):
            return 201, {"token": "stub-token", "expires_at": "later", "permissions": {}}
        if method == "POST" and url.endswith("/reviews"):
            self.posted.append(body["body"])
            returned = self.echo(body["body"]) if self.echo else body["body"]
            return self.post_status, {"id": 1, "state": "COMMENTED", "user": {"login": "rizzstack-reviewer[bot]"},
                                      "commit_id": body["commit_id"], "body": returned}
        if method == "DELETE" and url.endswith("/installation/token"):
            return 204, {}
        raise AssertionError(f"unexpected call {method} {url}")


@pytest.fixture
def pem(tmp_path) -> Path:
    path = tmp_path / "reviewer.pem"
    path.write_text("not a real key; signing is stubbed\n", encoding="utf-8")
    return path


def run(monkeypatch, pem, fake, *extra, owner=OWNER, confirm=True):
    relay = load("relay_verdict_under_test", SCRIPT)
    monkeypatch.setattr(relay, "_call", fake)
    monkeypatch.setattr(relay, "_jwt", lambda app_id, key: "stub-jwt")
    argv = ["--repo", "mojomast/bundlebees", "--pr", "388", "--review-id", str(REVIEW_ID),
            "--app-id", "1", "--installation", "2", "--pem", str(pem), *extra]
    if owner is not None:
        argv += ["--owner-login", owner]
    if confirm:
        argv.append("--confirm")
    return relay.main(argv)


# ------------------------------------------------------------------ AC-001


def test_an_owner_review_is_relayed_with_exactly_one_disclosure_line(monkeypatch, pem):
    fake = FakeGitHub()
    assert run(monkeypatch, pem, fake) == 0
    assert fake.posted == [SOURCE_BODY + "\n\n" + LINE]


def test_the_disclosure_line_is_the_one_the_merge_lane_recognises(monkeypatch, pem):
    fake = FakeGitHub()
    run(monkeypatch, pem, fake)
    lane = load("merge_lane_for_relay_test", LANE)
    matches = lane._RELAY_DISCLOSURE.findall(fake.posted[0])
    assert matches == [str(REVIEW_ID)]


def test_the_owner_login_is_matched_without_regard_to_case(monkeypatch, pem):
    # GitHub logins are case-insensitive: when in doubt, disclose.
    fake = FakeGitHub(author="MojoMast")
    assert run(monkeypatch, pem, fake) == 0
    assert fake.posted == [SOURCE_BODY + "\n\n" + LINE]  # the line names --owner-login, as the lane expects


# ------------------------------------------------------------------ AC-002


def test_a_review_by_anyone_else_is_relayed_unchanged(monkeypatch, pem):
    fake = FakeGitHub(author="rizzstack-reviewer[bot]")
    assert run(monkeypatch, pem, fake) == 0
    assert fake.posted == [SOURCE_BODY]


def test_a_returned_body_that_differs_from_the_disclosed_body_fails(monkeypatch, pem):
    fake = FakeGitHub(echo=lambda sent: sent.rstrip("."))
    assert run(monkeypatch, pem, fake) == 4
    assert ("DELETE", "https://api.github.com/installation/token") in fake.calls


def test_the_owner_login_is_required(monkeypatch, pem):
    with pytest.raises(SystemExit) as stopped:
        run(monkeypatch, pem, FakeGitHub(), owner=None)
    assert stopped.value.code == 2


@pytest.mark.parametrize("author", [OWNER, "rizzstack-reviewer[bot]"], ids=["owner", "other"])
@pytest.mark.parametrize(
    "existing",
    [LINE, LINE.replace(str(REVIEW_ID), "1"), LINE.replace(OWNER, "someone-else")],
    ids=["same-review", "other-review", "other-login"],
)
def test_a_source_that_already_carries_a_disclosure_is_refused(monkeypatch, pem, author, existing):
    fake = FakeGitHub(author=author, body=SOURCE_BODY + "\n\n" + existing)
    assert run(monkeypatch, pem, fake) == 2
    assert not any(url.endswith("/access_tokens") for _method, url in fake.calls)
    assert fake.posted == []


# ------------------------------------------------------------------ AC-003


def test_without_confirm_nothing_is_called(monkeypatch, pem):
    fake = FakeGitHub()
    assert run(monkeypatch, pem, fake, confirm=False) == 2
    assert fake.calls == []


def test_a_review_at_a_moved_head_is_refused_before_any_token(monkeypatch, pem):
    fake = FakeGitHub(commit="d" * 40)
    assert run(monkeypatch, pem, fake) == 2
    assert not any(url.endswith("/access_tokens") for _method, url in fake.calls)
    assert fake.posted == []


def test_a_body_digest_mismatch_is_refused(monkeypatch, pem):
    fake = FakeGitHub()
    assert run(monkeypatch, pem, fake, "--expect-body-sha256", "0" * 64) == 2
    assert fake.posted == []


def test_the_token_is_revoked_even_when_the_post_fails(monkeypatch, pem):
    fake = FakeGitHub(post_status=422)
    assert run(monkeypatch, pem, fake) == 4
    assert fake.calls[-1] == ("DELETE", "https://api.github.com/installation/token")


def test_no_token_value_is_printed(monkeypatch, pem, capsys):
    run(monkeypatch, pem, FakeGitHub())
    assert "stub-token" not in capsys.readouterr().out
