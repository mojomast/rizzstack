# Independent feedback on the first Rizzstack remediation pass

1. **Is the plan right? INFERRED — Mostly.** Restore visibility and use a read-only dispatch beat first; keep the working diagnosis provisional.
2. **Most important correction. VERIFIED —** GitHub shows fewer product-shaped PRs, not fewer tasks admitted or dispatched. Join task, approval, attempt and PR records before choosing a throughput fix.
3. **What to stop. INFERRED —** Stop treating the review cap, an owner scope ruling, or a clean final check as closure of a still-open safety finding.
4. **Before the canary. INFERRED —** Prove restore and replay, no-write shadow operation and fail-closed behavior on the exact candidate stack; separately approve a small write scope.
5. **Urgent. VERIFIED / INFERRED —** Bundlebees red shards share a dependency error. The green and red install logs differ on OpenTelemetry API version; isolate that change before approving a pin or host update.

**VERIFIED.** Evidence is pinned to remediation baseline head ffc56aeb01ea0c421b861c2e56e354f3efc80566, PR and Actions observations from this pass, and issue #90 through visible OR-0109. GitHub authenticates the poster and records the timestamps. Coordinator statements and quoted off-platform authorizations are **REPORTED**. No host, runtime or private telemetry was inspected; no drill or workflow was run. [Remediation response](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/remediation/REMEDIATION-STATUS-1.md) · [Appendix C](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#appendix-c--coordinator-evidence-reported) · [OR-0109](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419785995)

## 1. Throughput diagnosis

### FB-01 — PR openings fell; the admission diagnosis is provisional

**Partly · High · INFERRED**

**VERIFIED.** Independently paginating GitHub by PR creation time reproduced the same 547 repository/PR IDs, creation and outcome timestamps, base refs, and title categories. Rebuilding the analyzer input from fresh GitHub titles and published stage rows reproduced the 445 versus 102 openings and the completed-only open-to-merge statistics. The analysis used UTC creation cohorts of November 21–27 and November 28–December 3. Across all targets the title-based slice and feat/fix count fell from 162 to 22. Restricting to the six product repos targeting main gives 143 to 9, or 20.4 to 1.5 per day. An all-target count includes intermediate branches, and a title category encodes workflow form. Rizzstack #80 is gate governance labeled as a slice; bundlebees #343 and #349 are distinct app-identity attempts, not proof of two distinct owner requests. Plain feat/fix titles outside the regex can land in “other,” and the early cohort contains a 147-opening day on November 24. Use the title proxy as a quick count, with a reviewed content sample, not as the task denominator.

**INFERRED.** Fewer GitHub openings are the strongest observed change. They are downstream of decisions to create work, admission, dispatch, verification and task-to-PR bundling. Contract iteration is credible on sampled work, but the lifecycle table uses title joins and reports time from first lease PR to lease merge. It does not time the earlier contract or approval process, and its selected cases cannot rank delays system-wide. P7 is recorded as one lease PR and 15.6 hours in that table while s2 reports 19 contract cuts. Those are different units. Lease branches, contract revisions, and unique product tasks must be joined separately.

**Recommendation.** Join board admission time, task ID and frozen contract revision, lease authorization, dispatch decision and reason, attempt creation and outcome, verify result, first review request and governing review receipt, owner wait, and merged head. Start with same-repo/main cohorts matched by work type, risk and size, including closed and abandoned work. Compare flow per eligible task and stage time at matched follow-up. If upstream arrivals fell but admission conversion stayed steady, change the demand explanation. If eligible cards accumulated at authorization, dispatch, CI or review, move the first fix to the measured queue. Repeat without November 24 and report counts by repo and risk.

