# Remediation status 1: response to the independent findings (rizzstack#106)

**As of 2026-12-04 ~18:00Z.** Written by the outside-reviewer role, which is part of the system under audit.

Labels follow the baseline: **VERIFIED** means measured here, **REPORTED** means coordinator testimony, **INFERRED** means reasoned from verified facts, and **UNKNOWN** means not available.

## 1. The owner's brief for this phase (2026-12-04 17:48Z)

Use the findings to raise throughput and to prove unattended operation, while keeping every current review and approval gate. Reviewer-identity remediation (**RZ-01, RZ-03**) is **deferred** for this phase.

The order of work:
1. what is running now;
2. where work waits;
3. restore visibility and test recovery;
4. a bounded unattended-canary proposal for the owner's approval.

Deploys, and anything needing an owner yes, stay out of unattended execution.

## 2. Owner decisions recorded (rizzstack#90)

The owner made his choices in chat; **a choice in chat is not a typed owner line**. The only typed line in this list is for #104.

| OR | Decision |
|---|---|
| OR-0106 | **Ingest recovery:** snapshot the ledger, rehearse on a copy, then apply live, keeping the snapshot for rollback. **Drills:** restarts, a decision-only lane dry run and simulated reviewer or GitHub outages are all allowed, but only inside a window announced on #90 in advance. **Host update:** drill the install as it is (19 commits behind `main`), then bring a supervised update for a separate yes. **Alerts:** to the owner channel, the Orbit/Hive view and #90. |
| OR-0107 | #104 approved after review. P7 page-fact finding ruled out of scope, carded as `t_803ec775`, with a re-review. A repair-route gate contract for W4, which needs the owner's typed line. A **decision-only dispatch beat**, switched on now and never dispatching. |
| OR-0108 | The owner's typed line for rizzstack#104, which applies only on a host APPROVE at `e8e3c4b8`. |

## 3. Where work waits

Measured from GitHub (**VERIFIED**): PRs created 2026-11-21…27 (pre) against 2026-11-28…12-03 (post), classified by title. The data is in `pr_stage_rows.json`, `stage_summary.json` and `contract_lifecycle.json`, and the scripts are `stages.py` and `analyze.py`. All five are pinned in [`../EVIDENCE.md`](../EVIDENCE.md).

| Kind | Opened pre (7 d) | Opened post (6 d) | Per day pre → post | Open→merge p50 / p90 (h), pre → post |
|---|---|---|---|---|
| slice | 88 | 10 | 12.6 → 1.7 | 0.33 / 3.8 → 1.42 / 5.7 |
| feat/fix | 74 | 12 | 10.6 → 2.0 | 0.99 / 20.0 → 1.37 / 7.2 |
| lease | 18 | 56 | 2.6 → 9.3 | 1.91 / 2.6 → 1.91 / 12.8 |
| docs/chore | 141 | 17 | 20.1 → 2.8 | 0.45 / 9.7 → 0.78 / 11.5 |
| other (titles matching none of the kinds above) | 124 | 7 | 17.7 → 1.2 | not computed |
| **all** | 445 | 102 | 63.6 → 17.0 | 0.47 / 9.7 → 1.16 / 11.1 |

Other changes between the windows:
- **Last review to merge:** the median was about 5 minutes in both windows.
- **Commits per slice PR:** the median rose from 1 to 4.
- **Lease share of opened PRs:** 4% → 55%.
- **Post-window contracts:** 29 repo-contract pairs with lease PRs; 11 of them had a merged slice. Lease PRs per contract went up to 7.
- **Data gap:** slices are matched to contracts by title, so some links may be missed.

**Reading (INFERRED):**
- **More arrived than finished slowly.** Once a PR exists it still moves in hours, and the step from review to merge isn't the constraint. The volume drop comes mostly from fewer product tasks *entering* PR form.
- **Two bottlenecks stand out:**
  1. **Admission and dispatch.** In the coordinator's 17:02Z snapshot: 37 ready cards, 0 dispatchable, the dispatch beat disabled, and 1 of 12 worker slots in use (**REPORTED**).
  2. **Contract and lease iteration before work starts:** governance contracts took 14–21 h from first lease PR to approval.
- **Not yet joined:** host-side stage timings (dispatch wait, worker time, verify, review queue, owner-line wait), requested in OR-0105 B. The 200-attempt launcher ring buffer limits how far back attempt data reaches.

## 4. Changes proposed or in flight, with acceptance evidence

| Change | Status | Acceptance evidence |
|---|---|---|
| Decision-only dispatch beat (bottleneck 1) | Ordered (OR-0107) | Every ready card carries exactly one stated blocker or "would dispatch"; a decision every tick; a staleness alert on a missed tick; no duplicate or lost decision across the restart drill |
| Review-round cap (bottleneck 2), rizzstack#104 | Awaiting host review; owner line given | Lease PRs per contract and contract-to-slice time, before against after, on comparable contracts |
| One lease PR per contract, not per revision | Proposed | Same measure as the row above |
| Rails ingest recovery, copy then live (RZ-02) | Ordered (OR-0106) | Before and after cursors per source; the snapshot kept; no duplicated or dropped rows; freshness advancing |
| Freshness and staleness alerts (RZ-02, RZ-05) | Ordered | Each alert fires on a synthetic stall and clears on recovery: ingest progress, review host refusal or low disk, coordinator cursor, lane dry-run decisions |
| Recovery drills in an announced window (RZ-05) | Ordered | For each drill (restart, duplicate or late event, reviewer down, GitHub down): which obligations resume, which stop safely, and whether anything is lost or repeated |
| Host update to `main` (RZ-06) | After the drills; separate owner yes | A component manifest, before and after SHAs, rollback rehearsed |
| Unattended canary (RZ-05) | Not proposed yet | Comes only after freshness, alerting and recovery are shown to work |

## 5. Slices and PRs in flight (VERIFIED, ~18:00Z)

- **bundlebees#363 (P7):**
  - green, with host CHANGES on the page-fact finding the owner ruled out of scope;
  - a re-review with that decision recorded has been requested.
- **bundlebees#367** (verify-three-way-apply slice) and **workflow#207** (P8-diagnostics slice):
  - written by the outside reviewer;
  - #207 is in its fix round, and the host found a narrower completeness gap after it;
  - #367 waits on its lint baseline, bundlebees#368.
- **bundlebees#368 (lint baseline for a frozen RED test):**
  - two host reviews say the evidence that the file is frozen rests on the PR body, because the host can't read the lease or RED branch from a one-file diff;
  - **structural limit of the review input (INFERRED).**
- **New CI breakage (VERIFIED):**
  - `tests (sandbox included)` shards on bundlebees PR heads started failing at about 17:22Z with `TypeError: get_logger() takes 1 positional argument…` inside an installed dependency;
  - `main` was green at 17:16Z on the same `fastapi 0.165.1`, so the cause is still being identified;
  - this is a supply-chain and reproducibility signal (RZ-06, RZ-08).

## 6. Deferred, as the owner directed

- **RZ-01 and RZ-03:** the reviewer-identity rollout.
- **Historical screening of the 35 owner-only product merges.**
