# rizzstack — audit baseline

Prepared for an independent external audit. **Evidence only**: nothing in this report was fixed, deployed or hidden to prepare it.

| | |
|---|---|
| Prepared by | The outside reviewer (an AI agent holding the outside-reviewer role; it posts on GitHub as the owner account `mojomast`) |
| Evidence window | `2026-12-04T16:12:13Z` → `2026-12-04T16:57:19Z`. No repository `main` moved during collection (start and end heads identical). |
| Status | **Published early at the owner's request (16:57Z).** The host-only evidence asked of the coordinator (rizzstack#90, OR-0100 s1–s9) had **not been provided** when this was published; the coordinator posted nothing after 16:17Z. Every section marked *pending coordinator evidence* is therefore **UNKNOWN** for the auditor's purposes. If the coordinator posts its sections later, they will be added in separate commits, labelled REPORTED. |
| Evidence files | `docs/audit/2026-12-04/evidence/` (collector: `evidence/collect_prs.py`): PR records, metrics, merges, branch lists, CI, sizes and host-review counts (JSON/TXT) |

## How to read the labels

| Label | Meaning |
|---|---|
| **VERIFIED** | Measured by the preparer during the window. The command or API path is named, or the evidence file is cited. |
| **REPORTED** | From a record, a coordinator post or the preparer's own observations earlier in the week. Not re-measured. |
| **INFERRED** | Reasoned from verified facts. The reasoning is stated. |
| **UNKNOWN** | Not available to the preparer. Never written as 0. |
| **NOT IMPLEMENTED** | Designed or documented, but no working implementation was found. |

## Disclosure: who wrote this and what they did this week

