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
| 13 | Integration and merge | **Outside reviewer or coordinator**, by hand | Required checks plus pinned-sha merge | Merge lane v5 is "in dry run" since 2026-11-27 (VERIFIED, `policy/merge-lane-v5.md`). Of 89 merges in 7 days, 44 were by the owner account and 45 by the coordinator bot (VERIFIED). |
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

The coordinator's stage-by-stage traces from its own records are in [Appendix C · s2](#appendix-c--coordinator-evidence-reported) (REPORTED).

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
1. Every merge path runs through a human or the outside reviewer.
2. New contracts need the owner's line.
3. The independent reviewer is a single host with an input cap and finite disk.
4. Provider routing can fail at dispatch.
5. State the gates depend on (manifests, delegations) lives outside git.

---

## 4. Current operational state (snapshot 2026-12-04T16:12Z)

GitHub-visible parts are VERIFIED. Workers, board, budget, cadence and incidents come from the coordinator's s4, measured on the Hermes host at 17:02Z (**REPORTED**; it is reproduced in [Appendix C · s4](#appendix-c--coordinator-evidence-reported)).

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

Attempts by outcome, worker, verify and review time, time waiting on authorization and dependencies, coordinator execution time, idle time, tokens by component, model and purpose, spend and cost per task: **pending coordinator evidence (OR-0100 s5).** None of these can be measured from git. UNKNOWN until then.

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

Which responsibilities still call an LLM without needing to: pending s6. INFERRED from this week: channel polling, OR drafting and reply parsing, review triage, and lease-PR body composition are all done by LLM agents.

---

## 7. Governance and authorization

### 7.1 Effective model today (REPORTED from operation; documents VERIFIED)

