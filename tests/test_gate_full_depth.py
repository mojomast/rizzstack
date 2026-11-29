"""The gate classes a merge-updated slice from full history (rizzstack #58).

gate-authority.yml checks out the base and fetches ``refs/pull/<n>/head`` into
that checkout; lease_tamper.py then lists the pull request's own commits with
``rev-list --no-merges <head> --not <base>`` and diffs from
``merge-base(base, head)``.  With the default ``fetch-depth: 1`` the base is a
shallow graft, so every main commit older than the base tip that the head
reaches through a base merge looks like the pull request's own.  A slice whose
history predates the base tip was therefore classed non-slice (fail closed, but
class=slice was unreachable).

Each case below builds an "origin" with that shape and replays the workflow's
two git steps against it the way actions/checkout does:

* shallow: ``git fetch --depth=1 origin <base>`` (the old default), then the
  head fetch;
* full:    ``git fetch origin +refs/heads/*:refs/remotes/origin/*
  +refs/tags/*:refs/tags/*`` (``fetch-depth: 0``), then the head fetch.

The base copy of the gate script then judges the pull request from the
checkout, as the workflow's third step does.  Nothing from the head is run.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "lease_tamper.py"
WORKFLOW = ROOT / ".github" / "workflows" / "gate-authority.yml"

PR = 58
BRANCH = "feat/preauth-conditions"
ENV = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "gate depth test",
    "GIT_AUTHOR_EMAIL": "gate-depth@example.invalid",
    "GIT_COMMITTER_NAME": "gate depth test",
    "GIT_COMMITTER_EMAIL": "gate-depth@example.invalid",
}


def _git(path, *args):
    env = dict(os.environ)
    env.update(ENV)
    env["HOME"] = str(path)
    proc = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True,
                          env=env, timeout=60)
    if proc.returncode != 0:
        raise AssertionError("git %s failed: %s%s" % (" ".join(args), proc.stdout, proc.stderr))
    return proc.stdout.strip()


def _write(root, relative, text):
    target = Path(root) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _commit(root, message):
    _git(root, "add", "-A")
    _git(root, "-c", "commit.gpgsign=false", "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _contract(source_rev):
    return {
        "contract_version": "acdd/1",
        "id": "preauth-conditions",
        "source_rev": source_rev,
        "scope": {
            "assigned_files": ["src/slice.py"],
            "test_files": ["tests/test_frozen.py"],
            "prohibited": [],
            "read_only": [],
        },
        "review": {"status": "approved", "approved_by": "owner (test fixture)"},
    }


def _contract_sha(document):
    import hashlib

    body = {key: value for key, value in document.items() if key != "review"}
    text = json.dumps(body, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_origin(root):
    """main: history with gate metadata, then the slice's lease; the slice
    branches off, main moves on (more gate metadata, more commits), and the
    slice merges main back in -- the shape of rizzstack #58 at 6582faf3.
    Returns (base, head)."""
    root.mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    _write(root, "src/slice.py", "base\n")
    _write(root, "tests/test_frozen.py", "base\n")
    _write(root, "README.md", "base\n")
    _commit(root, "base")
    # older gate metadata on main, landed before the slice's lease
    _write(root, ".rizzstack/leases/older-slice.json", json.dumps({"id": "older-slice"}) + "\n")
    _write(root, ".rizzstack/contracts/older.json", json.dumps({"id": "older"}) + "\n")
    source_rev = _commit(root, "lease(older-slice): an earlier lease PR")
    document = _contract(source_rev)
    sha = _contract_sha(document)
    _write(root, ".rizzstack/contracts/%s.json" % sha, json.dumps(document, indent=2, sort_keys=True) + "\n")
    lease = {
        "id": "preauth-conditions",
        "lease_version": "rizzstack.lease/1",
        "contract_id": "preauth-conditions",
        "contract_sha256": sha,
        "source_rev": source_rev,
        "branch": BRANCH,
        "slice": "preauth-conditions",
        "scope": {key: list(value) for key, value in document["scope"].items()},
        "review": {"status": "frozen", "approved_by": "coordinator (test fixture)"},
    }
    _write(root, ".rizzstack/leases/preauth-conditions.json", json.dumps(lease, indent=2) + "\n")
    _commit(root, "lease(preauth-conditions): land the contract and lease")
    _git(root, "checkout", "-q", "-b", BRANCH)
    _write(root, "src/slice.py", "implementation\n")
    _commit(root, "feat: implement the slice")
    _git(root, "checkout", "-q", "main")
    # main moves on: another lease PR re-touches gate metadata, plus a docs commit
    _write(root, ".rizzstack/leases/older-slice.json", json.dumps({"id": "older-slice", "retired": True}) + "\n")
    _commit(root, "lease(older-slice): retire the spent lease")
    _write(root, "README.md", "docs\n")
    base = _commit(root, "docs: unrelated main commit (the base tip)")
    _git(root, "checkout", "-q", BRANCH)
    _git(root, "-c", "commit.gpgsign=false", "merge", "-q", "--no-ff", "--no-edit", "main")
    head = _git(root, "rev-parse", "HEAD")
    _git(root, "update-ref", "refs/pull/%d/head" % PR, head)
    _git(root, "checkout", "-q", "main")
    return base, head


def ci_checkout(origin, dest, base, full):
    """Replay the workflow's checkout and head-fetch steps."""
    dest.mkdir(parents=True)
    _git(dest, "init", "-q")
    _git(dest, "remote", "add", "origin", origin.resolve().as_uri())
    if full:  # actions/checkout with fetch-depth: 0
        _git(dest, "fetch", "-q", "--no-tags", "--prune", "origin",
             "+refs/heads/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*")
    else:     # actions/checkout default fetch-depth: 1
        _git(dest, "fetch", "-q", "--no-tags", "--prune", "--depth=1", "origin", base)
    _git(dest, "checkout", "-q", "--detach", base)
    # step 2, verbatim from gate-authority.yml
    _git(dest, "fetch", "-q", "--no-tags", "origin", "refs/pull/%d/head" % PR)
    return _git(dest, "rev-parse", "--is-shallow-repository") == "true"


