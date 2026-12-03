# Incident: `gate-authority` startup_failure — 2026-12-03

**Status:** OPEN — cause proven, remediation identified, owner action pending.
**Repo:** `mojomast/rizzstack` · **Workflow:** `.github/workflows/gate-authority.yml` (`pull_request_target`)
**Cards:** diagnosis `t_356d80ad` · fix `t_d6f05547` (blocked/needs_input) · verification `t_e7213ccd` · settings audit `t_d787e879`

## Timeline (UTC)

| When | What |
|---|---|
| 2026-12-02T21:00:15Z | Last green gate run — [46969556184](https://github.com/mojomast/rizzstack/actions/runs/46969556184) @ `170bb771` |
| 2026-12-02T21:06:25Z | `main` tip `97e0c21` — **no repository change after this** |
| 2026-12-02 | GitHub enforces its default `pull_request_target` event policy (see root cause) |
| 2026-12-03T02:04:02Z | First `startup_failure` — [47016701699](https://github.com/mojomast/rizzstack/actions/runs/47016701699) |
| 2026-12-03T11:50Z | `gitleaks` run 47099746669 **succeeds** at the same head `cda42f55` (5 jobs) — Actions itself is healthy |
| 2026-12-03T11:53:31Z | 18th consecutive `startup_failure` — [47100252522](https://github.com/mojomast/rizzstack/actions/runs/47100252522) |

18/18 blocked runs: `startup_failure`, **0 jobs**, no log archive (`/logs` → 404), rerun → 403.

## Root cause

GitHub's default Actions event policy now **blocks `pull_request_target` in public repositories** (enforced 2026-12-02). `mojomast/rizzstack` is public and `gate-authority.yml` is the only workflow in the repo on that event, so each event is rejected before any job is created. GitHub says so on the run page: *"GitHub restricts `pull_request_target` on public repositories by default. To allow the event trigger, configure an Actions policy."* ([docs](https://docs.github.com/en/actions/reference/security/securely-using_pull_request_target#default-policy-for-pull_request_target))

It is **not** a repository defect: the workflow is byte-identical (blob `4c195fa7`) at `7ebdefb3` (last commit touching it, 2026-11-29), at the last-success head `170bb771`, and at `main` `97e0c21`; `actionlint 1.7.7` reports zero findings on all four workflow files. The only `.github/**` change in the window is a 2-line edit to `scripts/lease_tamper.py`, which cannot affect scheduling.

## Fix (identified, not yet applied)

Create a repository Actions policy scoped to that one path, replacing the now-missing default: rule `restrict_action_events` allowing `pull_request_target`, `enforcement: active`, conditions `workflow_path.include: [".github/workflows/gate-authority.yml"]` (UI: Settings → Actions → Policies). It needs `Administration: write`; **no credential on the Hermes host has it** (coordinator and reviewer apps get 403 on `/actions/policies` and `/actions/permissions`), hence the blocked fix card. Fully reversible: `DELETE /repos/mojomast/rizzstack/actions/policies/{id}`. Payload, revert and post-apply checks: `GATE-AUTHORITY-FIX-HANDOFF.md` on the fix card. Rejected: swapping to `pull_request` — that runs the PR's own copy of the workflow, letting a PR edit its own gate, the authority this base-pinned gate exists to deny.

## Impact and detection gap

- **No observability at all.** 0 jobs ⇒ no steps ⇒ no logs ⇒ no replay. The only signal was downstream.
- **Required context never created.** Ruleset 27975829 "main: baseline" requires `ci-gate`, `gitleaks`, `gate-authority`. On [#99](https://github.com/mojomast/rizzstack/pull/99) (head `cda42f55`) the other five checks are green and `gate-authority` is **absent**, so the PR is `BLOCKED` with nothing red to explain it. The red `rerun base gate` is a symptom (the helper 403s re-running a run that never started), not the required check.
- **#73 is not a control.** It reads `CLEAN`, but its greens date from 2026-12-02T01:30Z — pre-enforcement. It looks healthy only because nothing re-triggered its gate since.
- **`state: active` is not health.** Workflow `owner-held gate` (430578250) lists `active` for a file that no longer exists on `main`.
- **Detection gap:** 18 blocked runs across ~10h produced no alert; the outage surfaced only when a required check failed to appear on a PR.

## Follow-ups

1. **Alert on consecutive `startup_failure` in required gate workflows.** Poll `/actions/workflows/433512219/runs` and page at ≥2 consecutive `startup_failure` — or at any required context missing at a PR head — before a PR stalls. This incident would have paged at 02:04Z.
2. **Make the `review rerun` 403 actionable.** `review-rerun.yml` dies on `gh: This workflow run cannot be retried (HTTP 403)`. Distinguish it from transient errors, print the run URL and an "event blocked by an Actions policy" hint, and never leave a required context silently absent.
3. **Document the settings/permissions `gate-authority` depends on** — a base-pinned `pull_request_target` event policy, and `Administration: write` to change it — next to the workflow, so a settings audit starts from a checklist and the next agent learns in one step that escalation is owner-only.

## What remains unproven

No post-fix run exists, so "the policy restores runs" is untested; `./verify-gate.sh [--trigger]` on the verification card runs the five acceptance checks and refuses to pass until `gate-authority` reaches a real conclusion and #99 clears. The policy object/scope and any visibility-change audit entry need admin and could not be read.