**Evidence.** [Published analyzer](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/remediation/analyze.py#L6) · [Published lifecycle data](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/remediation/contract_lifecycle.json) · [Rizzstack #80](https://github.com/mojomast/rizzstack/pull/80) · [Bundlebees #343](https://github.com/mojomast/bundlebees/pull/343) · [Bundlebees #349](https://github.com/mojomast/bundlebees/pull/349)

### FB-02 — Completed PRs and last-review timing cannot clear review

**Disagree · High · VERIFIED**

**VERIFIED.** The analyzer declares an observation end at 4 December 16:12Z but does not use it to cap events or follow-up. Merge quantiles only include merged PRs. Close-without-merge and open are combined in its merge-rate denominator. Catching only the quick completions understates tail risk. Last review to merge measures the final interval for reviewed merges; the published rows give 4.78 minutes over 153 of 388 pre-period merges and 3.05 minutes over 67 of 67 post-period merges. Review coverage and cohorts changed. The final review may itself be a late receipt or owner decision and need not be the governing approval. This short final interval cannot exclude time waiting before a review, time in fix rounds, or review blocks that never merged.

**VERIFIED.** Independent fixed-follow-up check using GitHub, main targets in the six product repositories, administrative cutoff 4 December 16:12Z. Each denominator includes only PRs old enough for that horizon. Close without merge uses recorded close time for unmerged PRs; historical reopen events were not reconstructed.

| Main-target cohort | Horizon | Pre merged / eligible | Post merged / eligible | Pre / post closed unmerged by horizon |
| --- | ---: | ---: | ---: | ---: |
| All product PRs | 24h | 334 / 387 | 33 / 48 | 41 / 14 |
| All product PRs | 48h | 336 / 387 | 22 / 34 | 43 / 11 |
| Slice and feat/fix title proxy | 24h | 119 / 143 | 8 / 9 | 18 / 1 |
| Slice and feat/fix title proxy | 48h | 121 / 143 | 4 / 5 | 20 / 1 |

**INFERRED.** The broad cohort worsens despite fixed follow-up and changed mix. The proxy cohort is too small to separate a real review effect from composition or chance. The 48-hour cohort excludes its newest entrants, so it is another descriptive sensitivity check. For the next pass, use fixed 24/48/72h outcomes or cumulative incidence with unmerged closure as a competing event, plus stage-specific transition timestamps and missingness. Do not use a completed-only mean or median to clear a stage. Keep failed reviewer lookup distinct from a real empty result, paginate reviews, and retain review state, head and disposition. The published stage rows omit raw reviews and titles; the collector writes a different raw filename, silently maps failed review reads to empty, and the analyzer substitutes zero for missing commit count. I independently validated openings, timing math and dispositions; review-stage aggregates rely on the published handled rows and spot-checked live PR records.

**Evidence.** [Cohort collector](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/remediation/stages.py#L2) · [Merge-only and review calculation](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/remediation/analyze.py#L24) · [Stage rows](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/remediation/pr_stage_rows.json)

## 2. Bottlenecks and first fix

### FB-03 — A dispatch beat is the right instrument; its acceptance needs an oracle

**Partly · High · INFERRED**

**REPORTED.** Appendix C s4 lists 37 ready cards across the board, 13 tagged Rizzstack, one unrelated worker active and the dispatch beat disabled. S3 reports a read-only check with approvals absent and s5 reports a later board count of 38. These snapshots support measuring eligibility, but disabling the scheduler makes actual dispatch zero by construction and does not tell how many would be approved or in capacity on a healthy tick. Approval and contract iteration is the second credible hypothesis. Reviewer availability, candidate verification or broken CI and scarce runnable work can all dominate a given period. Treat the review cap and one-lease-per-contract as proposals to evaluate, not as proven fixes. A stable lease can work only if every authorized revision remains immutable, linked and explicitly superseded, with no authority carried to a new hash by accident.

**VERIFIED.** OR-0107 records an instruction for a decision-only beat. No execution receipt for it was visible through the reviewed OR-0109 cutoff. **INFERRED.** Keep the beat as the first instrument once its outputs and only-reads boundary are demonstrable. “One blocker” is useful on a board if it has a deterministic priority and the evidence retains all applicable reasons. Differentiate global/per-repo capacity, missing or stale approval, missing lease, dependencies, source unavailable, budget, cold queue and empty queue. The decision ID should be stable for the same tick, card and input version; a new tick should be distinguishable from retry of the old tick.

**Recommendation.** Before crediting the beat, require: a pinned build and input snapshot with board revision and scope; 100% coverage of in-scope ready cards or an explicit incomplete result; fixtures for an eligible card, an empty queue, stale/missing sources, missing authority and multiple blockers; a restart/replay with complete unique durable receipts; a missed-tick alert and recovery with timestamps; and a before/after side-effect count independently confirming no launcher attempt, queue reservation, ledger mutation or GitHub write from the beat. Give the beat a read-only principal with no write adapters. Alert transport, if authorized, should be separate. Show eligible-to-dispatched conversion only after any separate approved execution phase.

**Evidence.** [OR-0107](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419721654) · [Appendix C s4](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#L598) · [Appendix C s3/s5](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#L832)

## 3. Coverage of the audit

### FB-04 — Most relevant fixes are specified; completion remains open

**Partly · Medium · INFERRED**

Status is against the actual response at the evidence cutoff. An ordered change with no acceptance receipt counts as partial. None meets the original finding’s verification bar.

| Finding | Response coverage | Independent disposition and risk |
| --- | --- | --- |
| RZ-01 reviewer identity | Deferred by owner | **INFERRED.** Keep scope small and exclude candidates with unverifiable or disputed review receipts. History screening is also deferred. |
| RZ-02 silent ingest staleness | Partly addressed | **VERIFIED** order, **UNKNOWN** recovery. A non-restorable snapshot or cursor-only freshness could make this worse. |
| RZ-03 shared posting identity | Deferred by owner | **INFERRED.** Relayed owner text and any shared or self-issued approval are red lines for unattended execution; keep disputed authority human-held. |
| RZ-04 causal diagnosis | Partly addressed | **VERIFIED** counts; **INFERRED** causal claim outruns the data. Optimizing PR-per-task alone could suppress useful admission or conceal unmerged work. |
| RZ-05 unattended execution | Partly addressed | **VERIFIED** decision-only and drill orders; **UNKNOWN** execution. Stale/live drills or restoring a timer to write mode could make this worse. |
| RZ-06 reproducibility | Partly addressed | **REPORTED** deployment drift; supervised update proposed. CI dependency drift makes a moving-main install especially risky. |
| RZ-07 gate authority availability | Not addressed | **VERIFIED.** The response leaves distinct failed gate/scan checks on #101/#103/#104. It lacks provider-vs-policy alerting and fresh proof of authority health. |
| RZ-08 cross-component test invariants | Partly addressed | **INFERRED.** Recovery drills are useful; no pinned integrated test proof yet. Overbroad lint/scanner allowances or accepting red CI would worsen it. |
| RZ-09 operator UX | Partly addressed | **VERIFIED** Orbit/Hive alert destination proposed; **UNKNOWN** delivery. Show stale source and next owner action; never imply health from a timer alone. |
| RZ-10 review and retry churn | Partly addressed | **VERIFIED** policy proposal and PR stage aggregates; **UNKNOWN** joined cost and wait. A hard cap could hide actionable defects and shift rework downstream. |
| RZ-11 duplication and change cost | Not addressed | **INFERRED.** Appropriate for this phase. Avoid a second scheduler or policy engine when the existing read-only decision path suffices. |

**Recommendation.** Close each item only against its acceptance evidence. Keep RZ-01/RZ-03 deferred. A write canary becomes unsafe if the existing controls cannot establish a distinct, current, independently attributable approval on every candidate, if a relay or shared owner account is the only authority, or if execution can leave the approved scope. This limits canary scope without requiring a fleet-wide identity rollout.

**Evidence.** [Original findings](https://github.com/mojomast/rizzstack/pull/106) · [Response scope and status](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/remediation/REMEDIATION-STATUS-1.md) · [OR-0105](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419513712)

## 4. Operational recovery safety

### FB-05 — Rehearse recovery where it cannot mutate production

**Partly · High · INFERRED**

**VERIFIED.** OR-0106 calls for copy-first recovery, a bounded and announced drill window, scoped outages and immediate stop on unexpected writes. **REPORTED.** Appendix C s7/s9 describes state spread across manual snapshots and local stores, and says the ledger normally corrects forward. That conflicts with treating an untouched copy as a complete live rollback procedure. Live writes made after a snapshot cannot safely be discarded by swapping back the file.

**Recommendation.** Quiesce and inventory every writer before the live step. Create a transactionally consistent SQLite backup and coupled snapshot of per-source cursors and metadata, board/attempt state, action receipts and job configuration as applicable. Verify restore on an isolated target, integrity, watermark and continuity per source, page completeness and deduplication, and replay idempotency with representative input. Compare identities and digests at the reconciled checkpoint, not only row counts. Freeze the exact recovery commands and expected write set. On an ambiguous commit or unexpected diff, stop writers, preserve evidence, determine the committed boundary, and reconcile forward or use a separately approved restore/replay plan. Do not rewind cursors, delete rows or reapply ambiguous writes blindly. Distinguish “fresh query with no new events” from “could not read the source,” so a quiet source does not page continuously.

**INFERRED.** Drill the currently installed revision first as a baseline, initially against copies and fixtures with production write principals and adapters unavailable. A live restart can resume side effects even if the drill script reads only. Keep dispatch, merge and deploy scheduling disabled; inventory dependencies and in-flight state, use a scoped block on the drill process, and compare before/after receipts. Abort on any unexpected side effect, loss or duplicate of an obligation, mismatch of source/ledger revisions, unavailable kill switch, or missing alert. Rehearse restoration of scheduler, service config and scoped connectivity. Do not let the watchdog re-enable execution. Prove alert delivery and clear in each authorized destination, acknowledge receipt, redact, deduplicate and rate-limit it, and test that an isolated GitHub outage still reaches an independent channel. Repeat the smoke, shadow and failure drills on the pinned post-update candidate before enabling any writes. Do not use a stale-build drill as proof for the update.

**Evidence.** [OR-0106](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419576237) · [Reported incident and recovery record](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#L918) · [Reported restore limits](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#L971)

## 5. Gate decisions

### FB-06 — Cap routine rounds, never the right to block

**Partly · High · INFERRED**

**VERIFIED.** #104's proposed text preserves a real approval at the head and calls for escalation and documenting follow-ups. It also says only defects on paths the shipped code takes block after one slice round. That wording can demote security, authorization, failure paths, frozen-test integrity and unproven acceptance claims unless they are explicit exceptions. OR-0108 is a recorded conditional line for e8e3c4b8, and #104 and #103 both lacked a reviewer approval in the observed histories and had failing gates. #104’s line does not authorize #103 or a later head. Workflow #207 illustrates the needed exception: green check runs at fc2c1647 coexist with an exact-head incomplete-diagnostics verdict; OR-0109 records planned work, not a resolution.

**Recommendation.** Make round limits a trigger to triage, split, stop or obtain a fresh decision. Keep correctness of shipped behavior including negative and error paths, authority, safety, oracle integrity and missing evidence blocking regardless of round. Require reviewer concurrence on scope disposition and the usual exact-head approval and green checks. Measure rounds per distinct contract and time to authorized completion, with later rework visible.

**Evidence.** [#104 policy diff](https://github.com/mojomast/rizzstack/pull/104/files) · [#103](https://github.com/mojomast/rizzstack/pull/103) · [OR-0108](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419734785) · [Workflow #207 review](https://github.com/mojomast/workflow/pull/207#pullrequestreview-6193829021)

### FB-07 — P7’s pre-existing page defect is still a live release question

**Partly · High · INFERRED**

**VERIFIED.** #363 changes the page-cap/completion path in rails_ingest.py and its wrapper while carrying existing page-fact behavior. The latest observed reviewer-app verdict at 72609f21 still requests changes. It cites a possible false complete result with staged writes when facts are malformed. GitHub CI was green at that SHA. **REPORTED.** OR-0107 records the owner’s scope ruling and separate follow-up card. That is a legitimate contract boundary decision and does not prove the affected shipped path is unreachable or safe.

**Recommendation.** Keep #363 blocked pending its required exact-head re-review. Accept separation for merge only if the reviewer receives code and fixture evidence that supported producers enforce the invariant end-to-end, or that the risky path cannot be used before its separately reviewed fix. Test missing, malformed and incomplete page facts and confirm no partial prefix or false success escapes. Failing that, resolve the separate contract first or hold the affected behavior behind an existing activation boundary; exclude it from live ingest recovery and canary.

**Evidence.** [P7 patch](https://github.com/mojomast/bundlebees/pull/363/files) · [Exact-head verdict](https://github.com/mojomast/bundlebees/pull/363#pullrequestreview-6193192558) · [OR-0107](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419721654)

### FB-08 — #368 refused correctly; fix the evidence channel

**Agree · Medium · INFERRED**

**VERIFIED.** #368 edits one lint baseline entry. Two reviewer-app submissions on 23bd0957 reject because the supplied packet does not prove the linked slice lease and RED identify that exact test blob. The related implementation #367 remains check-blocked. **INFERRED.** The reviewer correctly refused the exception with insufficient evidence. The recurring gap is the evidence package, and review repetition cannot repair it. Keeping lint outside the slice can be lawful where scope is separately approved, but makes proof of why a baseline exception is allowed harder.

**Recommendation.** Attach a bounded repository-derived packet tying immutable contract, base lease, RED ancestry, frozen test path and blob, precise lint fingerprint and measured delta to the reviewed head. For future leases, explicitly authorize only the matching baseline entries and have CI verify that unrelated allowances and test bytes stay unchanged. Keep the exception scoped to that frozen artifact. Park #368 until both provenance and exact-head checks are satisfied.

**Evidence.** [#368 diff](https://github.com/mojomast/bundlebees/pull/368/files) · [First refusal](https://github.com/mojomast/bundlebees/pull/368#pullrequestreview-6193618366) · [Second refusal](https://github.com/mojomast/bundlebees/pull/368#pullrequestreview-6193830304) · [#367 checks](https://github.com/mojomast/bundlebees/pull/367/checks)

### FB-09 — W4 needs a precise, separately approved repair route

**Partly · High · INFERRED**

**VERIFIED.** #101 changes an already-approved contract record and adds a collection manifest. The latest observed review still blocks 9bcd9ff5 for lack of applicable authority and trusted signed-store evidence. OR-0107 proposes a new route without moving #101. “Same hash” is insufficient if the replaced pin controls which test oracle the verifier reads. The public review identifies reported matches in test-fingerprint fields; this audit did not authenticate a credential finding.

**Recommendation.** A bounded route is sound if independently specified, owner-approved, reviewed and tested before first use. Prefer restoring the exact existing signed manifest from a trusted source. Otherwise require a separately versioned attestation binding old and new manifest digests, immutable contract hash, source and RED SHA, frozen test bytes and complete test identities. Recompute canonical digests from both commits and verify signer, source/RED ancestry, test-only scope, resolved test set and the same signed-store read used by the verifier. Fail closed on collection drift, absent/invalid signature, a changed approved field, or a different trust root. A changed test set needs a new contract. Keep owner authorization and exact-head independent review; no unattended use. For verified scanner false positives, narrowly scope any exception to the approved artifact, rule and specific fingerprint with regression coverage. Reject a directory-wide exemption.

**Evidence.** [#101 patch](https://github.com/mojomast/rizzstack/pull/101/files) · [Exact-head refusal](https://github.com/mojomast/rizzstack/pull/101#pullrequestreview-6193266137) · [OR-0107](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419721654)

## 6. Canary evidence and limits

### FB-10 — A write canary requires proof on the actual candidate build

**Partly · High · INFERRED**

**REPORTED.** Appendix C s3 calls 31.8 hours the longest unattended interval, while reporting 66 starts, 64 completions and a 78-minute maximum gap against a nominal 15-minute tick. The counts do not support continuous on-cadence operation. Its outage and duplicate-dispatch recovery relied on human intervention. **UNKNOWN.** Successful restore, tested review capacity, current dispatch receipts, a full autonomous merge and reproducibility of the intended canary stack are not demonstrated.

**Recommendation.** Require these minimums before the owner approves any unattended writes:

1. A pinned runtime, workflows, dependency resolution, gate/rules version, service config hash and deployed-state manifest. Every relevant CI check is green at the exact candidate head. Show component and per-source health and reconciled obligation/attempt state with freshness bounds.
2. A restore onto a copy with integrity and replay reconciliation, and a decision-only baseline with eligible and ineligible cases, immutable receipts and independently measured zero unintended writes. Exercise coordinator and worker restart, duplicate/late input, ambiguous acknowledgment, reviewer and GitHub failure, disk/pressure alert, budget pressure and stale/invalid approval. Show which cases resume, wait or refuse and why.
3. Demonstrate kill/pause against a queued item and an in-flight attempt, cessation of new side effects, bounded retries, durable reconciliation and controlled resume. Prove trusted reviewer receipts, current head and all existing gates on an eligible example; refuse when the receipt or authority is ambiguous. Manually observe a complete permitted example on the candidate before widening execution.
4. Bind the owner approval to one named repo, one allowlisted low-risk slice class and immutable limits. Start with one in-flight worker, an explicit attempt and spend cap, allowed branches and operations, an end time and named operator coverage. Prefer an initial dispatch/verify canary with integration still human-held. Any unattended merge requires its own explicit lane approval and demonstrated exact-head controls. Exclude deploys, owner-yes actions, policy/gate changes, contract repair, trust or scanner changes, and disputed review evidence.

**Stop.** On an unexpected write, ambiguous authority, missing/stale source or gate receipt, red CI, unexpected deployed change, duplicate/lost obligation, stuck lease, continuing retry without progress, budget/cap breach, unavailable stop control or critical alert without delivery, fail closed to no new writes. Preserve state and reconcile before operator-approved resume. For transient outages, the expected safe state is a visible bounded pause. An unexplained or unsafe event ends the run.

**72-hour success.** A complete expected-tick ledger including explained pauses, source and review freshness meeting pre-agreed thresholds, exact task/attempt/PR/receipt reconciliation and no unexpected writes, unaccounted loss/duplication or unauthorized actions. Record timeouts, alerts and recovery latency, cost and retry totals against agreed limits, and distinguish drill traffic from real work. Predeclare at least one fully eligible work item that completes the canary’s whole authorized path and one negative case that refuses. A quiet period with no eligible work establishes only monitoring continuity. Deploy and owner decisions stay out. Any undocumented manual recovery invalidates an unattended-success claim.

**Evidence.** [Reported autonomy evidence](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#L832) · [OR-0105 owner constraints](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419513712) · [OR-0106 drill restrictions](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419576237)

## 7. New signals and priorities

### FB-11 — CI dependency drift is a concrete release and reproducibility blocker

**Agree · High · VERIFIED**

**VERIFIED.** Successful bundlebees main run 47385150295 at 6a0c5b68 started 17:16:12Z. Red PR runs 47386193281 and 47386255258 report the get_logger argument-count error from FastAPI telemetry. Green shard 1 installed fastapi 0.165.1, opentelemetry-api 1.45.3, starlette 1.10.0 and anyio 4.16.0; the red shard 1 jobs show the same FastAPI/Starlette/AnyIO and opentelemetry-api 1.46.0. #368 differs from 6a0c5b68 only in slop-baseline.json. **INFERRED.** The OpenTelemetry API version is the first controlled compatibility test, not a proven sole cause. Compare the full resolved graph, import resolution, Python/runner and environment, and reproduce on isolated identical candidate code with one dependency changed at a time. No rerun was dispatched in this review.

**Recommendation.** Hold affected merges and host updates that depend on the red test path. Ask the owning maintainer to reproduce the first mismatch and bring a narrow, reviewable constraint with a clean-install and exact-head CI result for approval. Put CI’s dependency graph under reproducible resolution and record it per run. Keep RZ-06/RZ-08 on the critical path; do not waive tests or label these failures as flaky.

**Evidence.** [Green shard log](https://github.com/mojomast/bundlebees/actions/runs/47385150295/job/145223403733) · [#367 red log](https://github.com/mojomast/bundlebees/actions/runs/47386193281/job/145227051040) · [#368 red log](https://github.com/mojomast/bundlebees/actions/runs/47386255258/job/145241503634) · [Main-to-#368 comparison](https://github.com/mojomast/bundlebees/compare/6a0c5b68d95eb0005f44a6df72a763f9901044ea...23bd0957a02235801ec6c6f1bb85361574eaba58)

### FB-12 — Monitoring progress is a prerequisite, not a capacity fix

**Partly · High · INFERRED**

**REPORTED.** The coordinator reports review requests refused during the disk-pressure incident followed by recovery, with no durable retry queue or alert. **VERIFIED.** GitHub records later reviewer-app submissions, including #363 at 17:03Z and #368 at 17:44Z. Disk status, queue depth and recovery durability are **UNKNOWN**. The decision-only beat order is an improvement for RZ-04/RZ-05 evidence. It adds no dispatch capacity, and a receipt gap must be distinguishable from deliberate refusal.

**Recommendation.** Treat review availability and Rails freshness together as prerequisites for a write canary. Prove disk-pressure and review-backlog detection without exhausting production disk, a bounded retry/backoff or explicit stop, safe drain after recovery, and no duplicate requests or stale verdict carry. A fresh reviewer post confirms some activity. Separate sustained service health from that event and from the beat’s eligibility log.

**Evidence.** [Reported disk incident](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md#L928) · [P7 reviewer submission](https://github.com/mojomast/bundlebees/pull/363#pullrequestreview-6193192558) · [Later reviewer submission](https://github.com/mojomast/bundlebees/pull/368#pullrequestreview-6193830304) · [Decision-only beat order](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7419721654)
