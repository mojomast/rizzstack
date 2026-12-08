#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

_API = "https://api.github.com"
_LOGIN = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
_REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+")
_SHA = re.compile(r"[0-9a-fA-F]{40}")
_FIRST_LINE = re.compile(r"\bat ([0-9a-fA-F]{40})[ \t]*$")
_DISCLOSURE_SHAPED = re.compile(
    r"^Relayed by the coordinator as rizzstack-reviewer\[bot\] on the "
    r"owner's typed yes; original review \d+ by [^\r\n]+\.\r?$",
    re.MULTILINE,
)


def _valid_login(value):
    return isinstance(value, str) and len(value) <= 39 and _LOGIN.fullmatch(value) is not None


def _valid_author(value):
    if not isinstance(value, str) or not value:
        return False
    base = value[:-5] if value.endswith("[bot]") else value
    return _valid_login(base)


def _valid_repo(value):
    if not isinstance(value, str):
        return False
    parts = value.split("/")
    return (
        len(parts) == 2
        and _valid_login(parts[0])
        and 0 < len(parts[1]) <= 100
        and _REPO_NAME.fullmatch(parts[1]) is not None
        and parts[1] not in (".", "..")
    )


def _number(value):
    if re.fullmatch(r"[1-9][0-9]{0,19}", value or "") is None:
        raise argparse.ArgumentTypeError("must be a positive decimal integer of at most 20 digits")
    return int(value)


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _jwt(app_id, key):
    now = int(time.time())
    header = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    claims = _b64(json.dumps(
        {"iat": now - 60, "exp": now + 540, "iss": str(app_id)}, separators=(",", ":")
    ).encode("utf-8"))
    unsigned = f"{header}.{claims}".encode("ascii")
    signed = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(key)],
        input=unsigned,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return f"{unsigned.decode('ascii')}.{_b64(signed.stdout)}"


def _call(url, method="GET", body=None, cred=None):
    data = None if body is None else json.dumps(body, separators=(",", ":")).encode("utf-8")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "relay-verdict",
    }
    if cred is not None:
        headers.update({"Authorization": "Bearer " + cred})
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
            raw = response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        try:
            raw = exc.read()
        finally:
            exc.close()
    except (urllib.error.URLError, OSError):
        return 0, {}
    if not raw:
        return status, {}
    try:
        return status, json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return status, {}


def _parser():
    parser = argparse.ArgumentParser(prog="relay-verdict.py")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", required=True, type=_number)
    parser.add_argument("--review-id", required=True, type=_number)
    parser.add_argument("--app-id", required=True, type=_number)
    parser.add_argument("--installation", required=True, type=_number)
    parser.add_argument("--pem", required=True)
    parser.add_argument("--owner-login", required=True)
    parser.add_argument("--expect-body-sha256")
    parser.add_argument("--confirm", action="store_true")
    return parser


def _refuse(message):
    print(f"relay-verdict: {message}", file=sys.stderr)
    return 2


def _fail(message):
    print(f"relay-verdict: {message}", file=sys.stderr)
    return 4


def _disclosure(review_id, owner):
    return (
        "Relayed by the coordinator as rizzstack-reviewer[bot] on the owner's typed yes; "
        f"original review {review_id} by {owner}."
    )