def judge(repo, base, head):
    env = dict(os.environ)
    for key in ("GITHUB_TOKEN", "GH_TOKEN", "GITHUB_REPOSITORY", "GITHUB_EVENT_PATH", "GITHUB_EVENT_NAME"):
        env.pop(key, None)
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(repo), "--base", base, "--head", head,
         "--branch", BRANCH, "--pull-request", str(PR)],
        capture_output=True, text=True, env=env, timeout=120,
    )


class FullDepthClassificationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="gate-depth-"))
        cls.origin = cls.tmp / "origin"
        cls.base, cls.head = build_origin(cls.origin)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_fixture_has_the_58_shape(self):
        # the head reaches older main commits only through its base merge
        merges = _git(self.origin, "rev-list", "--merges", self.head, "--not", self.base)
        self.assertEqual(len(merges.split()), 1)
        own = _git(self.origin, "rev-list", "--no-merges", self.head, "--not", self.base).split()
        self.assertEqual(len(own), 1, "the slice has exactly one commit of its own")

    def test_shallow_base_checkout_reproduces_the_misclassification(self):
        # Records the defect: with the old depth-1 checkout the same pull
        # request is classed non-slice because older main metadata looks new.
        repo = self.tmp / "shallow"
        self.assertTrue(ci_checkout(self.origin, repo, self.base, full=False))
        proc = judge(repo, self.base, self.head)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, out)
        self.assertIn("NOT A SLICE", out)
        self.assertIn(".rizzstack/leases/older-slice.json", out)
        self.assertIn("lease-tamper: class=non-slice", out)

    def test_full_history_checkout_classes_the_merge_updated_slice_as_a_slice(self):
        repo = self.tmp / "full"
        self.assertFalse(ci_checkout(self.origin, repo, self.base, full=True))
        proc = judge(repo, self.base, self.head)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out)
        self.assertNotIn("NOT A SLICE", out)
        self.assertNotIn(".rizzstack/leases/older-slice.json", out)
        self.assertIn("lease-tamper: OK:", out)
        self.assertIn("lease-tamper: class=slice", out)

    def test_the_live_workflow_checkout_classes_the_merge_updated_slice_as_a_slice(self):
        # Replay with the depth the workflow actually asks for (actions/checkout
        # defaults to 1 when fetch-depth is absent), so reverting the fix fails here.
        text = WORKFLOW.read_text(encoding="utf-8")
        found = re.findall(r"(?m)^ +fetch-depth: *(\S+) *$", text)
        self.assertLessEqual(len(found), 1, found)
        depth = found[0] if found else "1"
        repo = self.tmp / "live"
        shallow = ci_checkout(self.origin, repo, self.base, full=(depth == "0"))
        self.assertFalse(shallow, "gate-authority.yml checks out a shallow base (fetch-depth %s)" % depth)
        proc = judge(repo, self.base, self.head)
        self.assertIn("lease-tamper: class=slice", proc.stdout + proc.stderr)

    def test_full_history_still_refuses_a_slice_that_steps_outside_its_lease(self):
        # Full depth only fixes what the gate can see; it widens nothing.
        origin = self.tmp / "origin-tamper"
        shutil.copytree(self.origin, origin)
        _git(origin, "checkout", "-q", BRANCH)
        _write(origin, "README.md", "tamper\n")
        head = _commit(origin, "step outside the lease")
        _git(origin, "update-ref", "refs/pull/%d/head" % PR, head)
        _git(origin, "checkout", "-q", "main")
        repo = self.tmp / "full-tamper"
        ci_checkout(origin, repo, self.base, full=True)
        proc = judge(repo, self.base, head)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, out)
        self.assertIn("'README.md' is outside the slice lease", out)
        self.assertIn("lease-tamper: class=slice", out)

    def test_full_history_still_classes_a_metadata_change_as_non_slice(self):
        origin = self.tmp / "origin-meta"
        shutil.copytree(self.origin, origin)
        _git(origin, "checkout", "-q", BRANCH)
        _write(origin, ".rizzstack/leases/preauth-conditions.json", "{}\n")
        head = _commit(origin, "grant myself a lease")
        _git(origin, "update-ref", "refs/pull/%d/head" % PR, head)
        _git(origin, "checkout", "-q", "main")
        repo = self.tmp / "full-meta"
        ci_checkout(origin, repo, self.base, full=True)
        proc = judge(repo, self.base, head)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, out)
        self.assertIn("NOT A SLICE", out)
        self.assertIn(".rizzstack/leases/preauth-conditions.json", out)
        self.assertNotIn("older-slice", out.split("NOT A SLICE", 1)[1].split("\n", 1)[0])


if __name__ == "__main__":
    unittest.main()