The preparer is not neutral. This week it:
- drove the coordinator through the orchestrator channel (rizzstack#90);
- reviewed and merged PRs under the owner's delegations (OR-0014, OR-0099);
- authored contracts (bundlebees#362, workflow#206) and the review-cap policy PR (rizzstack#104);
- wrote the orchestrator playbook PR (rizzstack#103);
- authored the parked codemap refresh (rizzstack#102).

These activities are part of the system under audit, and its mistakes appear in §12. On the owner's instruction, remediation the preparer started on 2026-12-04 (#103, #104 and a planned bundlebees contract) **was paused when evidence collection began**. Already-approved in-flight work continued: P7 bundlebees#363, #362, workflow#206 and rizzstack#101.

---

## Repository heads

Start of evidence collection, `2026-12-04T16:12:13Z` (**VERIFIED**, `gh api repos/mojomast/<r>/commits/main`; `evidence/heads_start.txt`):

| Repo | main SHA | Last commit (UTC) |
|---|---|---|
| rizzstack | `907f894a8a5f89d664c5cb66b79f8ab58f4afc05` | 2026-12-03 23:42 |
| workflow | `428674cbcf162cac4cff69e048950be63b03a9bb` | 2026-12-03 15:46 |
| hyvv | `d32a6c3f6e1ca883d026eeab8afcf3506f6445bb` | 2026-11-30 16:11 |
| bundlebees | `cb8ba67d499d7afad4453a64a6c6af83e1e72aa7` | 2026-12-04 15:56 |
| orbitdesktop | `dc496ada244be3770b82b395c7732ed9eb499768` | 2026-12-02 22:55 |
| orbit-control-plane | `6d62b3c4496d32b6a5f9a1df899a5991bafad093` | 2026-11-30 16:11 |
| uirizz | `f48417d067fb5f85c98b5b70e6c6173ab0d0357c` | 2026-11-30 16:12 |

The end-of-collection heads are at the end of this report.

---

## 1. System inventory

### 1.1 Repositories (VERIFIED unless marked)

Sizes are static counts at the start heads: `evidence/sizes.txt`. Test counts are `def test_` occurrences, not collected ids; parametrization makes the collected counts higher.

| Component | Actual responsibility | Repo / entry points | Python src lines | Tests (static) | Required checks on `main` |
|---|---|---|---|---|---|
| **rizzstack** | Umbrella. Policy (`policy/`), merge lane v5 (`scripts/merge_lane_v5.py`), preauth checker (`scripts/preauth.py`, `preauth_verify.py`), the gate source of truth (`.github/scripts/lease_tamper.py`), code map, orchestrator channel (issue #90) | public, created 2026-11-16 | 10,419 | 732 | `ci-gate`, `gitleaks`, `gate-authority` |
| **workflow** | The ACDD method and protocol: schemas, validators, lints, reference demo, observability records, reasoning-profile and warm-latency tools (PERF-P8/P9) | public, 2026-11-12 | 33,218 | 1,799 | `ci-gate`, `gitleaks`, `slop-lint`, `bee-ci/reference`, `bee-ci/project-state`, `bee-ci/secret-scan` |
| **hyvv** | Worker host: sandboxed bees, `/v1` HTTP API, launcher (`launcher.py`, 4,459 lines) | public, 2026-11-12 | 16,164 | 978 | `ci-gate`, `bee-ci/unit`, `bee-ci/contract`, `bee-ci/release-assets`, `bee-ci/installer-dry-run`, `bee-ci/scan`, `slop-lint` |
| **bundlebees** | The coordinator's Hermes plugin: briefs, leases, contracts, dispatch, verify, integrate, Rails ingest and tick, factory driver, gate watcher, action queue, grants, go-max, review packet | public, 2026-11-11, 66 MB | **94,477** | 3,424 (4,424 collected, REPORTED) | `ci-gate`, `gitleaks`, `slop-lint` |
| **orbitdesktop** | Operator workspace: Hermes sessions, terminals, Observatory, the Hive, collab board | public, 2026-09-19, **273 MB** | 16,647 py + 61,432 JS/TS | 365 py + 1,257 JS cases | `ci-gate`, `gitleaks`, `slop-lint` |
| **orbit-control-plane** | Remote dashboard and intents; the rizzobs observability plugin and collector | public, 2026-10-20 | 3,803 py + 4,604 JS | 92 py + 72 JS | `ci-gate`, `gitleaks`, `slop-lint` |
| **uirizz** | Hermes plugin: A2UI cards in chat, a typed-yes approval gate | public, 2026-11-22 | 8,957 py + 2,631 JS | 288 py + 76 JS | `ci-gate`, `gitleaks`, `slop-lint` |
| **reviewerbee** (review host package) | Independent reviewer: OpenAI-family models (`gpt-6.2-astra`, `gpt-6.2-sol` observed) reached over a forced SSH command | **private**. Exists (VERIFIED: `gh api repos/mojomast/reviewerbee` resolves), contents not readable this session | UNKNOWN | UNKNOWN | UNKNOWN |
| **rizzforge** | — | No repository readable this session. UNKNOWN whether it exists | UNKNOWN | UNKNOWN | — |

### 1.2 Services and runtime components

Deployed SHA, version, parity and state are **pending coordinator evidence (OR-0100 s1)**. From git (VERIFIED):

- **Hermes coordinator.** An agent runtime with the bundlebees plugin. Its version is not in any repo; UNKNOWN.
- **GitHub Apps.** `rizzstack-coordinator[bot]` opened 105 of 963 PRs in 30 days and merged 45 of 89 in 7 days. `rizzstack-reviewer[bot]` posted 98 host reviews on PRs created in the last 7 days. Source: `evidence/prs_30d.json`, `evidence/merges_7d.json`, `evidence/host_reviews_7d.json`.
- **Rails.** A ledger plus ingest/tick (`bundlebees_plugin/rails_*.py`), and a vendored package `rizzstack_rails` in `bundlebees/contrib`, `hyvv/contrib` (3 files only) and `orbitdesktop/contrib`. Shipped systemd unit: `bundlebees/contrib/systemd/bundlebees-rails-ingest.service`.
- **The Hive.** The operator surface in orbitdesktop. `rizzstack/docs/hive-mission-control.md` says **"Release remains HOLD"**, with the software on draft Orbit #48.
- **Memory and knowledge.** `workflow/rizzstack_memory/` (2,273 lines: vault, index, retention) and `bundlebees_plugin/memory_recall.py`. Deployed use is UNKNOWN.
- **Scheduled jobs.** The Hermes 30-minute heartbeat (REPORTED, `bundlebees/docs/heartbeat-lanes.md`), the factory-driver sweep backstop (`bundlebees_plugin/beat.py`, default every 1800 s), and Rails ingest/tick timers. Actual cadence and state: pending s1/s4.

### 1.3 Functionality that exists only on the installation

- **VERIFIED (documented):** `rizzstack/codemap/gaps.md` gap 16 says the fail-closed GitHub CLI wrapper and two patched Hermes files exist only on the Hermes host and are lost on the next agent update.
- **VERIFIED (documented):** workflow#162 says the merge-queue owner (speed-ups B/D/E) "existed only on the box". Its PR has been draft since 2026-11-25.
- **VERIFIED (absence):** test-collection manifests are pinned outside git (gap 19). One was lost, and that blocks the W4 slice (rizzstack#101).
- **Full list:** pending s1.

---

## 2. End-to-end workflow, as it actually runs

The stage map comes from the preparer's direct observation of PERF-P1, P2, P7 and W4 this week (REPORTED), with PR timestamps VERIFIED.

| # | Stage | Who does it | Mechanically enforced? | Manual points / remembered-only state |
|---|---|---|---|---|
| 1 | Planning and specification | Human + agent | No | The owner's chat request. Plans live in chat, issue #90 and cards. |
| 2 | Contract generation | Agent (coordinator or outside reviewer) | Schema validation and canonical-hash recompute (`bundlebees_plugin/contract.py`) | The revision number and which draft is current are remembered: P7 left 19 `draft/` and 18 `red/` branches in bundlebees (VERIFIED, `evidence/branches_bundlebees.txt`). |
| 3 | Acceptance criteria | Agent | AC ids must resolve to collected tests at freeze | — |
| 4 | RED tests | Agent writes; verified mechanically | Tests-only commit whose parent is the declared base (host check L4); collection manifest signed at freeze | The manifest is stored **outside git** (gap 19). One loss blocked W4. |
| 5 | Authorization | **Human** (owner's typed line) or a delegated line from the outside reviewer | Line format checked by text; provenance not mechanically enforced (gap 11) | The owner's line must be relayed verbatim through the outside reviewer. A reconstructed line was correctly rejected by the host on 2026-12-03 (§12). |
| 6 | Lease issuance | Coordinator; lease PR merged by the outside reviewer | `lease-tamper` needs an independent APPROVE at the exact head | Every contract revision needs a new lease PR: W4 took 8 lease PRs (#93–#99 plus #101); P7's lease PR #361 was re-pointed once per revision (at least 3 heads on 2026-12-04 alone, REPORTED). |
| 7 | Worker selection and dispatch | Coordinator (agent), launcher route | Preflight, contract gate (`would_refuse`) | **Provider routing failure:** the P7 dispatch `att_94b352cd…` died on a default route without credits and was re-dispatched by hand (REPORTED, rizzstack#90). |
| 8 | Sandboxed implementation | Bee (agent) in firejail/bwrap | Sandbox | — |
| 9 | Artifact collection | Deterministic | — | — |
| 10 | Verification | Deterministic (`bundlebees verify`) | Scope, frozen-test fingerprints, gitleaks, sandboxed tests | Verify opens a PR on the attempt's branch. Fix rounds were opened on `-rN` branches the lease doesn't name (bundlebees#365, #366), so `lease-tamper` couldn't pass. Caught by the host review and the outside reviewer. |
| 11 | Independent review | Review host (agent), requested by the coordinator; outside reviewer (agent) in parallel | Gate needs APPROVE at head | 16 KiB input cap (rizzstack#102 can't be reviewed, three `OverflowError` refusals). **Host out of disk at 16:17Z** (§12). In 7 days the host gave 46 APPROVE and **52 CHANGES** (VERIFIED, `evidence/host_reviews_7d.json`). |
| 12 | Fix rounds | Coordinator re-dispatches; outside reviewer triages | None caps the rounds | P7: 19 contract revisions (`draft/perf-p7-contract` 2026-12-03 16:08Z → `-r19` 2026-12-04 08:03Z, VERIFIED), then 3 slice rounds, and still open. |
| 13 | Integration and merge | **Outside reviewer or coordinator**. By hand for the outside reviewer's merges (REPORTED); whether the coordinator bot's 45 merges each had a per-PR human or outside-reviewer decision is UNKNOWN (§3) | Required checks plus pinned-sha merge | Merge lane v5 is "in dry run" since 2026-11-27 (VERIFIED, `policy/merge-lane-v5.md`). Of 89 merges in 7 days, 44 were by the owner account and 45 by the coordinator bot (VERIFIED). |
| 14 | Deployment | **Human** (owner's typed yes) | Owner-held check | bundlebees#279 (record the deployed launcher 0.1.19) has been open since 2026-11-24 (VERIFIED). |
| 15 | Post-deploy verification | UNKNOWN | — | hyvv#111 restart fix "unmeasured after deploy" (REPORTED, gap 13 draft). |
| 16 | Notification and closure | Agent | — | Closure of superseded PRs is manual: #365 open, #366 closed by the coordinator. |

### 2.1 Representative tasks (timestamps VERIFIED via `gh api`)

- **Completed: PERF-P1 (rails tick as a no-agent step).**
  - Timeline: RED branch tip 2026-12-03T00:12Z; lease #355 opened 02:00Z and merged 02:16Z; slice #359 opened 05:00Z and merged 08:40Z, by the owner account.
  - About **8.5 h from RED to merge**.
  - PERF-P2 is similar: lease #358 after two superseded lease PRs (#356, #357); slice #360 merged 06:26Z.
- **Multi-round: PERF-P7 (ingest exit-code semantics).**
  - **Contract:** r1 at 2026-12-03T16:06Z, r19 at 2026-12-04T08:03Z. Lease #361 merged 2026-12-04T09:04Z.
  - **Slice:** three rounds.
    - #363 r1 failed slop-lint and drew a host CHANGES.
    - r2 opened as #365 on an unleased branch, with a host CHANGES (missing lease).
    - r3 opened as #366, also unleased; it was moved onto the leased branch as one commit.
    - A lint-baseline PR (#364) needed the owner's line and waited about 5 h.
    - The latest host review at `2e4c5632` is CHANGES again (review 6192461503, REPORTED by the coordinator).
  - **Not merged** at the start of evidence collection. Most contract rounds concerned edge cases in a test-only systemd-unit parser (CR handling, non-ASCII, key case), not the product change (about 140 lines).
- **Blocked: W4 (preauth: merge a lease PR).**
  - Lease PRs #93–#98 were superseded; #99 (r14) merged 2026-12-03T22:41Z.
  - The test-collection manifest was then lost: it is stored outside git.
  - The repair (rizzstack#101) has a one-line pin change; the host refused it pending an "owner-authorized repair path".
  - The owner authorized that path on 2026-12-04 16:10Z (OR-0099). It is now blocked by the review host's disk.
  - The W4 slice hasn't started. W3 (rizzstack#73) is ordered behind it.

The coordinator's stage-by-stage traces from its own records are in [Appendix C · s2](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#appendix-c--coordinator-evidence-reported) (REPORTED).

---

## 3. Autonomy and operational reality

| Question | Answer | Label |
|---|---|---|
| Autonomous merge demonstrated? | Not under merge lane v5, which is in dry run. Merges in the last 7 days were executed by the owner account (44; used by the owner, the outside reviewer and possibly the coordinator, which can't be told apart in the API) or by `rizzstack-coordinator[bot]` (45). Whether the bot's merges needed a per-PR human or outside-reviewer decision is not visible in git. | VERIFIED counts; pending s3 |
| Slice vs lease vs T3 vs outside-reviewer merges | The lease and slice merges the outside reviewer handled this week were executed by it after its own verification (REPORTED, rizzstack#90). Who executed the others under the owner account is not distinguishable in the API. T1 auto-merge without review is designed (`policy/merge-lane-v5.md`) but not live. | REPORTED / NOT IMPLEMENTED (live) |
| Autonomous deploy plus post-deploy verification | No evidence found. Every deploy needs the owner's typed yes by policy. | INFERRED; pending s3 |
| Coordinator restart without losing obligations | Designed: `coordinator_actions.py`, durable delivery intent in `delivery.py`, the reconciliation sweep in `beat.py`. Demonstrated? | pending s3 |
| Worker crash recovery; lost, duplicate or late events | Designed: reconcile, recovery, event_consumer modules. Demonstrated? | pending s3 |
| GitHub, provider or network outages | One observed: the GitHub Actions `pull_request_target` default block (2026-12-02/03) stopped every lease merge until the owner created a repo policy. Recovery was manual. | VERIFIED (`rizzstack/docs/incidents/2026-12-03-gate-authority-startup-failure.md`) |
| False "no work remains" detection | UNKNOWN | pending s3 |
| 72 h unattended | No evidence. Over the preparer's overnight session (2026-12-03/04) progress stopped at every owner-line gate. The outside reviewer and coordinator polled every 20–60 min, and each needed the other's reply. | REPORTED |

**What prevents sustained unattended operation** (INFERRED from the facts above):
1. The merge paths whose decision-maker is known run through a human or the outside reviewer: the outside reviewer's own merges (REPORTED), and merge lane v5, which is documented as a dry run (VERIFIED, policy). For the coordinator bot's 45 merges, who decided each one is UNKNOWN (table above); the coordinator's 226 reported v5 decision rows don't establish it.
2. New contracts need the owner's line.
3. The independent reviewer is a single host with an input cap and finite disk.
4. Provider routing can fail at dispatch.
5. State the gates depend on (manifests, delegations) lives outside git.

---

## 4. Current operational state (snapshot 2026-12-04T16:12Z)

GitHub-visible parts are VERIFIED. Workers, board, budget, cadence and incidents come from the coordinator's s4, measured on the Hermes host at 17:02Z (**REPORTED**; it is reproduced in [Appendix C · s4](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#appendix-c--coordinator-evidence-reported)).

**Open PRs by purpose:**
- **In flight:**
  - bundlebees#363 (P7 slice; host CHANGES, fix round authorized in OR-0101);
  - bundlebees#362 (verify-three-way-apply lease; re-frozen with the owner's line; awaiting host review);
  - workflow#206 (P8-diagnostics lease; same state);
  - rizzstack#101 (W4 manifest re-pin; delegated, awaiting host review).
- **Parked by host limits:** rizzstack#102 (codemap refresh; 3,082,505-byte diff against a 16 KiB cap).
- **Owner decisions:**
  - rizzstack#104 (review-round cap, `policy/**`);
  - bundlebees#279 (launcher pin; deploy record, open since 2026-11-24);
  - workflow#157 (P2 soak Arm B: needs a design choice, conflicts with main).
- **Stale drafts or handoffs, no owner since 2026-11-25:**
  - workflow#160 (CI-run metrics);
  - workflow#161 (SQLite metrics store);
  - workflow#162 (merge-queue owner; seven slop-lint complexity findings).
- **Unclear:**
  - workflow#200 (G1 r5 gate-vendor lease: merged in hyvv, orbit-control-plane and uirizz on 2026-11-30, open in workflow, 5 commits behind);
  - bundlebees#328 (verified 2026-11-27; host CHANGES "fails the frozen lease");
  - rizzstack#73 (W3, behind W4).
- **Superseded:** bundlebees#365, rizzstack#103 (paused, see Disclosure).

**Branches (VERIFIED, `evidence/branches_*.txt`):**

| Repo | Total | `draft/` | `red/` | `lease/` |
|---|---|---|---|---|
| rizzstack | 99 | 6 | 53 | 14 |
| workflow | 174 | 7 | 15 | 2 |
| hyvv | 64 | 0 | 18 | 0 |
| bundlebees | 145 | 24 | 76 | 4 |
| orbitdesktop | 117 | 0 | 11 | 3 |
| orbit-control-plane | 18 | 0 | 6 | 0 |
| uirizz | 31 | 0 | 4 | 0 |

Branch deletion needs the owner's line, so superseded revision branches accumulate.

**Budget:** the coordinator reported go-key monthly use at 20.0% at 16:17Z (REPORTED). The limits and the stop threshold it states (80%) are pending s4.

**Instruction channel:** rizzstack#90. The last outside-reviewer post in the window is OR-0101. The coordinator's cursor is pending s4.

---

## 5. Performance and economics

### 5.1 PRs (VERIFIED, `evidence/pr_metrics.json`)

Time-to-merge is measured from PR creation, so it excludes the work before a PR exists.

| Window | Opened | Merged | Closed unmerged | Open→merge p50 / p90 / p99 (h) | n |
|---|---|---|---|---|---|
| 24 h | 11 | 4 | 1 | 13.5 / 16.3 / 16.6 | 4 |
| 7 d | 133 | 89 | 41 | 1.0 / 12.0 / 48.0 | 89 |
| 30 d (≈ all history; first PR 2026-11-11) | 963 | 827 | 120 | 0.4 / 6.2 / 23.1 | 827 |

**Merges per day (VERIFIED):** 30–122 per day from 2026-11-13 to 2026-11-27, then **12–15** on 11-28…11-30, **7–12** on 12-01…12-03, and **2** on 12-04 by 16:12Z.

The drop coincides with merge lane v5, the risk tiers and lease-gated ACDD, which landed around 2026-11-27 (INFERRED from timing; correlation, not proven cause). In the last 7 days, rizzstack produced 63 of 133 PRs, most of them gate, lease and preauth governance work (VERIFIED titles).

**Revision churn (VERIFIED):**
- Lease PRs per contract id: `preauth-merge-lease-pr` 8, `merge-lane-gate-authority-compare` 7, `merge-lane-gate-authority` 5, `orbit-watched-repos-status` 5, `perf-p2-ops-repo` 3.
- RED branches per contract: `perf-p7` 18, `w1d-gate-authority-compare` 7, `w1c-gate-authority` 6, `w4-merge-lease-pr` 6.

**Review:** the host review verdicts on PRs created in the last 7 days were 46 APPROVE and 52 CHANGES (VERIFIED). Reviews posted from the owner account in the same set were 89 APPROVE and 21 CHANGES; these include the outside reviewer's own.

### 5.2 Workers, tokens, cost, waits

Attempts by outcome, worker, verify and review time, time waiting on authorization and dependencies, coordinator execution time, idle time, tokens, spend and cost per task: see Appendix C · s5 (REPORTED). None of these can be measured from git.

### 5.3 Largest sources of waste observed by the preparer

These are REPORTED from this week's work. Ranked by INFERRED impact; counts VERIFIED where cited.

1. **Contract revision loops on test-helper edge cases.** P7 had 19 revisions in about 16 h, and the RED branches above show the same pattern elsewhere.
2. **One lease PR per contract revision.** Each needs a host review: W4 took 8 lease PRs.
3. **Waiting on owner lines for low-risk repeat actions.** Lint baselines for frozen tests (#353, #364), a manifest re-pin (#101), and lease and slice merges before OR-0099.
4. **Fix rounds on unleased branches** (#365, #366): a wasted dispatch, verify and review each.
5. **Reviews at heads that were about to change.** On #365 the review was requested before the base merge.
6. **Message crossing between coordinator and outside reviewer.** Polling every 20–60 min led to duplicate work (OR-0090/OR-0091 crossed with the r3 dispatch).
7. **Large PRs the host can't review**, the codemap refresh among them.
8. **Failed dispatch on an unfunded provider route** (P7 r1).
9. **Manual triage of the reviewer's CHANGES**, with each finding re-verified by the outside reviewer.
10. **The polling loop itself:** every coordinator tick re-reads long channel history. Token cost is UNKNOWN (pending s5).

---

## 6. Coordinator performance items (from the coordinator audit)

VERIFIED from git, at the start heads. Deployed, enabled, tested-in-production and measured columns are **pending s6**.

| Item | Package | Contract | Implementation PR | Merged | Notes |
|---|---|---|---|---|---|
| Deterministic Rails execution (tick) | PERF-P1 | `perf-p1-rails-tick` 310cdc03 | bundlebees#359 | yes, 2026-12-03 | **Not deployed:** no unit or timer on the host (REPORTED, s1) |
| Typed ops primitives | PERF-P2 | `perf-p2-ops-repo` 3f835ce0 | bundlebees#360 | yes, 2026-12-03 | |
| Ingest completeness (exit 4, page cap) | PERF-P7 | `perf-p7-ingest-semantics` 3033bd1d | bundlebees#363 | **no** | Still in fix rounds |
| Reasoning profiles | PERF-P8 | `perf-p8-reasoning-profile` d50f39eb | workflow#203 | yes, 2026-12-03 | A diagnostics follow-up contract (491f5d8e) is approved; its lease is workflow#206 |
| Warm-latency measurement | PERF-P9 | `perf-p9-warm-latency` f67de25a | workflow#205 | yes, 2026-12-03 | A harness only; no benchmark results found in git |
| Obligation identity, durable receipts, reconciliation, channel coverage | P3–P5 (mapping UNKNOWN) | none found in git | — | — | NOT IMPLEMENTED as PERF packages. Older modules (`coordinator_actions.py`, `delivery.py`, `reconcile.py`) may cover parts. Pending s6. |
| Bounded wake adapters | P6 (owner-reserved) | none | — | — | NOT IMPLEMENTED |
| Installation portability | — | none found | — | — | UNKNOWN |

Which responsibilities still call an LLM without needing to: see Appendix C · s6 (REPORTED). INFERRED from this week: channel polling, OR drafting and reply parsing, review triage, and lease-PR body composition are all done by LLM agents.

---

## 7. Governance and authorization

### 7.1 Effective model today (REPORTED from operation; documents VERIFIED)

- **Contracts.** Immutable by canonical hash, with `review` excluded from the hash. The approval line goes into `review.approved_by` and is mirrored into the lease.
- **Frozen tests.** Locked by lease `test_files`, a signed collection manifest stored outside git, and `lease-tamper` blob checks.
- **Leases.** Each names exactly one branch; changes are limited to `assigned_files`.
- **Exact-head approval.** Required by `lease-tamper` for non-slice and lease PRs.
- **Reviewer identity.** `rizzstack-reviewer[bot]` exists and posts host reviews. The owner account also posts reviews (REPORTED: including the outside reviewer's; the API cannot tell who used the account), and a gate copy that predates gate-authority r5 is still vendored in the six product repos (7.2 item 1).
- **Delegation.**
  - OR-0014 (2026-12-02): delegated contract approvals for re-cuts and performance packages.
  - OR-0099 (2026-12-04): lease and slice merges, hash-keeping repairs, frozen-test lint baselines, closing superseded PRs.
  - Both are **issue comments relaying the owner's typed chat line**. They are not `grants.py` enrollments or signed preauth envelopes.
- **Emergency stop and revocation:** preauth revocation is designed (`policy/preauth.md`). Live use is UNKNOWN.

### 7.2 Inconsistencies found (VERIFIED)

1. **The vendored gate has drifted from its source.**
   - `rizzstack/.github/scripts/lease_tamper.py` (sha256 prefix `832462651803`) differs by **228 diff lines** from the copy in all six product repos (`c3c67b6bf542`, identical to each other).
   - The product copies were last updated 2026-11-27 (bundlebees `39ea385a`). rizzstack then changed the gate with "gate-authority r5 slice (reviewer-app-only approvals…)" (`9a135b83`, 2026-11-28) and #40 (`bbecc880`, 2026-12-01).
   - The G1 r5 vendoring leases landed in hyvv, orbit-control-plane and uirizz on 2026-11-30, but no vendoring slice followed, and workflow#200 is still open.
   - **VERIFIED (16:58Z):** the rizzstack copy checks the authenticated login. It defines `REVIEWER_LOGIN = "rizzstack-reviewer[bot]"` and the functions `_policy_login`, `owner_identity_ok` and `_approval_identity_ok`, and its comment says the canonical text alone is never an identity. **The product copies contain none of these** (`grep -c "REVIEWER_LOGIN\|_policy_login"`: 0 in `bundlebees/.github/scripts/lease_tamper.py`, 4 in rizzstack's). In the six product repos the gate still decides on the review's text.
   - **VERIFIED (the count):** of 51 product-repo merges in the last 7 days, **35 carried only reviews posted from the owner account**. Most read "APPROVE (independent review — outside reviewer …)" (`evidence/merges_7d.json`).
   - **REPORTED (the attribution):** the outside reviewer and the owner state that these were the outside reviewer's reviews, posted from the owner account under the policy then in force. The API cannot tell who used the account, so this rests on their testimony. For any of the 35 without such testimony, the reviewer's identity is **UNKNOWN**.
   - **VERIFIED (the consequence):** the gate could not tell these reviews from any other text posted from that account.
2. **`policy/outside-review.md` "Status and follow-ups" lists the packet builder as unbuilt**, but `bundlebees_plugin/review_packet.py` (610 lines, last changed 2026-11-29) exists.
3. **`policy/merge-lane-v5.md` describes a "24-hour dry run started 2026-11-27"** as still in progress 7 days later. No dry-run report was found in git.
4. **`policy/preauth.md` says only owner-signed envelopes pre-authorize**, and the checker exists (`scripts/preauth.py`, `preauth_verify.py`, tests). Delegation is actually exercised through relayed chat lines on #90, a parallel path that no code enforces. `bundlebees_plugin/grants.py` (interactive human-enrolled grants) is another unused path. Use is UNKNOWN (pending s1/s3).
5. **Leases name one branch, but verify creates PRs on the attempt's branch.** Fix rounds were dispatched on new branches (#365, #366) and failed `lease-tamper`.
6. **Test manifests are signed but stored outside git** (gap 19), so a host-side loss blocks a merged lease (rizzstack#101).
7. **Gap 15 says rizzstack#40 is "held" to be batched**, but #40 merged on 2026-12-01 without re-vendoring. Same root cause as item 1.

### 7.3 Necessary controls vs friction (the preparer's judgment, INFERRED)

- **Necessary:**
  - exact-head approval;
  - frozen tests by blob;
  - an independent reviewer from a different model family;
  - gitleaks;
  - owner yes for deploy, release, secrets and policy;
  - no force-push;
  - lease scope limits.
- **Friction:**
  - a lease PR plus a host review for every contract revision;
  - unlimited review rounds;
  - owner lines for actions with no product effect;
  - lint baselines as separate owner-gated PRs;
  - manual merges while the lane sits in dry run.

---

## 8. Security and trust boundaries

VERIFIED from repo configuration and documents. Runtime isolation is pending s1/s9.

- **Secret scanning.** `gitleaks` is a required check in rizzstack, workflow, bundlebees, orbitdesktop, orbit-control-plane and uirizz. hyvv requires `bee-ci/scan` instead. `evidence/ci.txt`.
- **Branch protection.** Rulesets on `main` in every repo (`rizzstack/policy/rulesets/`): no deletion, no force-push, PR-only, required checks, no bypass actors. **0 required approvals:** the human review is chat-based.
- **Worker sandboxing.** firejail/bwrap per the verify output (REPORTED: "firejail sandbox" in coordinator reports). Filesystem and network policy: pending s9.
- **Review isolation.** The host takes only `review <repo> <pr> <sha>` over a forced command and fetches the PR itself with a read-only token (VERIFIED, documented in `policy/outside-review.md`). Its availability is a single point of failure: disk exhaustion today (§12).
- **Single points of trust (INFERRED):**
  - the owner account, used by several actors (gap 11);
  - the Hermes host, which holds the coordinator app key and host-only patches (gap 16);
  - the review host;
  - the out-of-git manifest store.
- **Prompt injection.** PR bodies, issue comments and coordinator replies are agent-written and read by other agents. The review skill treats them as data (`skills/rizzstack-outside-review/SKILL.md`). The orchestrator channel is a public issue, so instructions come from comments with no signature; authenticity rests on the poster's GitHub login.
- **Known weaknesses:** gap 11 (reviews trusted by text), §7.2 item 1 (product gate copies predate the app-only approval change), gap 16 (host-only patches).

---

## 9. Testing and verification quality

Static sizes are in §1.1. Measured runs by the preparer, unprivileged user, `pytest -n 4`, REPORTED from 2026-12-04 runs:

| Repo | Collected | Failing in a clean container | Cause |
|---|---|---|---|
| bundlebees | 4,424 at `5dfb0c87` | **127** | Environmental: missing `fastapi` and similar. Identical failure sets at base and at three P7 heads |
| workflow | 1,512 at the P8 base | 0 | — |

The coordinator reports 223–227 failing ids at the same bundlebees base in its own environment (REPORTED, rizzstack#90). Clean-machine reproducibility is therefore **not** demonstrated: the failure count depends on the environment.

Other observations:

- **Flaky tests (REPORTED by the coordinator):**
  - `test_trial_harness.py::ProcessControl::test_cleanup_cannot_outlive_the_deadline_and_escalates_to_sigkill`, load-sensitive;
  - `test_fifo_reads_do_not_leak_file_descriptors`, fd count;
  - `tests (4/4)` failed on bundlebees#279.
- **Root-only behaviour.** `test_unreadable_state_path_fails_without_advancing` passes for an unprivileged user and fails as root (VERIFIED). A root CI container would report it falsely.
- **Mutation testing.** Done by hand by the outside reviewer for RED helpers: P7 r18/r19 (6/6 and 3/3 mutants killed), verify-three-way-apply (6/6), P8 diagnostics (7). No mutation tool runs in CI (VERIFIED: none in `.github/workflows`).
- **Misleading confidence.** P7's shipped-unit test reads the unit with `read_text()`, whose universal newlines hide a stray CR. The helper tests use strings, so they pass while the on-disk check would miss it. The shipped unit is clean at byte level (VERIFIED: 839 bytes, 0 CR). Carded.
- **Cross-boundary invariants not independently tested (INFERRED):** byte-equality of the vendored gate across seven repos (no check failed despite the drift in §7.2 item 1), and parity between deployed and `main`.

---

## 10. Technical debt and complexity (VERIFIED)

- **Duplication:**
  - `lease_tamper.py` in 7 repos (drifted, §7.2);
  - `slop_lint` vendored in 4 repos;
  - `rizzstack_rails` in 3, with hyvv carrying a 3-file subset;
  - `orbitdesktop/pc-launcher/launcher.py` (1,006 lines, now carries `DEPRECATED.md`) against `hyvv/launcher.py` (4,459 lines);
  - `workflow/bundlebees_plugin/` (two modules, 1,058 lines) alongside the real bundlebees.
- **Size.** bundlebees is 94k lines of Python (`cli.py` alone is over 3,500 lines; the verify flow lives around lines 3,480–3,580). orbitdesktop's repository is 273 MB.
- **Documentation drift:** §7.2 items 2–3; hyvv `STATUS.json` lags `main` (gap 8); the code map on `main` is pinned to older SHAs, and its refresh (rizzstack#102) is parked.
- **State duplicated across git, the coordinator's store, issue comments and agent memory:**
  - manifests are in the store, not git;
  - delegations live in #90 comments;
  - card state is on the host;
  - revision history is spread over branches.
- **Manual scripts that should be system operations:** the merge-queue owner (workflow#162); every "relay the owner line" and "re-request host review" step.

---

## 11. Human experience (REPORTED from this week)

The owner operates through:
- chat with agents;
- typed approval lines;
- GitHub PRs and settings (the Actions policy on 2026-12-03 was created through the web form, with a screenshot shared in chat);
- the review host and Hermes host, maintained by hand (disk, today).

Orbit and Hive capability is documented in `rizzstack/docs/hive-mission-control.md` (release HOLD). Which owner operations still need SSH or a terminal: pending s9. Rizzforge consolidation: UNKNOWN (no repository visible).

---

## 12. Incidents and near misses, last 7 days

The 30-day remainder is pending s7.

| When (UTC) | What | Root cause | Detected | Recovered | Regression test | Class still open? |
|---|---|---|---|---|---|---|
| 2026-12-02 21:06 → 12-03 22:38 | Every `gate-authority` run hit `startup_failure`, blocking lease merges | GitHub's default `pull_request_target` block in public repos | By the coordinator, manually | Manually: the owner created a repo Actions policy | None (platform) | Yes: no other repo uses it, but the dependency on that policy is recorded only as a gap |
| 2026-12-03 | Outside reviewer relayed the owner's short "approved." as a full approval line | Agent reconstruction of an owner line | Host review (provenance finding) | Owner typed the line himself | None | Yes: provenance rests on text (gap 11) |
| 2026-12-03/04 | W4 test-collection manifest lost after the lease merged | Manifests stored outside git | Coordinator, at freeze | Repair PR #101; authorized 12-04 16:10Z; not merged | None | Yes (gap 19) |
| 2026-12-04 07:2x–13:14 | Codemap refresh unreviewable (three `OverflowError` refusals) | Review host's 16 KiB input cap | Host refusal | None; parked | None | Yes (card `t_916ea78e`) |
| 2026-12-04 ~09:15 | P7 dispatch died at once | Default provider route had no credits | Coordinator | Manual re-dispatch on another route | None | Yes: route fallback not automatic (INFERRED) |
| 2026-12-04 10:41–11:53 | P7 fix rounds opened on unleased branches (#365, #366) | Verify opens PRs on the attempt's branch; the lease names one branch | Host review plus outside reviewer | Manual: moved onto the leased branch | None | Yes (§7.2 item 5) |
| 2026-12-04 ~16:10 | **Review host out of disk**: every review refused (`less than 1500 MiB free`) | Host disk exhaustion | Coordinator | Not recovered at start of evidence collection; owner notified 16:20Z | None | Yes |
| 2026-12-04 | A coordinator PR body (rizzstack#101) contained a home-directory path in a public repo | Agent-written body | Outside reviewer | Redacted by hand | None | Yes: no mechanical check on PR bodies (INFERRED) |
| 2026-11-29 21:00 → ongoing | **Rails ingest has failed every run for five days, and nothing alerted.** The timer fires every 15 min and the unit exits 3 with `source_gap` on the `bundlebees` source; 288 failed runs in 3 days; that source's spine hasn't advanced (REPORTED, s4) | UNKNOWN (`source_gap` on one source) | **Not detected** until the audit snapshot. Timer state shows `active` | No | UNKNOWN | Yes: no alert on a unit that fails repeatedly |
| 2026-11-28 14:05 → ongoing | **Merge lane v5 dry run stopped logging**; no decision in 6 days (REPORTED, s4). 12 scheduled jobs disabled, including dispatch-beat, auto-merge-v5 and the lane dry run and its watchdog | UNKNOWN | Not detected until asked (OR-0097) | No | — | Yes |
| 2026-12-03 overnight | The outside reviewer's interactive question stalled scheduled checks for 2 h 39 min | Agent asked a blocking question while unattended | Owner | Manual | — | Mitigated by practice only |

---

## 13. Coordinator self-assessment

The coordinator's own answer is in [Appendix C · s8](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#appendix-c--coordinator-evidence-reported) (REPORTED). Its main points: it re-measures unchanged state every tick, it can't retrieve obligations except by grepping a 16,700-line record, it has written down a credential-helper lock leak that drops writes, and it would preserve the append-only record, frozen contracts, leases and the independent review.

The outside reviewer's own candid self-assessment, offered alongside:

- **Inefficient:**
  - it polls on fixed timers instead of reacting to events;
  - it re-reads long channel history every tick;
  - it re-derives the same verification recipes from memory.
- **Hard to apply consistently:**
  - when a reviewer finding is "real" versus test-helper hardening (no written rule existed until rizzstack#104);
  - which actions need an owner line (the list was only written down on 2026-12-04, OR-0099).
- **Repeated work to automate:**
  - head re-verification (fast-forward, scope, blob equality);
  - contract key-diffs;
  - full-suite failure-set comparison;
  - pinned merges;
  - relaying owner lines.
- **Undocumented knowledge:** most of it was in the preparer's session context until rizzstack#103 (paused).
- **Most likely mistakes:**
  - reconstructing an owner's intent;
  - acting before reading the newest message;
  - over-specifying fixes that create new review rounds.
- **Would remove:**
  - a lease PR per contract revision;
  - unlimited review rounds;
  - manual merging once the lane is live.
- **Would preserve at all costs:**
  - frozen-by-hash contracts and blob-locked tests;
  - an independent reviewer from another model family;
  - exact-head approval;
  - owner yes for deploy, secrets and policy.

---

## 14. Known problems and unfinished work

Sources: `rizzstack/codemap/gaps.md` on `main` (gaps 1–17, VERIFIED), the refresh draft on rizzstack#102 (gaps 18–20, REPORTED), §7.2 and §12 above, and cards named in coordinator posts (REPORTED). The full card backlog is pending s4/s7.

| Id | Problem | Blocks unattended autonomy? |
|---|---|---|
| gap 11 | Reviews trusted by text; several actors on one account | Yes |
| gap 12 | Outside-review pipeline partly unbuilt (dispatch, validator, poster, schema) | Yes |
| gap 14 | Merge lane in dry run; preauth not in use | **Yes, the largest** |
| gap 16 | Host-only patches | Yes, for reproducibility |
| gap 19 | Test manifests outside git | Yes (W4) |
| §7.2-1 | Vendored gate drift (228 diff lines) | Yes (trust) |
| §7.2-5 | Fix rounds versus the leased branch | Yes |
| `t_916ea78e` | Host input cap | Yes, for large PRs |
| host disk | Review host out of disk | **Yes, now** |
| P7 follow-ups | Page-fact validation contract; RED corrections (bytes read, mixed-source test) | No |
| gap 13 / hyvv#106 | Restart time grows quadratically; fix unmeasured since deploy | Partly |
| bundlebees#279 | Deploy record not merged | No (records drift) |

---

## 15. Reproducibility and external adoption

The coordinator's answer is in Appendix C · s9 (REPORTED). From git (VERIFIED or INFERRED as marked):

- **Cannot be reproduced from git (VERIFIED documented gaps):**
  - host-only patches (gap 16);
  - test-collection manifests (gap 19);
  - the review host package (private);
  - the merge-queue owner (host-only until workflow#162).
- **Test environments differ.** A clean container shows 127 environmental failures in bundlebees; the coordinator's environment shows 223–227 at the same base.
- **Required external accounts, by category (INFERRED):**
  - GitHub, with two GitHub Apps;
  - one or more LLM providers for bees and the coordinator;
  - an OpenAI-family login for the review host.
- **Upgrade, rollback, backup and DR:** UNKNOWN; pending s9.

---

## Addendum: headline facts from the coordinator's evidence (REPORTED, 17:02–17:20Z)

The coordinator measured these on the Hermes host; the outside reviewer has not re-measured them. They are reproduced in full in Appendix C.

- **Deployment drift.** The bundlebees plugin, the factory driver and Rails ingest run from checkouts **19 commits behind `main`** (`661f78b3` against `cb8ba67d`), so the W1 gate-authority work and everything after it don't run on the host (s1).
- **Merged but not deployed.** PERF-P1's Rails tick has **no unit or timer**; it runs only in tests and by hand (s1).
- **Built but never run.** The coordinator reports that five of the nine components it checked are deployed but have never run in production. Its table marks these as not running: `gate_watcher`, `coordinator_actions` (as a service), `grants` (last used 2026-11-18), `review_packet`, `pr_audit` and `contract_drift`. `beat` has been disabled since 2026-12-01 (OR-0098 reply).
- **Merge lane v5 has never executed a merge.**
  - `merge_performed` is false on all 226 decision rows.
  - The dry run stopped by itself on 2026-11-28T14:05Z.
  - Tier is null on 301 of 316 rows.
  - A T3 non-slice PR (hyvv#103) was recommended for merge.
  - 61% of refusals are the transient `merge_state_blocked`.
  - Two refusals were false negatives (bundlebees#313, #319).

  (OR-0097 reply.)
- **Host-only infrastructure** (s1):
  - the ingest and route-sync systemd units with launcher arguments;
  - a loopback "address-policy workaround" forwarder;
  - seven stub `obs-*` units;
  - two separate checkouts of the same commit backing different units;
  - a venv layout assembled by hand.
- **Stale PRs explained** (OR-0098 reply):
  - workflow#200 needs a review at its exact head;
  - bundlebees#328 needs a re-lease, since it touched `CHANGELOG.md` and a docs file outside scope;
  - bundlebees#279's `tests (4/4)` failure is real: a frozen test docstring still says 0.1.17.

## Executive summary

**Most significant weaknesses** (the first two were added from the coordinator's s4 after first publication)
0a. **Silent failure in production:** Rails ingest has exited 3 on every run for five days with no alert; the timer shows `active` (REPORTED, s4).
0b. **The machinery that would make the factory autonomous is switched off:** dispatch-beat, auto-merge-v5 and the lane dry run are among 12 disabled jobs; the dry run stopped logging 2026-11-28; 0 of 37 ready board cards are dispatchable (REPORTED, s4).
1. Throughput collapsed after governance hardening: 30–122 merges a day before 2026-11-28, 7–15 a day after (VERIFIED).
2. Merge lane v5, the designed autonomous merge path, is documented as a dry run since 2026-11-27 (VERIFIED, `policy/merge-lane-v5.md`). The coordinator reports `merge_performed` false on all 226 of its decision rows (REPORTED, addendum). Whether any of the coordinator bot's 45 merges in the same period ran without a per-PR human or outside-reviewer decision is not visible in git (UNKNOWN; §3).
3. Unbounded review and revision loops: P7 had 19 contract revisions, and the host requested changes more often than it approved, 52 to 46 in 7 days (VERIFIED).
4. The vendored gate in six product repos is behind its source by 228 diff lines and lacks the reviewer-app login check. 35 of 51 product merges in 7 days carried only reviews posted from the owner account (VERIFIED). Whether those reviews authorized the merges is not shown by their presence; see §7.2 item 1.
5. A single review host is a single point of failure: input cap and disk exhaustion today (VERIFIED/REPORTED).
6. Gate-critical state lives outside git: manifests and delegations (VERIFIED).
7. Reviews are trusted by text, and several actors share the owner account (gap 11, VERIFIED).
8. Process and implementation mismatch on leased branches (VERIFIED incidents).
9. Documentation drift in the policy pages and code map (VERIFIED).
10. Host-only patches, and test-environment non-reproducibility (VERIFIED/REPORTED).

**Ten strongest capabilities**
1. Contracts frozen by canonical hash, with exact-head approval.
2. Frozen tests checked by blob, so a slice can't weaken its own oracle.
3. An independent reviewer from a different model family that does find real defects. P7 alone: a case-variant hole, a regression that masked failure causes, missing lease linkage.
4. Gates fail closed. Nothing unsafe merged this week despite heavy churn (REPORTED).
5. Required checks on every repo, gitleaks almost everywhere, rulesets with no bypass actors.
6. Sandboxed verify with scope, secret and test-fingerprint checks.
7. Full-suite failure-set comparison and mutant checks practised for every slice this week (REPORTED).
8. Large test suites: about 7,600 Python test functions (static, §1.1), plus JS suites.
9. Durable-obligation machinery already written (action queue, delivery intents, reconciliation sweep), pending proof that it is used.
10. A written protocol for the outside-review role (`skills/rizzstack-outside-review/`).

**Five largest autonomy blockers**
1. The merge lane isn't live.
2. Owner lines are needed for repeat low-risk actions. Partly addressed by OR-0099, but only as relayed chat.
3. Single review host capacity and limits.
4. New contracts need the owner, and contract churn multiplies that.
5. Gate state outside git (manifests) and host-only patches.

**Five largest efficiency opportunities**
1. Cap review rounds (rizzstack#104).
2. Run fix rounds on the leased branch inside verify itself.
3. One lease PR per contract, not per revision. Or let the lease carry the revision history without a new PR.
4. Event-driven coordination instead of 20–60-minute polling between two agents.
5. Batch lint baselines and other no-product-effect changes under signed preauth.

**Five largest simplification opportunities**
1. One vendored gate, with a CI check of byte equality against rizzstack.
2. Consolidate the delegation paths: chat relay, `grants.py` and preauth envelopes become one.
3. Retire the duplicate launcher and the `workflow/bundlebees_plugin` remnant.
4. Move the merge-queue owner and the host-only patches into git.
5. Clean up superseded `draft/` and `red/` branches, with the owner's line.

**Recommended order of remediation** (the preparer's view, INFERRED)
1. Restore review-host capacity: disk, the input cap.
2. Re-vendor the gate and add a byte-equality check.
3. Put test manifests in git.
4. Adopt the review-round cap and leased-branch fix rounds.
5. Finish the merge-lane dry-run report, then the canary, then go-live.
6. Replace relayed delegation with signed preauth envelopes.
7. Consolidate duplicates and clear stale PRs and branches.
8. Bring the host-only components into git.
9. Measure the coordinator performance items in production.
10. Only then expand autonomy, such as 72-hour unattended runs.

---

## Repository heads at end of collection

`2026-12-04T16:57:19Z` (**VERIFIED**, `evidence/heads_end.txt`): identical to the start heads for all seven repositories.

| Repo | main SHA |
|---|---|
| rizzstack | `907f894a8a5f89d664c5cb66b79f8ab58f4afc05` |
| workflow | `428674cbcf162cac4cff69e048950be63b03a9bb` |
| hyvv | `d32a6c3f6e1ca883d026eeab8afcf3506f6445bb` |
| bundlebees | `cb8ba67d499d7afad4453a64a6c6af83e1e72aa7` |
| orbitdesktop | `dc496ada244be3770b82b395c7732ed9eb499768` |
| orbit-control-plane | `6d62b3c4496d32b6a5f9a1df899a5991bafad093` |
| uirizz | `f48417d067fb5f85c98b5b70e6c6173ab0d0357c` |



---


---

**Appendix C (coordinator evidence, REPORTED) is not reproduced here.** It is, byte for byte, the rest of this file as originally written, pinned at [ffc56aeb](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md). sha256 of the full original file: `8be1f6825f78afdd9529437a913bbc6576875614b8df2f4260ad3fd5d6ae82d2`; of Appendix C alone: `85bfd1aafe5603f2be4527eb8533256fa58dd3d7ff69efca6708fec643586617`. See [EVIDENCE.md](EVIDENCE.md).

**Changes from the original, made for #108** (host review 6198478690):
- §7.2 item 1 separates the VERIFIED count from the REPORTED attribution, and the identity is UNKNOWN where there is no testimony. §7 makes the same distinction.
- Links to Appendix C now open the pinned original.
- Executive summary items 2 and 4 (host reviews 6198869158 and 6199192231) now carry §3's and §7.2's narrower claims:
  - v5's dry run is VERIFIED from the policy;
  - zero merges in its 226 decision rows is REPORTED by the coordinator;
  - the bot's other merges are UNKNOWN;
  - the 35 merges *carried* owner-account reviews, and the report doesn't claim the reviews authorized them.
- §2 row 13 no longer implies that every merge had a per-PR human decision.
- §3's "what prevents unattended operation" item 1 is limited the same way (host review 6199482569).

Every other line of sections 1–15, the addendum and the summary is unchanged from the pinned original.
