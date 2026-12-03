# Incident: `gate-authority` startup_failure — 2026-12-03

**Status:** RESOLVED 2026-12-03T22:38Z — the owner created an Actions policy that, **as he reported it**, allows `pull_request_target` for `.github/workflows/gate-authority.yml` only; `gate-authority` then ran green and [#99](https://github.com/mojomast/rizzstack/pull/99) merged on it. The policy object and its effective scope cannot be read without admin, so the scope is the owner's report, not an observation (see *What remains unproven*).
**Repo:** `mojomast/rizzstack` · **Workflow:** `.github/workflows/gate-authority.yml` (`pull_request_target`)
**Cards:** diagnosis `t_356d80ad` · fix `t_d6f05547` (blocked/needs_input) · verification `t_e7213ccd` · settings audit `t_d787e879` — states as of 2026-12-03T12:13Z

## Timeline (UTC)

| When | What |
|---|---|
| 2026-12-02T21:00:15Z | Last green gate run — [46969556184](https://github.com/mojomast/rizzstack/actions/runs/46969556184) @ `170bb771` |
| 2026-12-02T21:06:25Z | `main` tip `97e0c21` — **no repository change in this diagnostic window** |
| 2026-12-02 | GitHub enforces its default `pull_request_target` event policy (see root cause) |
| 2026-12-03T02:04:02Z | First `startup_failure` — [47016701699](https://github.com/mojomast/rizzstack/actions/runs/47016701699) |
| 2026-12-03T11:50Z | `gitleaks` run 47099746669 **succeeds** at the same head `cda42f55` (5 jobs) — Actions itself is healthy |
| 2026-12-03T11:53:31Z | 18th consecutive `startup_failure` — [47100252522](https://github.com/mojomast/rizzstack/actions/runs/47100252522) |
| 2026-12-03T12:13:35Z | 19th consecutive `startup_failure` — [47103525184](https://github.com/mojomast/rizzstack/actions/runs/47103525184) |
| 2026-12-03T22:37Z | Owner creates a repository Actions policy allowing `pull_request_target` for `.github/workflows/gate-authority.yml` only — scope as reported by the owner, not readable without admin |
| 2026-12-03T22:38Z | First green `gate-authority` run after the policy, at `cda42f55`; the stale `rerun base gate` job is re-run and is green too |
| 2026-12-03T22:41Z | [#99](https://github.com/mojomast/rizzstack/pull/99) reads `clean` and merges as `ed7797c3`, squash pinned to `cda42f55` |

19/19 blocked runs (2026-12-03T02:04:02Z → 12:13:35Z): `startup_failure`, **0 jobs**, no log archive (`/logs` → 404), rerun → 403.

## Root cause

GitHub's default Actions event policy now **blocks `pull_request_target` in public repositories** (enforced 2026-12-02). `mojomast/rizzstack` is public and `gate-authority.yml` is the only workflow in the repo on that event, so each event is rejected before any job is created. GitHub says so on the run page: *"GitHub restricts `pull_request_target` on public repositories by default. To allow the event trigger, configure an Actions policy."* ([docs](https://docs.github.com/en/actions/reference/security/securely-using_pull_request_target#default-policy-for-pull_request_target))

It is **not** a repository defect: the workflow is byte-identical (blob `4c195fa7`) at `7ebdefb3` (last commit touching it, 2026-11-29), at the last-success head `170bb771`, and at `main` `97e0c21`; `actionlint 1.7.7` reports zero findings on all four workflow files. The only `.github/**` change in the window is a 2-line edit to `scripts/lease_tamper.py`, which cannot affect scheduling.

## Fix (as proposed; the owner applied it on 2026-12-03 — see Resolved)

**As written, the policy below was a proposal rather than a confirmed API contract.** The run annotation on the blocked runs says the event is restricted by policy; it does not validate this rule name, its syntax, or its effective scope, and the policy object that would replace the missing default could not be read without admin. The owner (acting with `Administration: write`) must confirm the supported rule and the exact workflow scope before creating anything.

Proposed: a repository Actions policy scoped to that one path, replacing the now-missing default: rule `restrict_action_events` allowing `pull_request_target`, `enforcement: active`, conditions `workflow_path.include: [".github/workflows/gate-authority.yml"]` (UI: Settings → Actions → Policies).

What was actually observed, kept separate from the decision: the coordinator and reviewer app identities each receive 403 on `/actions/policies` and `/actions/permissions`. That is a denial record for two tested identities — not an inventory of every credential on the host, and not proof that no one but the owner could make the change. Changing repository settings is the owner's decision, and he is the designated decision-maker here.

Proposed rollback, also unvalidated: `DELETE /repos/mojomast/rizzstack/actions/policies/{id}` would be the way to restore the prior setting. Confirm that endpoint and its scope against the live API before activation rather than relying on it; and note that removing a policy later does not undo anything that ran while it was active. Payload, revert and post-apply checks: `GATE-AUTHORITY-FIX-HANDOFF.md` on the fix card. Rejected: swapping to `pull_request` — that runs the PR's own copy of the workflow, letting a PR edit its own gate, the authority this base-pinned gate exists to deny.

## Resolved

The owner applied a repository Actions policy on 2026-12-03 at about 22:37Z, reported as scoped to `.github/workflows/gate-authority.yml` only. The policy object and its effective scope could not be read without admin (see *What remains unproven*), so the exactness of that scope is the owner's report, not an observation: a green run on this workflow shows the event is allowed for it, not which other workflows the policy permits. The outside reviewer edited the [#99](https://github.com/mojomast/rizzstack/pull/99) body once to trigger a run; `gate-authority` reached a real conclusion and succeeded at `cda42f55` at 22:38Z, the stale `rerun base gate` job was re-run to green, and #99 went `clean` and merged as `ed7797c3` (squash, pinned to `cda42f55`) with the owner's approval line and the host APPROVE at that head.

That is the post-fix evidence the earlier draft said did not exist: a required context that had been absent for 19 consecutive runs now exists, runs, and gates a merge. What is still unproven is the rollback path (no one has removed the policy) and the alerting gap below — the policy restored the event; it did not add the alert.


**The base-ref threat-model inspection is recorded, and it reports clean.** `.github/workflows/gate-authority.yml` and `.github/scripts/lease_tamper.py` were inspected at `ed7797c3`. What matters is that three different inputs cross the boundary, and each is bounded differently:

- **Checkout input — the event's *base* SHA, not the head.** The job checks out `github.event.pull_request.base.sha` with `persist-credentials: false`, so the worktree holds main's tree and no credential, and nothing from the PR head is ever checked out.
- **Shell input — the PR number, through an environment variable.** The one other event value is `github.event.pull_request.number`, passed as `PR_NUMBER` in `env:` and expanded as `"refs/pull/${PR_NUMBER}/head"` in a `git fetch` refspec. It reaches a git command as an argument; it is never interpolated into Python or `eval`ed, and the fetch materialises the head only as git objects.
- **Scanner input — PR-controlled diff content, read as data.** The base's own `lease_tamper.py` runs against those objects, so the code that executes is main's. It reads PR paths and text and decides with string comparisons and regexes; its only `subprocess` calls are `git -C <repo> …` object reads (`_carry_git`, `_run`), and the `exec`/`eval`/`subprocess` patterns near its end (`capability_subprocess`, lines 2072–2079) are the expressions it *scans diffs for*, not calls it makes.

Pinned at `ed7797c3`:

```yaml
permissions:
  contents: read
# …
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          persist-credentials: false
# …
        env:
          PR_NUMBER: ${{ github.event.pull_request.number }}
        run: |
          git fetch --no-tags origin "refs/pull/${PR_NUMBER}/head"
# …
          GH_TOKEN: ${{ github.token }}
        run: |
          python3 .github/scripts/lease_tamper.py
```

Verdict: no PR-head code, expression or environment value reaches a privileged context at that revision. This is a reported inspection — the workflow and script blobs are the ones above, cited by revision, but the run records behind it are not re-derived here.

## Impact and detection gap

- **No job-level observability.** 0 jobs ⇒ no steps ⇒ no logs ⇒ no replay. Run-level metadata did exist (conclusion `startup_failure`, 0-job payload, and the run-page annotation), but no alert watched it; the first human-visible signal was downstream, on a PR.
- **Required context never created.** Ruleset 27975829 "main: baseline" requires `ci-gate`, `gitleaks`, `gate-authority`. On [#99](https://github.com/mojomast/rizzstack/pull/99) at `cda42f55` (12:13Z, during the outage; it has since merged) the other five checks were green and `gate-authority` was **absent**, so the PR was `BLOCKED` with nothing red to explain it. The red `rerun base gate` is a symptom (the helper 403s re-running a run that never started), not the required check.
- **#73 is not a control.** As read at 2026-12-03T12:13Z it is `CLEAN`, but its greens date from 2026-12-02T01:30Z — pre-enforcement. It looked healthy only because nothing had re-triggered its gate since.
- **`state: active` is not health.** Workflow `owner-held gate` (430578250) lists `active` for a file that no longer exists on `main`.
- **Detection gap:** 19 blocked runs across ~10h produced no alert; the outage surfaced only when a required check failed to appear on a PR.

## Follow-ups

1. **Alert on consecutive `startup_failure` in required gate workflows.** Poll `/actions/workflows/433512219/runs` and page at ≥2 consecutive `startup_failure` — or at any required context missing at a PR head — before a PR stalls. Two thresholds are needed because they are two different signals. A terminal `startup_failure` is distinguishable from a queued run by its conclusion, so paging on the second consecutive failure is a deliberate choice to page on recurrence rather than on the first block (the second run was 47029482506 at 03:40:45Z, ~96 min after the first at 02:04:02Z). An absent required context is ambiguous on its own — a PR may simply not have finished registering its checks — so that condition needs a grace period of at least one normal registration interval before it pages.
2. **Make the `review rerun` 403 actionable.** `review-rerun.yml` dies on `gh: This workflow run cannot be retried (HTTP 403)`. Distinguish it from transient errors, print the run URL and an "event blocked by an Actions policy" hint, and never leave a required context silently absent.
3. **Document the settings/permissions `gate-authority` depends on** — a base-pinned `pull_request_target` event policy, and `Administration: write` to change it — next to the workflow, so a settings audit starts from a checklist and the next agent learns in one step that escalation sits with the owner.

## What remains unproven

A post-fix run now exists (22:38Z, `cda42f55`), so "the policy restores runs" is measured rather than assumed; `./verify-gate.sh [--trigger]` on the verification card runs the five acceptance checks and refuses to pass until `gate-authority` reaches a real conclusion and #99 clears. The policy object, the exact rule and scope, and any visibility-change audit entry all need admin and could not be read, so even the deny-vs-allow premise rests on the run annotation rather than on the policy state. The proposed rollback is likewise untested, and a successful removal would not retract the effect of any privileged run that started while the policy was active.