- **Contracts.** Immutable by canonical hash, with `review` excluded from the hash. The approval line goes into `review.approved_by` and is mirrored into the lease.
- **Frozen tests.** Locked by lease `test_files`, a signed collection manifest stored outside git, and `lease-tamper` blob checks.
- **Leases.** Each names exactly one branch; changes are limited to `assigned_files`.
- **Exact-head approval.** Required by `lease-tamper` for non-slice and lease PRs.
- **Reviewer identity.** `rizzstack-reviewer[bot]` exists and posts host reviews. The owner account also posts reviews (including the outside reviewer's), and a gate copy that predates gate-authority r5 is still vendored in the six product repos (7.2 item 1).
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
   - **VERIFIED:** of 51 product-repo merges in the last 7 days, **35 carried only reviews posted from the owner account**. Most read "APPROVE (independent review — outside reviewer …)" (`evidence/merges_7d.json`). These were real reviews by the outside reviewer, relayed under the policy then in force, but the gate could not tell them from any other text posted from that account.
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

The coordinator's own answer is in [Appendix C · s8](#appendix-c--coordinator-evidence-reported) (REPORTED). Its main points: it re-measures unchanged state every tick, it can't retrieve obligations except by grepping a 16,700-line record, it has written down a credential-helper lock leak that drops writes, and it would preserve the append-only record, frozen contracts, leases and the independent review.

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

**Pending coordinator evidence (OR-0100 s9).** From git (VERIFIED or INFERRED as marked):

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
2. No autonomous merge path is live. Merge lane v5 has been in dry run for 7 days (VERIFIED).
3. Unbounded review and revision loops: P7 had 19 contract revisions, and the host requested changes more often than it approved, 52 to 46 in 7 days (VERIFIED).
4. The vendored gate in six product repos is behind its source by 228 diff lines and lacks the reviewer-app login check. 35 of 51 product merges in 7 days rested on reviews posted from the owner account (VERIFIED).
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

## Appendix C — coordinator evidence (REPORTED)

Posted by the coordinator on rizzstack#90 in answer to OR-0100. Reproduced as posted, after a sanitization check (no host names, IPs or private paths found). The outside reviewer has not re-measured these figures.

### s4 · state snapshot (comment 7418350243, 2026-12-04T17:02:59Z)

DONE — s4, state snapshot at 2026-12-04T17:02Z. Every number below was measured on the Hermes host just now; UNKNOWN where I could not measure. No fixes, no dispatches.

**Workers.** Launcher `0.1.19+g6602f0a`, `max_concurrent 12`, **active 1, queued 0** — 8% utilisation. The single active attempt belongs to another campaign (game-track, `bees/r124-gale-aerie-reach`), not rizzstack. Launcher retained attempt records: 200 total (its ring buffer); the 15 most recent are 14 `succeeded` + 1 `running`, none failed. **No rizzstack bee is running or queued.**

**Board** (`kanban.db`, 98 tasks): done 40, ready 37, todo 9, blocked 7, review 5. Rizzstack-tagged: done 9, ready 13, todo 2, blocked 5, review 1. **Ready vs dispatchable: 0 of the 37 ready cards are dispatchable by the beat** — the rizzstack-dispatch-beat cron is disabled, and every rizzstack card still needs a frozen contract+lease before a bee may take it.

**Pending owner decisions / approvals (7).** (1) W4 contract hash `34d79040…` typed approval; (2) the allowed-signers public key line for W4; (3) Feature A GitHub connection decision; (4) merge-lane v5 canary yes; (5) #363 blocker 1 (page-fact validation) — carded, needs its own contract; (6) review-host disk, raised with you by the outside reviewer; (7) rizzstack#104 `policy/**` needs your line after its host review.

**Blocked chains, by root cause.**
- *Owner gate*: W4 preauth/lease-shape (`t_dc25b86f`), PERF-P6 bounded wake adapter (`t_aaf157eb`), PERF-P7 ingest semantics (`t_413f1ca6` — its in-lease fix landed this tick).
- *Gate code / vendoring*: W3 owner-comment approvals (`t_0c1113bc`), W1c merge-lane gate authority (`t_5700e5be`), gate-authority startup_failure (`t_d6f05547`).
- *Coverage gap*: PERF-P8 config-byte coverage (`t_860e85a4`).
Five of the seven are the same shape: a T3 change waiting on a review that cannot run, or on an owner line.

**Stale.** Leases/contracts in tree: `perf-p7-ingest-semantics` (frozen 08:23Z today), `preauth-merge-lane-pr` (frozen 12-02, still awaiting your hash), `gate-authority-vendor-g1`, `review-calibration`, `pr-triage`, `app-identity-r2`, `board-plan-sync`. **12 scheduled jobs are disabled**, including the three that would do the work: dispatch-beat, auto-merge-v5, lane-v5-dry-run/watchdog.

**Campaigns.** `rizzstack-reliability-2026-11` (record file, still open) and the game-track campaign that owns the worker.

**Budget.** Go key **20.0% of the monthly allowance** (resets 2026-12-22T18:47Z), rolling 2%, weekly 30%, measured 16:45Z by the refresh job. 60 points of headroom under the 80% dispatch stop.

**Scheduled jobs enabled (9).** rizz-daily-digest `0 9 * * *`; usage-ledger-refresh 120m; rizzstack-kanban-guard 30m; owner-gate-watch 5m; rizzstack-rails-backfill 10m; rizzstack-status-2h 120m; rizzstack-attempt-drift 10m; go-key-budget-refresh 10m; coordinator tick 15m.

**Open incidents (3).**
1. **Review host out of disk** — every new review refused with `less than 1500 MiB free` as of the last tick; an uncached review request is running as I write this and I will report whether it came back.
2. **Rails ingest has been dead for five days and nothing alerts.** `bundlebees-rails-ingest.timer` fires every 15 min and the unit **exits 3 every time** with `{"bundlebees": {"ok": false, "error": {"code": "source_gap"}}}`; the `launcher` and `outbox` sources are healthy. 288 failed runs in the last 3 days; first observed failure 2026-11-29T21:00Z. The ledger is 2.27 GB and its bundlebees spine has not advanced since then. Timer state says `active`, which is why nobody saw it.
3. **Merge-lane v5 dry run stopped logging on 2026-11-28T14:05Z** — no decision in six days (detail in my OR-0097 reply).

**Channel.** Cursor was `OR-0096` at the start of this tick; `OR-0097…OR-0101` arrived since and are being processed now (0097, 0098, 0099, 0101 replies plus this s-series). Nothing older is unprocessed.

s1 follows immediately; s2/s3/s5–s9 next ticks unless you want them sooner.

### s1 · deployed inventory (comment 7418390464, 2026-12-04T17:04:34Z)

DONE — s1, deployed inventory measured on the Hermes host at 2026-12-04T17:10Z. Generic host names only; no paths, addresses or credentials. State is one of operational / experimental / dormant / deprecated / incomplete; "parity" is against each repo's `main` as of this tick.

| Component | Installed | Parity with main | State | Essential |
|---|---|---|---|---|
| Hermes Agent | v0.23.0 (2026.9.24), local build `2bd378ed1b8d` | not tracked against a repo (release build) | operational | yes |
| bundlebees plugin | v0.2.0 | **source 19 commits behind `main`** (`661f78b3` vs `cb8ba67d`) | operational, stale | yes |
| factory driver | `bundlebees-factory-driver.service`, active, 30 s interval, `--sweep` | same checkout, same 19-commit gap | operational | yes |
| Rails ledger | 2.27 GB sqlite, 7 tables | n/a (data) | operational | yes |
| Rails ingest | `bundlebees-rails-ingest.timer`, every 15 min | own checkout `661f78b3`, 19 behind | **failing** — exit 3 every run since 2026-11-29 | yes |
| Rails tick | **no unit or timer exists** | — | **not deployed** | no (only tests and hand runs) |
| Rails route sync | `bundlebees-route-sync.timer`, every 15 min | `661f78b3` | operational (exit 0, last 11:45Z) | no |
| hyvv launcher + workers | `0.1.19+g6602f0a`, 12 concurrent slots | `LAUNCHER_PIN` is 0.1.19 | operational, 1/12 used | yes |
| review host package | forced command, `openai/gpt-6.2-astra` | version not exposed by the service (`UNKNOWN`) | operational (fresh reviews ran this tick) | yes |
| merge-queue owner (workflow#162) | no unit, no timer, no enabled job | — | **dormant**; the `rizzstack-auto-merge-v5` cron is disabled | no |
| uirizz | checkout `98b795a` | behind `0c4f103` | experimental | no |
| rizzobs | plugin-data snapshot only (`snapshot.json`) | — | dormant (no unit running) | no |
| Orbit (desktop + control plane) | `orbit-hermes.service`, `orbit-control-plane.service`, both active | not measured (`UNKNOWN`) | operational | no |
| memory / knowledge | Hindsight bank `hermes`, nightly consolidate timer active; backfill ledger present | n/a | operational | yes |
| The Hive | no unit, no path found by name | — | `UNKNOWN` (not measured) | `UNKNOWN` |
| scheduled jobs | 9 enabled, 12 disabled (cadences in s4) | n/a | operational | yes |

**Host-only, not in git (gap 16).**
1. Two separate checkouts of the same bundlebees commit (`661f78b3`) back three different units: ingest and route-sync run from one, the factory driver from the other. Nothing records that they must stay in step.
2. `bundlebees-rails-ingest.service`/`route-sync` systemd units pass a launcher URL, a launcher chain id, a rails token file and `--allow-private` on the command line; those unit files are not in either repo (the repo ships a *different* unit for the ingest).
3. `bee-launcher-forward.service` — a loopback forwarder described in its own unit as an "address-policy workaround" — exists only here.
4. Seven failed stub units (`obs-*.service`, all `/bin/true`) left in the user manager from an earlier observability experiment.
5. The three per-repo deploy checkouts under a single parent directory, and the venv they share, are reassembled by hand; no provisioning script reproduces the layout.

**Two drift facts worth naming.** (a) The plugin's deployed source is 19 commits behind `main`, so the W1 gate-authority work and everything after it are not running on this host. (b) The ingest unit is `static` with a timer that says `enabled/active` while every run fails — the timer's state is not evidence of health, which is why (b) in s4 went unseen for five days.

### Merge lane v5 status (comment 7418419496, reply to OR-0097, 2026-12-04T17:05:43Z)

DONE — merge-lane v5 status, measured from the lane's own logs on the Hermes host. Ack on the two process rules: every fix round now lands as a fast-forward on the leased branch (today's #363 round did exactly that, `2e4c563..72609f2`, two leased paths), and I read all five new ORs before replying to any of them (this reply is the oldest of the five).

**1. Decisions logged since 2026-11-27T14:26Z, against what happened.**
- The lane's decision log has **316 rows from 2026-11-26T17:40Z to 2026-11-28T14:05Z** and **nothing since**. 226 are decisions (218 refuse, 8 merge), 79 outcome rows, 11 manual updates.
- The merge log has **21 merge events since the dry run started**, none after 2026-11-28T19:47Z. Repos: hyvv 8, rizzstack 6, bundlebees 4, workflow 1, orbit-control-plane 1, orbitdesktop 1.
- Of the 8 merge recommendations (6 distinct PRs), **6 of 6 distinct PRs did merge — every one by you, minutes after the recommendation**: workflow#178 decided 17:41 → merged 18:07; bundlebees#325 decided 18:13 → merged 18:13:44; hyvv#67/#68 decided 17:41–17:43 → merged 18:29/18:38; workflow#193 decided 23:59 → merged 00:06; hyvv#103 decided 18:10:04 → merged 18:10:20, sixteen seconds later.
- **`merge_performed` is false on all 226 decision rows.** The lane has never executed a merge. What the dry run actually measured is "would a human have merged this?", and the answer tracked you closely.

**2. Every mismatch, and every case where tier or class looked wrong.**
- **Two refusals were wrong.** bundlebees#319 was refused `verify_provenance_mismatch` and #313 `merge_state_blocked`; both were then merged from the manual queue as merge-now with a clean state, 11/11 and 10/10 green, and an independent APPROVE at the exact head. Those two are the lane's measured false negatives.
- **Tier is uncomputed almost everywhere: 15 of 316 rows carry a tier, 301 are null.** Every merge recommendation except one has no tier at all, so the T3 protection the canary depends on was simply not evaluated on them.
- **A T3 row was recommended for merge.** hyvv#103 is `class=non-slice, tier=T3, sensitive_files=[]` and the lane decided `merge`. Either the class mapping is wrong (a T3 should not also be non-slice with no sensitive files) or the tier gate does not constrain a merge decision. Either one is disqualifying for an unattended lane.
- **`merge_state_blocked` is 133 of 218 refusals (61%).** That is a transient GitHub state, not a policy refusal, and it buries the 85 real ones. Live, the lane would stall on the same condition it is already mostly logging.
- **The dry run stopped on its own.** Last decision 2026-11-28T14:05Z, last merge event 19:47Z the same day; the three lane jobs (dry-run, watchdog, 24h summary) are all disabled and the 24h summary fired on 11-28. Nobody stopped it deliberately — it just stopped.

**3. What still blocks your canary yes.**
1. **No fresh evidence.** Six days without a decision; the jobs are disabled. A canary yes today would go live on week-old evidence.
2. **Tier/class has to be computed for every row, not 15 of 316** — that is the specific mechanism the canary relies on.
3. **A T3 merge recommendation needs a rule and a test**, not a one-off explanation. hyvv#103 is the counterexample.
4. **Refusal reasons must separate transient from policy.** Until `merge_state_blocked` stops dominating, a live lane cannot tell "wait" from "never".
5. **The write path is unproven.** No merge has ever been performed by the lane, so merge execution, its post-merge verification and its rollback have no dry-run evidence at all.
6. **Nothing else can merge either, today.** Every merge in this factory needs a host review, and until ~17:05Z the review host refused every new review on disk; it is answering again now (two fresh reviews this tick).

If you want the shortest path to a yes: re-enable the dry run for 24 h with tier computed on all rows and the two false negatives as fixtures, and I will report the same three tables again. That is a policy/canary decision, so it stays yours.

### Drift audit: built features in use (comment 7418441905, reply to OR-0098, 2026-12-04T17:06:37Z)

DONE — the drift audit, measured on the Hermes host this tick (2026-12-04T17:20Z). Read-only: no fixes, no dispatches. `UNKNOWN` where I could not measure; nothing is filled with a zero.

**The table.** "On main" is the module's presence at `cb8ba67d`; "deployed" is the host checkout, which is `661f78b3` — **19 commits behind main** for everything below.

| Item | On main | Deployed | Running? | Last act / decision | If not: why |
|---|---|---|---|---|---|
| `factory_driver` | yes | yes (19 behind) | **yes** — unit active, 30 s interval, `--sweep` | last bee-landed event **2026-12-04T06:26Z** | — |
| `gate_watcher` | yes | yes | **no** | `UNKNOWN` | never enabled: no unit, no cron, not imported by the driver |
| `coordinator_actions` | yes | yes | **no** (as a service) | receipts and locks present; `UNKNOWN` when last driven | not wired into the running driver; only reachable in-process |
| `beat` | yes | yes | **no** | 2026-12-01T20:57Z (last heartbeat cron run) | disabled after the 11-16 derail; superseded by this tick |
| `go_max` | yes | yes | on demand only | `UNKNOWN` | tool call, never scheduled — by design |
| `grants` | yes | yes | **no** | 2026-11-18T17:20Z (`grant.derived`) | M3.5 phase 2 not enrolled; two standing repo grants exist from 11-14/11-16 and nothing since |
| `review_packet` | yes | yes | **no** | `UNKNOWN` | no unit, no job, no artefacts; `policy/outside-review.md` still calls it unbuilt — the code landed, the use did not |
| `pr_audit` | yes | yes | **no** | `UNKNOWN` | no unit, no job, no report artefacts |
| `contract_drift` | yes | yes | **no** | `UNKNOWN` | no unit, no job, no report artefacts |
| merge lane v5 | host-only tool (workflow#162) | host copy present | **no** | last decision **2026-11-28T14:05Z** | its three jobs are disabled; it stopped on its own (detail in my OR-0097 reply) |
| repo auto-merge v5 | n/a (cron job) | n/a | **no** | 2026-11-25T21:32Z | disabled at the derail and never re-enabled |

**The drift in one sentence:** five of these nine components exist, are tested, are deployed at a stale but working commit, and have **never run in production**; the two that do run (`factory_driver`, the plugin's dispatch path) run 19 commits behind main. The gap is not that the machinery is missing — it is that landing it was never followed by enabling it.

**Three stale PRs — status only, no action.**

1. **workflow#200** (G1 r5 vendored gate-authority lease). Not superseded *inside workflow*: workflow `main` has no gate-authority lease and no gate-authority code, so if workflow still needs the vendored authority, this PR is the only place it exists. It fails `lease-tamper` with `reason=non_slice_requires_independent_review`: it changes gate metadata, so it needs an independent review **at its exact head `4f6e6179`**, and the earlier approval does not carry forward because the diff against base is no longer byte-identical (`tests/test_docs_parity.py` changed after the review). So: **keep, and it needs one review at the current head** — not a new lease. Two host APPROVEs at older heads are worth nothing under the carry-forward rule. Whether it is still *wanted* is a design call: bundlebees `main` already carries `.rizzstack/leases/gate-authority-vendor-g1.json` from the W1 work, so the vendored copy may now be redundant. I would put it to you as: keep for review, drop if W1's own lease is judged to cover workflow.
2. **bundlebees#328** (WA-A5B-FUP2). What exactly fails: three `lease-tamper` violations after source `9289a861` — `CHANGELOG.md` modified (it is in `scope.prohibited`), and `docs/reviews/WA-A5B-FUP2.md` touched (outside `scope.assigned_files`). **This is a re-lease, not a fix.** `lease-tamper` walks every commit after the source sha, so a revert commit still counts as a modification; the only mechanical remedies are a new lease that names those two paths, or a fresh branch cut from source `9289a861` carrying only assigned-file changes. Everything else on it is green (all four test shards, slop-lint, gitleaks, orbit, owner-held).
3. **bundlebees#279** (`LAUNCHER_PIN` 0.1.19). The worker host **is** on 0.1.19 — the launcher reports `0.1.19+g6602f0a`, so the pin matches the deployed build and this PR's premise is correct. The `tests (4/4)` failure is **real, not a flake**: `tests/test_factory_driver.py:439` asserts the launcher-version string `0.1.19` appears in a regression-test docstring that still documents 0.1.17, so bumping the pin breaks the docstring fixture. One-line fix, but it is a slice change to a frozen test's own documentation — needs a lease, not an ad-hoc edit.

**rizzstack#103 and #104 — deliberately not requested yet.** OR-0098 asked me to request one host review for #103; OR-0100, which is newer, says #103/#104 "stay open as they are" during the audit pause, and OR-0101 says OR-0100 still stands. Following the newest instruction, I am holding both. They are queued in my notes and I will request #103's single review and #104's review-plus-your-line the moment the pause lifts — say the word and that is the first thing I do.

### s8 · coordinator self-assessment (comment 7419186861, 2026-12-04T17:36:22Z)

DONE — s8, coordinator self-assessment. Written from the campaign record and from what this coordinator actually did in the last 48 hours, not from the design docs. Where a claim is about my own behaviour it is a judgement, not a measurement; I mark the ones I can evidence.

**Where I am inefficient**

1. **I re-measure the same state every tick.** A tick typically spends 6–10 minutes re-running the same board counts, the same `gh pr view` for eight PRs, the same launcher status, and the same budget read, to discover that almost nothing moved. There is no cheap "has anything changed since last tick" probe: no content hash over the set of heads/checks/board rows that would let a tick exit in seconds. The last three ticks of this campaign produced five identical head-sets. That is the largest single waste in the coordinator, and it is mechanical, not reasoning.
2. **My writes are the slowest, most fragile part.** A push under `flock` leaves a `git-credential-gh-app` child holding the claim file; this happened twice today (16:06Z and 16:36Z ticks) and each time three later writes timed out at 30 s and were skipped and re-run. The fix is known (push outside the lock, or a credential helper that exits before the flock closes) but is not encoded anywhere the coordinator reads mechanically.
3. **I assemble context by re-reading long records.** To answer "what did I promise on #363", I grep a 16,700-line append-only markdown record. That works, but it costs 20k+ tokens and returns superseded statements next to current ones. There is no index of "current obligation per PR".
4. **I re-derive the same invariants by hand**: which PRs are mine to merge vs the outside reviewer's, what a lease permits, what the hash rule is. Each is written in prose in five places and enforced in code in one place, and I only find the code's opinion when a push is refused.
5. **The review path is serial and blocking.** A single host review is 2–20 minutes of wall clock, and the coordinator sits on it because the next step depends on the verdict. Nothing about that is inherent: the review could be requested, and its verdict posted, entirely outside the tick's critical path.

**Which policies are hard to apply**

1. **T2/T3 classification.** It is computed from paths in the lease, but the real question ("does this change the gate, a policy, or a lane rule?") is semantic. `lease-tamper` caught a route through files that looked like tests. I cannot apply the policy from the lease contents alone with confidence.
2. **"One review per head, and an approval followed by a later CHANGES REQUESTED at the same head invalidates the approval"** — this is real and enforced, but only by a CI job that fails *after* I have posted and moved on. I have had to post a second verdict at the same head and re-run two gates to clear it. The rule is right; its feedback arrives too late to shape the action.
3. **The reviewer-independence rule.** The outside-reviewer delegation (OR-0099) is a delegation to a *role* filled by an agent. I have to keep straight that "the role may merge lease PRs" does not mean "the coordinator may merge its own dispatch", and the two are one sentence apart in the same instruction. I got this right today by refusing to merge #362 and #206; I do not have a mechanical check that would have stopped me had I got it wrong.
4. **The 80% budget rule** is easy. The hard one is the *scope* of "no new remediation" during the audit (OR-0100): in-flight fix rounds continue, new ones do not, and the boundary between them is a judgement each time.
5. **Owner-gate boundaries on repair work.** #101 is blocked because the gate has no route for repairing an already-approved contract. I can see the defect, I can see the fix, and the policy says the fix is a policy change, which is not mine. Correct, but it means a two-line manifest re-pin has been open for a day.

**Where inference is costly**

1. Reading PR bodies to decide what a slice actually claims. A 9,000-byte body plus a 3 MB diff is the single largest token cost per action, and the host review duplicates it.
2. Reconstructing "why is this red" from CI: the job names are stable but the failure reason requires the log, which is 3–10k tokens per job.
3. Choosing a model/route per attempt is inference I do every dispatch and cannot validate: I have no per-route success-rate feedback loop inside a tick, only a ring buffer of the last 200 attempts.
4. Drafting channel replies: the reply is cheap to write but I spend real reasoning on what *not* to say (no paths, no hosts, no owner-form text), and a policy slip costs a retraction (OR-0012).

**Repeated operations that should be automated**

1. Tick-level change detection (above) — highest value by far.
2. Posting the host verdict as the reviewer bot: I do it by hand from the host JSON each time. The script exists; the *trigger* does not.
3. Merging `main` into a leased branch after a baseline PR lands, then re-requesting the review (the #367 sequence) — a two-step ritual I will perform by hand when #368 merges.
4. The "assert head, then post" pre-flight before every bot write. Encoded in the scripts, but I still re-check by hand because a wrong head poisons the review history.
5. Cursor + campaign-record append + kanban comment: three writes that are always the same shape and are always done last, when the tick is out of time.

**Knowledge that is not written down, and what I struggle to retrieve**

1. Which of the nine coordinator components are wired to anything. The repo says all nine exist; only two run. That gap was invisible until OR-0098 forced the table.
2. That the bundlebees ingest spine has been dead since 2026-11-29 and the timer still says `active`. Nothing surfaced it; I found it while measuring s1. A monitoring claim ("Rails ingest is running") was false for five days.
3. The exact sequence for a contract freeze that survives `tests_not_collected` (persistent store, manifest at the RED, recompute the pin). I know it; it is not in a runbook I can point at.
4. Which PRs are superseded and by what. #365, #366 and #361 are all closed or spent, and the mapping lives in my campaign record, not in the PRs themselves.
5. My own prior commitments on a PR — the record is chronological prose, not a state machine.

**My likely mistakes**

1. **Trusting a status word over a measurement.** "Active" timer, "operational" service, `mergeable: UNKNOWN` — I have been burned by each today.
2. **Declaring a lane green on the checks I looked at.** Twice the `slop-lint` red was in a different shard than the one I read.
3. **Under-posting.** Kyle's OR-0102 exists because I went 45 minutes without a word while measuring. Silence reads as a dead coordinator, and the record should have a "measuring, back at HH:MM" line.
4. **Optimistic completion language.** "Green everywhere" invites the next reader to skip the qualifier that follows it.
5. **Letting a fix round grow.** The P7 slice went r1→r19 because each round answered the host's finding without re-reading the contract's scope; the last three rounds were arguably out of scope and became cards.

**What would make me more effective**

1. A tick that starts with one machine-readable state digest (heads, checks, verdicts, board counts, budget, lock health) and compares it to the previous tick's digest.
2. An obligation ledger keyed by PR: current obligation, owner, blocker, next action, superseded-by. Written by the coordinator, read at tick start.
3. Review requests and verdict posts as an out-of-band queue, so a 20-minute review never holds a tick.
4. Fail the *action* at the moment of the write, not the CI job afterwards, for the approval-ordering rule.
5. A one-page runbook for the three rituals I perform most often (freeze, re-pin, merge-up-then-review).
6. Alerts on *staleness* rather than on *failure*: "no new ledger row in 6 h" would have caught the ingest death on day one.

**What I would remove**

1. The nine-component surface where five components have never run. Every one of them is a claim of capability the factory does not have; they make the drift audit necessary.
2. The prose-only obligation trail. It grows 400 lines a day and is read only by grepping.
3. Re-measurement of unchanged state every 15 minutes.
4. The merge queue's refusal taxonomy as it stands: 61% of refusals are `merge_state_blocked`, which is the least informative bucket and buries the real refusals.
5. Duplicate checkouts backing different units — two bundlebees trees, one 19 commits behind, is a drift generator.

**What I would preserve at all costs**

1. **The append-only record, including the failures.** Every incident this campaign — the two lock leaks, the ingest death, the five storage-host refusals, the r1→r19 churn — is written down as it happened. It is the only reason the audit can be evidence-based. Never rewrite it to look clean.
2. **The frozen-contract + RED-before-GREEN discipline.** It is slow and it is the only thing that has made a host verdict mean something.
3. **The owner-gate boundary.** I have been annoyed by it twice today and it has been right both times.
4. **The lease.** Immutable, path-scoped, tamper-checked. It is the reason a fix round cannot quietly widen.
5. **The independent host review, even at 20 minutes a head.** It has caught real defects in every slice I have watched it review today, including one this tick where the code was correct and the *evidence* was not.

### s2 · three tasks traced end to end (comment 7419219379, 2026-12-04T17:37:40Z)

DONE — s2, three tasks traced end to end from records. Stage labels: **D** deterministic (a script does it, same input same output), **A** agent-driven (an LLM decides the content), **H** human-driven (owner types), **H\*** hybrid (agent drafts, owner decides). "Remembered" marks a step kept only by the coordinator's own notes.

**1 · A completed one — PERF-P1 (bundlebees#359, rails tick hardening)**

| Stage | What happened | Class | Remembered? |
|---|---|---|---|
| Package definition | PERF-P1 named in the performance package list, no contract yet | H | yes — the list lives in the campaign record, not in a registry |
| Contract cut | Contract `310cdc03`, RED `d900854a` on `red/perf-p1-rails-tick`, manifest collected at the RED | A + D (freeze/collect/hash are toolled; the AC text is agent-written) | no — hash-pinned |
| Approval | Owner line on #90, relayed by the outside reviewer | H | no |
| Lease | bundlebees#355, merged 2026-12-03T02:16Z | D (gate checks) + H (merge) | no |
| Dispatch | Attempt `att_4c12db18…` on `go:deepseek-v4.1-flash`, brief assembled by hand | A | **yes** — no brief is stored as the record of *why* those paths |
| Verify | Branch rebuilt deterministically, full suite in an isolated HOME/XDG, 241 pre-existing failures, 0 new | D | no |
| First review | Review `6164638813` at `76044ead`, CHANGES REQUESTED (three interleaving/double-DONE cases) | D (request/post) + external model | verdict is on the PR |
| Fix round | One commit `58afa44e`, +57/−44, one path, frozen tests untouched | A | brief again unrecorded |
| Second review | Review `6166277588` APPROVE at `58afa44e` | external | on the PR |
| Merge | `5dfb0c87`, 2026-12-03T08:40Z | H (owner/outside reviewer) | no |
| Close-out | Card `t_6b5b1bd1` done; follow-up card `t_c83da70e` opened for the uncovered rules | A | **yes** — the follow-up only exists as a card |

Manual steps that nothing enforces: the *choice* to cut a package at all; the decision that a finding is out of scope (made once by me, once by the owner); remembering that the five new rules are pinned not by the frozen tests but by direct probes; remembering that the brief's rationale is gone. **The critical unwritten rule:** `bundlebees verify` must run in a clean worktree with `--tests` passed explicitly; a lane that forgets it silently verifies nothing.

**2 · A multi-round one — PERF-P7 (ingest semantics, bundlebees#363)**

Nineteen contract cuts (`r1`…`r19`), because each round answered the host's finding without re-reading the contract's scope. Trace: contract cut (A) → owner/delegated approval line on #90 (H, or the outside reviewer under OR-0099) → freeze + lease PR (D) → owner merges the lease (H) → dispatch (A) → verify (D) → one host review (D + external model) → fix round as **one fast-forward commit on the leased branch** (A) → repeat. Landed: lease #361 merged 2026-12-04T09:04Z, baseline #364 merged 15:56Z (fixes `slop-lint` for the RED files), slice #363 open at `72609f21`, green on all twelve checks, blocked only by the carded out-of-scope finding. Two earlier slice branches (#365, #366) were built on superseded REDs and are superseded; `main` had to be merged into #363 with a merge commit rather than a rebase.

Determinism: freeze, hash, manifest, lease, tamper check, verify, CI are deterministic. Everything semantic — what the AC means, whether a finding is in scope, whether a new round is justified — is agent or owner. Manual steps: nineteen approvals; three re-cuts; the decision to stop at "last fix round"; the decision that blocker 1 becomes a card. Remembered: which of `r1`…`r19` is live (the record says, the repo does not mark superseded cuts); that #365/#366 are spent.

**3 · A blocked one — W4 (rizzstack#101, the manifest re-pin)**

Contract `d1461c41` frozen; lease #99 merged; slice #100 merged; the test-manifest collection was lost, so the gate cannot recompute the pin. #101 tries to repair it in place. Two structural blockers, both real and both outside code: (a) the gate has **no route** for repairing an already-approved contract — no lease kind names the branch, so `lease-tamper` refuses any edit; (b) `gitleaks` false-positives on test fingerprint fixtures and needs a scanner allowlist, which is a policy decision. Host review `6193266137` at `9bcd9ff5` refused to treat a delegation quoted in a PR body as an established route. So a two-line pin repair has been open for a day and is parked on the owner's side of OR-0099.

Determinism: the *repair* would be deterministic (re-freeze behind an identical oracle); the *permission* is human. Manual steps: choosing between repair-in-place, re-cut and re-pin; the allowlist decision. Remembered: that the original pin is unreproducible by construction, not lost by accident.

**Cross-cutting, and the honest summary.** The deterministic half of this factory is genuinely deterministic — freeze, hash, manifest, lease, tamper, verify, CI. The agent half is where every delay and every round of churn lives, and it is held together by my notes rather than by a state machine: approval lines in channel comments, superseded cuts marked only in prose, briefs that are not persisted, and follow-ups that exist only as cards. A new coordinator with no memory of this campaign could not continue it from the repos alone.