def main(argv=None):
    args = _parser().parse_args(argv)
    if not args.confirm:
        return _refuse("--confirm is required")
    if not _valid_repo(args.repo):
        return _refuse("invalid repository")
    if not _valid_login(args.owner_login):
        return _refuse("invalid owner login")
    if args.expect_body_sha256 is not None and re.fullmatch(
            r"[0-9a-fA-F]{64}", args.expect_body_sha256) is None:
        return _refuse("invalid expected body digest")
    if not Path(args.pem).is_file():
        return _refuse("unreadable signing key")

    try:
        app_cred = _jwt(args.app_id, args.pem)
    except (OSError, subprocess.SubprocessError):
        return _fail("could not sign the app assertion")

    # The reads below are unauthenticated on purpose. An App JWT is accepted only by
    # the /app endpoints (GitHub answers 401 "Bad credentials" here), and an
    # installation credential must not exist before validation has passed -- that is
    # the invariant the frozen tests pin. The factory repositories are public, so the
    # repository, review and pull-request reads need no credential; a repository this
    # process cannot read refuses below, before anything is minted.
    repo_url = f"{_API}/repos/{args.repo}"
    status, repository = _call(repo_url)
    if status != 200 or not isinstance(repository, dict):
        return _refuse("repository owner is unreadable")
    full_name = repository.get("full_name")
    if not isinstance(full_name, str) or full_name.casefold() != args.repo.casefold():
        return _refuse("repository identity is inconsistent")
    owner_info = repository.get("owner")
    if not isinstance(owner_info, dict):
        return _refuse("repository owner is unreadable")
    api_owner = owner_info.get("login")
    if not _valid_login(api_owner) or owner_info.get("type") != "User":
        return _refuse("repository owner is not a readable user")
    requested_owner = args.repo.split("/", 1)[0]
    if (not hmac.compare_digest(requested_owner.casefold(), api_owner.casefold())
            or not hmac.compare_digest(args.owner_login.casefold(), api_owner.casefold())):
        return _refuse("owner login does not match the repository owner")

    status, review = _call(f"{repo_url}/pulls/{args.pr}/reviews/{args.review_id}")
    if status != 200 or not isinstance(review, dict) or review.get("id") != args.review_id:
        return _refuse("source review is unreadable")
    user = review.get("user")
    if not isinstance(user, dict) or not _valid_author(user.get("login")):
        return _refuse("source review author is unreadable")
    author = user["login"]
    source_body = review.get("body")
    commit = review.get("commit_id")
    if not isinstance(source_body, str) or not isinstance(commit, str) or _SHA.fullmatch(commit) is None:
        return _refuse("source review is malformed")
    if _DISCLOSURE_SHAPED.search(source_body) is not None:
        return _refuse("source body already carries a disclosure line")
    if args.expect_body_sha256 is not None:
        actual = hashlib.sha256(source_body.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(actual, args.expect_body_sha256.lower()):
            return _refuse("source body digest does not match")
    first_line = source_body.split("\n", 1)[0].rstrip("\r")
    named = _FIRST_LINE.search(first_line)
    if named is None or named.group(1).casefold() != commit.casefold():
        return _refuse("source review first line does not name its commit")

    status, pull = _call(f"{repo_url}/pulls/{args.pr}")
    head_info = pull.get("head") if isinstance(pull, dict) else None
    head = head_info.get("sha") if isinstance(head_info, dict) else None
    if status != 200 or not isinstance(head, str) or _SHA.fullmatch(head) is None:
        return _refuse("live pull request head is unreadable")
    if not hmac.compare_digest(commit.casefold(), head.casefold()):
        return _refuse("source review is not at the live head")

    outgoing = source_body
    if author.casefold() == api_owner.casefold():
        outgoing += "\n\n" + _disclosure(args.review_id, api_owner)

    status, reply = _call(
        f"{_API}/app/installations/{args.installation}/access_tokens",
        method="POST",
        body={},
        cred=app_cred,
    )
    cred = reply.get("token") if isinstance(reply, dict) else None
    if not isinstance(cred, str) or not cred:
        return _fail("could not mint the installation credential")

    outcome = 4
    message = "review post failed"
    try:
        if status != 201:
            message = "could not mint the installation credential"
        else:
            post_status, posted = _call(
                f"{repo_url}/pulls/{args.pr}/reviews",
                method="POST",
                body={"commit_id": head, "event": "COMMENT", "body": outgoing},
                cred=cred,
            )
            if post_status not in (200, 201) or not isinstance(posted, dict):
                message = "review post failed"
            elif posted.get("body") != outgoing:
                message = "returned body differs from the body sent"
            else:
                outcome = 0
                message = ""
    finally:
        revoke_status, _ = _call(f"{_API}/installation/token", method="DELETE", cred=cred)
        if revoke_status != 204:
            outcome = 4
            if not message:
                message = "credential revocation failed"

    if outcome != 0:
        return _fail(message)
    print(f"relayed review {args.review_id} at {head}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
