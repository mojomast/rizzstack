#!/usr/bin/env python3
"""Relay one existing review as the reviewer app, disclosing an owner review.

The coordinator mints a reviewer installation token, reads the source review and
the pull request's live head, and posts one ``COMMENT`` review at that head.  A
review whose author is the owner is posted byte for byte, then one blank line,
then the disclosure line the merge lane recognises.  A review by anyone else is
posted unchanged.  A source body that already carries a disclosure-shaped line
is refused before a token is minted.

Usage::

    python3 relay-verdict.py --repo OWNER/REPO --pr N --review-id ID \\
        --app-id APP --installation ID --pem KEY.pem --owner-login LOGIN \\
        --confirm [--expect-body-sha256 HEX]

Exit codes: 0 posted, 2 refused, 4 an API/echo failure after the checks.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import subprocess
import time
import urllib.error
import urllib.request

DEFAULT_API_URL = "https://api.github.com"

DISCLOSURE_TEMPLATE = (
    "Relayed by the coordinator as rizzstack-reviewer[bot] on the "
    "owner's typed yes; original review %s by %s."
)

#: The shape of the disclosure line, independent of the review id and login.
_DISCLOSURE_SHAPE = re.compile(
    r"^Relayed by the coordinator as rizzstack-reviewer\[bot\] on the "
    r"owner's typed yes; original review [0-9]+ by .+\.\r?$",
    re.MULTILINE,
)


def _b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _jwt(app_id, key):
    """Sign a ten-minute RS256 app JWT with ``openssl`` and the given key path."""
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    claims = _b64url(
        json.dumps({"iat": now - 60, "exp": now + 540, "iss": str(app_id)}, separators=(",", ":")).encode("utf-8")
    )
    signing = (header + "." + claims).encode("ascii")
    result = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", key],
        input=signing,
        capture_output=True,
        check=True,
    )
    return header + "." + claims + "." + _b64url(result.stdout)


def _call(url, method = "GET", body = None, token: str | None = None):
    """One GitHub REST call, returning ``(status, decoded_json_or_empty_dict)``."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "rizzstack-relay-verdict",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, method=method, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as error:
        try:
            payload = json.loads(error.read())
        except Exception:
            payload = {}
        return error.code, payload if isinstance(payload, dict) else {}


def _api_url(path, api=DEFAULT_API_URL):
    return "%s%s" % (api.rstrip("/"), path)


def _review_url(repo, pr, review_id, api=DEFAULT_API_URL):
    return _api_url("/repos/%s/pulls/%s/reviews/%s" % (repo, pr, review_id), api)


def _pull_url(repo, pr, api=DEFAULT_API_URL):
    return _api_url("/repos/%s/pulls/%s" % (repo, pr), api)


def _reviews_url(repo, pr, api=DEFAULT_API_URL):
    return _api_url("/repos/%s/pulls/%s/reviews" % (repo, pr), api)


def _access_tokens_url(installation, api=DEFAULT_API_URL):
    return _api_url("/app/installations/%s/access_tokens" % installation, api)


def _revoke_url(api=DEFAULT_API_URL):
    return _api_url("/installation/token", api)


def _first_line(body):
    return body.split("\n", 1)[0]


def _has_disclosure(body):
    return bool(_DISCLOSURE_SHAPE.search(body))


def relayed_body(body, author, owner, review_id):
    """Return the body to post, disclosing when ``author`` is ``owner``.

    GitHub logins are case-insensitive, so the comparison is too; the line
    itself names ``owner`` exactly as supplied.  A body by anyone else is
    returned unchanged.
    """
    if author.lower() != owner.lower():
        return body
    line = DISCLOSURE_TEMPLATE % (review_id, owner)
    return body + "\n\n" + line


def _parser():
    parser = argparse.ArgumentParser(description="Relay one review as the reviewer app.")
    parser.add_argument("--repo", required=True, help="OWNER/REPO")
    parser.add_argument("--pr", required=True, type=int)
    parser.add_argument("--review-id", required=True, type=int)
    parser.add_argument("--app-id", required=True)
    parser.add_argument("--installation", required=True)
    parser.add_argument("--pem", required=True)
    parser.add_argument("--owner-login", required=True)
    parser.add_argument("--expect-body-sha256")
    parser.add_argument("--confirm", action="store_true")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    if not args.confirm:
        return 2

    api = DEFAULT_API_URL
    app_jwt = _jwt(args.app_id, args.pem)

    status, review = _call(_review_url(args.repo, args.pr, args.review_id, api), "GET", None, app_jwt)
    if status != 200 or not isinstance(review, dict):
        return 4
    body = review.get("body")
    if not isinstance(body, str):
        return 2
    user = review.get("user")
    author = str(user.get("login") or "") if isinstance(user, dict) else ""
    commit = str(review.get("commit_id") or "")

    status, pull = _call(_pull_url(args.repo, args.pr, api), "GET", None, app_jwt)
    if status != 200 or not isinstance(pull, dict):
        return 4
    head_payload = pull.get("head")
    head = str(head_payload.get("sha") or "") if isinstance(head_payload, dict) else ""

    if not head or commit.lower() != head.lower():
        return 2
    if head.lower() not in _first_line(body).lower():
        return 2
    if args.expect_body_sha256:
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        if digest.lower() != args.expect_body_sha256.strip().lower():
            return 2
    if _has_disclosure(body):
        return 2

    disclosed = relayed_body(body, author, args.owner_login, args.review_id)

    status, minted = _call(_access_tokens_url(args.installation, api), "POST", {}, app_jwt)
    if status not in (200, 201) or not isinstance(minted, dict):
        return 4
    access = minted["token"]
    if not isinstance(access, str) or not access:
        return 4

    try:
        post_body = {"commit_id": head, "event": "COMMENT", "body": disclosed}
        status, posted = _call(_reviews_url(args.repo, args.pr, api), "POST", post_body, access)
        if status not in (200, 201) or not isinstance(posted, dict):
            return 4
        if posted.get("body") != disclosed:
            return 4
        return 0
    finally:
        _call(_revoke_url(api), "DELETE", None, access)


if __name__ == "__main__":
    raise SystemExit(main())
