# Independent Rizzstack audit

**4 December 2026 · Seven public repositories · Documentation only**

## Executive summary

Rizzstack has a real contract, worker, verification and review pipeline. GitHub shows successful integration and distinct coordinator and reviewer accounts in use. Reviewer identity enforcement is still inconsistent, and the available evidence does not support treating the factory as ready for unattended engineering or deployment.

1. **Roll out the authenticated reviewer gate everywhere.** All six product repositories carried the same older gate. In the seven-day sample, 35 of 51 product merges had review submissions solely from the owner account. Screen the landed diffs, starting with changes to controls and deployment.
2. **Restore Rails freshness and make review availability observable.** The coordinator reported five days of failed ingest while the timer displayed active. GitHub shows fresh review submissions after a reported disk incident, but sustained recovery is unverified.
3. **Keep unattended writes gated.** The coordinator reported disabled dispatch and auto-merge jobs, a stalled merge-lane dry run, and no dispatchable ready cards in its snapshot. Obtain current state, demonstrate recovery, and require a bounded, separately authorized canary.
4. **Measure admissions, backlog and stage delays together.** The median fell from 46 to 12 main-target merges per full UTC day across the selected periods, while median PR openings fell from 53 to 17.5. Governance, work mix and admission changed together. The data cannot identify their separate effects.
5. **Make the runtime reproducible and visible.** Pin the installed stack, record what is enabled and when it last succeeded, rehearse a clean install and restore, and put blocked reasons and next actions in the operator view.

## Evidence and scope

**VERIFIED** means this audit independently observed public code or GitHub records. **REPORTED** identifies testimony from the coordinator or baseline authors, even when GitHub authenticates the posting account. **INFERRED** identifies an interpretation. **UNKNOWN** identifies missing evidence. **NOT IMPLEMENTED** is used only where bounded source or deployment evidence supports that conclusion. Source links target pinned commits where practical.

The initial PR #105 head was 6c14b13acfb287e4a7f77cc40666965479342734, with two commits. The original evidence commit was a46248f32acaaddeee581efa3f5d0607d51a8a4f. The branch moved during this audit. Commit b244292e385f9302c53222bf2e936d99ff80e3b8 added the coordinator’s s4 report and 3dab0e1051fb5d9af98f145098e03c1bc25bf692 labeled the two new incidents as reported. Supplemental issue comments supplied s1 and a merge-lane report. The audit uses the dates and SHAs for the observations it cites. An s1 measurement time stated in the body is later than GitHub’s post timestamp, so its timing needs operator reconciliation. [PR #105 commits](https://github.com/mojomast/rizzstack/pull/105/commits) · [s4](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418350243) · [s1](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418390464) · [OR-0097 reply](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418419496)

## Findings

### RZ-01 — Reviewer identity is enforced unevenly

**High · Governance · VERIFIED · M · Blocks autonomy**

All six product copies of .github/scripts/lease_tamper.py had identical SHA-256 values (C5F450E15D7DCC759F970F9D961DC33B870197D44CDB0A4CF17652628A950157 for the working-tree bytes). The umbrella file differed by 228 diff lines (226 added to the umbrella, two removed relative to the product copy). The umbrella gate binds independent approval to the reviewer app and owner-form approval to the owner login. The product parser checks review state and text, and its approval selector checks the GitHub review commit and any SHA named in the text. Its allow path lacks the login check. Product gates still distinguish owner-form approval, honor decisive rejections and enforce exact-head or constrained base-merge carry-forward where applicable. Their frozen base lease and path checks are separate safeguards.

Of 51 product merges, 35 had only owner-account reviews before merge, all with an independently worded approval. Eleven had a reviewer-app independently worded approval on the final PR head. Forty had no recognized reviewer-app independent approval under this audit’s first-line classification, including the 35 owner-only records. These figures establish posting provenance. The identity behind a relay, which verdict governed a specific merge, and applicability of carry-forward require the merge-time gate receipt and the reviewed diff. The history does not establish unauthorized merges.

**Recommendation.** Ship one pinned gate implementation with compatibility and drift checks. Verify review and owner identity, wrong-head and rejection handling, qualified carry-forward, protected-path treatment and frozen lease scope in each repository. Screen all 51 records and independently re-review control-sensitive changes where the historical receipt cannot establish reviewer provenance. Keep a disposition for the remainder.

**Evidence.** [Umbrella identity and selector](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/.github/scripts/lease_tamper.py#L330) · [Product selector](https://github.com/mojomast/workflow/blob/428674cbcf162cac4cff69e048950be63b03a9bb/.github/scripts/lease_tamper.py#L383) · [Per-PR review IDs and SHAs](https://github.com/mojomast/rizzstack/blob/7af69443cd699de1ab3ca4b432d9eaaf2b6e456f/docs/audit/2026-12-04-findings/findings.json)

### RZ-02 — Scheduler liveness hid stale operational data

**High · Operations · REPORTED · M · Blocks autonomy**

The coordinator reported 288 failed Rails ingest runs in three days, failures beginning 29 November at 21:00Z, one stalled source cursor and an active timer. It reported no alert and a stopped merge-lane dry-run log since 28 November at 14:05Z. The source gap and actual alert delivery were not measured independently. Public source implements fail-closed ingestion and exposes structured failure outcomes. A timer or service being active describes scheduling or process state. Operators need last successful source progress to establish freshness.

**Recommendation.** Preserve the current ledger, identify the source gap, and recover with bounded, idempotent reconciliation. Expose last successful ingest and per-source freshness in the existing operational view. Prove the alert triggers on stalled progress and exercise repeated delivery and recovery on a sanitized copy.

**Evidence.** [Coordinator snapshot](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418350243) · [Merge-lane report](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418419496) · [Rails documentation](https://github.com/mojomast/bundlebees/blob/cb8ba67d499d7afad4453a64a6c6af83e1e72aa7/docs/RAILS.md)

### RZ-03 — Shared posting identity limits authorization provenance

**High · Security and authorization · VERIFIED · M · Blocks autonomy**

The owner account published delegations and reported relaying typed owner text. The same login appears on independently worded reviews. GitHub authenticates the posting account. It cannot distinguish an owner, a relay or an agent sharing that account. The identity policy documents separate app responsibilities. The active main rulesets across all seven repos require PRs and named GitHub Actions checks, with no bypass actors listed in the returned rulesets and native approving-review count zero. This puts custom gate correctness on the critical path. Actual app installations, effective permission grants, token custody and off-GitHub delegation records were not inspected.

Frozen contracts, reviewed test manifests, lease scope, review evidence, owner authorization and deployment authority are separate controls. The gate resolves the base lease, validates contract content and checks scope and protected paths. Merge lane v5 has separate checks for provenance, scope and green checks. Signed preauthorization is specified with a narrow scope and revocation. Public issue text and PR bodies are inputs to agents and should be processed as untrusted content. A public post alone is insufficient evidence of current authority to execute an action. This audit did not exercise offensive behavior or verify W4 signer installation or accepted envelopes.

**Recommendation.** Use the owner account for bound owner decisions and the reviewer app for attributable review receipts. Require a separate, explicitly bounded delegation or signed envelope where the approved policy permits one. Record app identity, PR/head, policy version, decision and expiry in an auditable receipt. Verify refusal on revoked, stale and conflicting evidence with defensive tests.

**Evidence.** [Identities and documented scopes](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/policy/identities.md#L25) · [OR-0099](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7417019937) · [Signed preauthorization](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/policy/preauth.md) · [Merge lane](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/policy/merge-lane-v5.md)

### RZ-05 — Integration works, but unattended operation is unproven

**High · Autonomy and reliability · INFERRED · L · Blocks autonomy**

GitHub records 45 of 89 seven-day merges by the coordinator bot and 44 by the owner account. Of the 51 product merges the split was 30 and 21. Accounts show which credential performed the merge. Initiation, owner involvement and the execution path are unresolved per PR. Bundlebees #364 was merged at 15:56:45Z on 4 December, with an owner-mediated merge reported on #90. Rizzstack #73 was open and CLEAN with seven successful checks while the coordinator reported waiting on a typed approval. Bundlebees #363 advanced after the coordinator’s earlier report and had reviewer-app requests for changes at three heads, including 72609f21 at 17:03:16Z. Workflow #206 remained BLOCKED at 787e4ac3 with two failing checks at the sampled state. Rizzstack #102 remained BLOCKED at 1bcf6c82; the reviewer packet cap is the coordinator’s explanation.

At 17:02Z, s4 reported one unrelated worker active of twelve slots, no Rizzstack worker active or queued, 37 ready cards globally and zero dispatchable by the disabled beat. It reported nine jobs enabled and twelve disabled, including auto-merge-v5. S1 reported the factory driver active in sweep mode, Rails tick undeployed, and the merge-queue tool dormant. These claims are compatible with a live observer and inactive unattended execution. The disk-pressure incident is testimony. The later independent reviewer-app submission proves review posting resumed for at least one PR, while s1 reports fresh reviews. It does not establish a reliable recovery or sustained capacity. No evidence establishes unattended lease/T3 merge, deployment or post-deploy verification across a restart or 72-hour run.

In the OR-0101 reply the coordinator said blocker 2 was fixed and blocker 1 remained carded. The new git head and attached review corroborate that work continued. The actual review still records changes requested at that head. In the OR-0099 reply the coordinator acknowledged the delegation applies to the outside-reviewer role. [OR-0101 reply](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418475632) · [OR-0099 acknowledgment](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418461354)

**Recommendation.** Identify the exact active modes and queue owners. Demonstrate dry-run decisions and durable receipts through restart, transient upstream outage and repeated delivery before a small authorized write canary. Automate only classes already delegated, preserve owner and deploy gates, and record whether each action was automatic, relayed, or human-executed.

**Evidence.** [Merged #364](https://github.com/mojomast/bundlebees/pull/364) · [P7 #363](https://github.com/mojomast/bundlebees/pull/363) · [Workflow #206](https://github.com/mojomast/workflow/pull/206) · [W3 #73](https://github.com/mojomast/rizzstack/pull/73) · [Parked #102](https://github.com/mojomast/rizzstack/pull/102) · [OR-0095](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7416655462)

### RZ-06 — Runtime provenance is insufficient for a repeatable install

**High · Maintainability and supply chain · INFERRED · L · Blocks autonomy**

The coordinator reported bundlebees installed at 661f78b3, 19 commits behind the audited cb8ba67d, with Rails ingest using that checkout. It reported active Orbit services without SHA parity and a review host version the service did not expose. Its uirizz comparison used a different reference from the independently pinned public main. The code map documents host-only identity-wrapper changes. The merge-queue owner has a public draft at workflow #162 and is reportedly dormant. Required runtime signing material and active manifest inventory were unavailable. The exact host patches, backup contents and deployed versions remain host-side evidence. Public install assets, the hyvv release and installer rehearsal, Orbit deployment docs and the pinned four-repo Rails acceptance workflow are reusable building blocks. Their coverage does not establish clean installation of the full stack or recovery with the same security boundaries.

**Recommendation.** Version the supported installer, record a component and policy manifest, and verify checksums and identity bindings at startup. Package source-controlled wrappers and timer definitions through existing release paths. Run a clean install and rollback with synthetic fixtures, nonprivileged defaults and a backup restore. Report only sanitized origin and health data.

**Evidence.** [Pinned code-map gaps](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/codemap/gaps.md#L20) · [Workflow #162](https://github.com/mojomast/workflow/pull/162) · [Four-repo acceptance](https://github.com/mojomast/workflow/blob/428674cbcf162cac4cff69e048950be63b03a9bb/.github/workflows/rails-acceptance.yml) · [Coordinator inventory](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418390464)

### RZ-07 — Base-owned gate evidence needs an availability check

**High · CI and governance · VERIFIED · M · Blocks autonomy**

Umbrella gate-authority uses a base-SHA checkout without persisted checkout credentials and fetches the PR head as objects. That is a stronger trust boundary than executing candidate-controlled gate code. Its provider trigger is pull_request_target. Runs show a 3 December startup_failure followed by a successful run at 22:38Z, proving some execution returned. Newer failure conclusions are heterogeneous. For example run 47381830727 reached “Run the base gate” and failed at that step. A provider startup failure and a valid policy refusal require different operator responses. The ruleset requires gate-authority on PR integration, even though the exact-main push check set has no gate-authority run.

**Recommendation.** Track absence, provider failure and policy rejection separately. On an observed PR head demonstrate a decision linked to base and head SHAs and exact required jobs. Canary the gate rollout through the existing protected process and document provider policy as part of deployment parity. Retain failure-closed behavior.

**Evidence.** [Trusted-base workflow](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/.github/workflows/gate-authority.yml) · [Startup failure](https://github.com/mojomast/rizzstack/actions/runs/47114054445) · [Successful run](https://github.com/mojomast/rizzstack/actions/runs/47219491357) · [Later gate-step failure](https://github.com/mojomast/rizzstack/actions/runs/47381830727)

### RZ-04 — The throughput drop is real and causally unresolved

**Medium · Efficiency · VERIFIED · M · Does not block autonomy by itself**

| Full UTC days | Days | Median opened | Median merged | Merge range | Median product merges | Same-day Pearson r, opens vs merges |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 21–27 Nov | 7 | 53 | 46 | 11–122 | 43 | 0.998 |
| 28 Nov–3 Dec | 6 | 17.5 | 12 | 7–15 | 7 | −0.477 |
| 22–27 Nov, equal-length sensitivity check | 6 | 59.5 | 53.5 | 11–122 | 46.5 | 0.998 |

The policy dates the merge-lane dry run to 27 November at 14:26Z. Reviewer changes, input volume and the mix of repositories changed near the split. Earlier daily counts are dominated by the 24 November spike. Tiny samples, separate admission and completion cohorts, and overlapping interventions rule out a causal attribution. The reported five-day ingest incident starts after the observed break. It can explain a later loss of visibility. There is no joined data on difficulty, worker occupancy, reviews, owner wait, or the queue needed to identify causes.

The 24h/7d/30d main-target windows ending 4 December 16:12:13Z had 11/133/905 openings and 4/89/774 merges. P50/p90/p99 hours from PR creation to merge were 13.52/16.30/16.58 (n=4), 1.00/12.00/47.98 (n=89) and 0.44/6.79/24.86 (n=774). The 30-day all-target total was 963 openings and 827 merges, matching the baseline totals. Product main merges were 2/51/702. The baseline’s pre-cutover minimum omits low-volume days, including 22 November (11). Its two merges on 4 December before cutoff are a partial day, distinct from the four in the trailing 24 hours.

**Recommendation.** Measure task arrivals and completions by work type and risk. Join wait durations and costs to attempt, PR and head SHA. Use comparable work cohorts and policy exposure before concluding where to remove friction. Publish sample size and missing stage coverage.

**Evidence.** [Independent daily series and methods](https://github.com/mojomast/rizzstack/blob/7af69443cd699de1ab3ca4b432d9eaaf2b6e456f/docs/audit/2026-12-04-findings/findings.json) · [Baseline data](https://github.com/mojomast/rizzstack/blob/6c14b13acfb287e4a7f77cc40666965479342734/docs/audit/2026-12-04/evidence/pr_metrics.json) · [Dated rollout](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/policy/merge-lane-v5.md#L3)

### RZ-08 — CI exercises components more strongly than release invariants

**Medium · Testing · VERIFIED · M · Blocks autonomy**

The code and existing CI include Python and Node test suites, verification guards, source/schema validation, a real Orbit API round trip in bundlebees and a four-repo pinned Rails acceptance workflow in workflow. Bundlebees's PR CI deliberately constrains test-runner configuration to the trusted baseline. Those checks coexist with drift in a security-sensitive shared implementation and a private reviewer boundary that acceptance cannot cover from the public repos alone. No general mutation runner was found in the examined workflow definitions. Deliberate gate and negative fixtures exist, so absence of a mutation runner does not imply absence of adversarial assertions. Local Windows evidence and existing CI results are described below.

**Recommendation.** Add release acceptance for seven-repo gate parity, app identity and exact-head receipt, plus a pinned-stack end-to-end check for restart, replay and absent or delayed sources. Reuse the current Rails tuple and local sandbox tests. Publish counts by platform, failures and skips from CI artifacts so that environment failures are distinguishable from regressions.

**Evidence.** [Oracle lock and shard setup](https://github.com/mojomast/bundlebees/blob/cb8ba67d499d7afad4453a64a6c6af83e1e72aa7/.github/workflows/ci.yml#L106) · [Cross-repository acceptance](https://github.com/mojomast/workflow/blob/428674cbcf162cac4cff69e048950be63b03a9bb/.github/workflows/rails-acceptance.yml) · [Exact-head check runs](https://github.com/mojomast/rizzstack/blob/7af69443cd699de1ab3ca4b432d9eaaf2b6e456f/docs/audit/2026-12-04-findings/findings.json)

### RZ-09 — Product surfaces can report a view without proving execution

**Medium · Product readiness and UX · INFERRED · M · Does not block autonomy by itself**

Orbit Hive has source-backed overview sharing, revocation, capped snapshot fetch and tests for missing or stale data, plus queue, inbox, release and workbench tests. Orbit Control Plane implements event/intent views and normalizes auto-approval versus genuinely pending worker permissions. Uirizz implements a typed yes tied to a bound action in its plugin, with execution gating and audit state. Those source capabilities establish a viable read and confirmation experience. The evidence does not establish a single deployed console for queue actions, grant and stop controls, budgeting, release or incident recovery. GitHub still shows routing through #90, head-specific review and owner relay. The coordinator reported deployed Orbit services, rizzobs dormant and Hive status unknown.

**Recommendation.** Show source timestamp, stale state, active runtime revision, refusal reason and next human decision in one existing Orbit surface. Keep action authorization in the existing gates. Run a disposable onboarding and blocked-task walkthrough covering review, approval, interruption, status and recovery. Evaluate consolidation only against working interfaces.

**Evidence.** [Hive host and grants](https://github.com/mojomast/orbitdesktop/blob/dc496ada244be3770b82b395c7732ed9eb499768/src/hive-host.ts#L62) · [Control Plane API](https://github.com/mojomast/orbit-control-plane/blob/6d62b3c4496d32b6a5f9a1df899a5991bafad093/API.md#L58) · [Uirizz action gate](https://github.com/mojomast/uirizz/blob/f48417d067fb5f85c98b5b70e6c6173ab0d0357c/uirizz_plugin/gate.py#L655) · [OR-0096](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7416695445)

### RZ-10 — Retry and review churn lack joined cost evidence

**Medium · Efficiency and reliability · INFERRED · M · Does not block autonomy by itself**

The P7 PR contains a RED r19 commit and at least three authenticated review submissions at different heads. The label establishes a revision number. A complete history of all contract revisions, attempts and their costs was not independently measured. In the 89 merged-PR cohort this audit counted 46 positive and 34 negative reviewer-app first-line verdicts before merge. The baseline’s 46/52 uses another cohort, PRs created in the week including open or abandoned items. These samples should not be mixed. The warm-latency harness merged via workflow #205. Measured benefit, review-queue wait, tokens and cost per completed task remain unknown. Issue #90 shows repeated manual status and review-routing work, which is a candidate for measurement and mechanical handling.

**Recommendation.** Put a bounded budget on repeated rounds and surface continuation as an explicit decision. Record verdict, failed acceptance criterion, phase timestamps and attempt correlation in the existing Rails receipts. Compare per-task cost and stage latency with sample sizes before expanding polling or adding an inference step.

**Evidence.** [P7 commits and review history](https://github.com/mojomast/bundlebees/pull/363/commits) · [Warm-latency harness](https://github.com/mojomast/workflow/pull/205) · [Baseline review cohort](https://github.com/mojomast/rizzstack/blob/6c14b13acfb287e4a7f77cc40666965479342734/docs/audit/2026-12-04/evidence/host_reviews_7d.json)

### RZ-11 — Duplication and large entry points increase change cost

**Medium · Architecture and maintenance · VERIFIED · M · Does not block autonomy by itself**

The split is justified where workflow owns protocol and reference behavior, hyvv owns worker execution, bundlebees owns coordination, and the Orbit/uirizz surfaces own presentation and human interaction. Rizzstack supplies central policy and integration checks. Cross-layer duplication is the main cost. Orbit’s legacy launcher overlaps hyvv and has a guard. Python slop-lint and Rails have some parity tooling, while the JS lint implementations and similar observability schemas require semantic parity or explicit ownership. Workflow’s bundlebees_plugin subtree is a migration/compatibility surface whose active consumers need an inventory. The bundlebees CLI is 4,235 lines, the factory driver 3,171 and recovery 3,116. The CLI wires grants, go-max, review packet and factory driver. Gate watcher, coordinator actions, delivery and reconcile have source entry points. Source wiring cannot establish scheduled activation or deadness. The outside-review policy and code map describe the packet builder as pending even though it is reachable from the CLI.

The OR-0098 host testimony reports factory_driver in sweep mode, gate_watcher unscheduled, coordinator_actions reachable in-process without a dedicated service, go-max on demand, grants unenrolled and review_packet without observed production artifacts. These are runtime observations reported by the coordinator. They do not establish how every entry point has been used historically. [Coordinator drift report](https://github.com/mojomast/rizzstack/issues/90#issuecomment-7418441905)

**Recommendation.** Give each durable function one owner and use a pinned distribution or explicit compatibility contract for consumers. Measure runtime usage before deleting legacy code. First remove drift-prone distribution, then split the CLI only along existing command/lifecycle boundaries that have tests.

**Evidence.** [Bundlebees CLI](https://github.com/mojomast/bundlebees/blob/cb8ba67d499d7afad4453a64a6c6af83e1e72aa7/bundlebees_plugin/cli.py#L762) · [Orbit legacy launcher guard](https://github.com/mojomast/orbitdesktop/blob/dc496ada244be3770b82b395c7732ed9eb499768/.github/workflows/test.yml#L76) · [Code-map gaps](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/codemap/gaps.md) · [Outside-review policy](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/policy/outside-review.md)

## Enforcement and testing notes

- **Workflow:** schemas, reference demo, cold-start/offline checks, recovery and manifest protocols are present and exercised in CI. The four-repo Rails job pins a candidate tuple. It gives a reusable integration path with a bounded scope.
- **Hyvv:** CI covers Python/Linux/macOS variants, Windows provisioning, release assets, installer dry runs, contract YAML and secret scanning. Container launch and host credential routing are distinct. The public repo cannot establish the settings of installed workers.
- **Bundlebees:** CI includes sandbox-dependent Python shards, a real Orbit round trip and an offline Hermes doctor. The verification sandbox chooses stronger backends automatically. Weak namespace-only isolation and unsafe execution are explicit configurations. Source comments and code describe environment and filesystem isolation. Confirm effective host settings and image digests through sanitized deployment evidence. [Sandbox policy and implementation](https://github.com/mojomast/bundlebees/blob/cb8ba67d499d7afad4453a64a6c6af83e1e72aa7/bundlebees_plugin/sandbox.py#L13)
- **Orbit Desktop:** plugin, guard and catalog checks ran on the pinned head. Browser/Hive tests and fresh-container smoke workflows exist. Coverage of a running operator deployment is unknown. Several actions in its workflows use major-version tags.
- **Orbit Control Plane:** Node 22 tests, rizzobs Python tests, and secret scanning ran successfully at the pinned head. Test deployment parity, intended credential storage and intent authorization separately.
- **Uirizz:** Python 3.11 and 3.12 jobs, desktop tests and Gitleaks succeeded at the pinned head. Production plugin hook configuration and owner action receipts were unavailable.
- **Rizzstack:** main push had five successful checks. PR-specific authority runs are covered separately in RZ-07. The product CI checks crypto and verification-related rules at individual boundaries. End-to-end replay, signer custody, worker network isolation and image provenance were not independently exercised. All seven active main rulesets name a scan check directly or through the worker CI aggregate. Secret-scanner configuration and pinned action coverage vary.
- **Local test reproduction:** the first lease-tamper run in each Windows clone hit an environment failure creating test Git repositories in the default temporary area. Re-running the umbrella suite with a workspace-owned temporary directory executed 74 cases, with 72 passing and two fixture digest failures. Git reports both fixture blobs as LF in the index and CRLF in the Windows worktree. The tests hash raw checkout bytes, so line-ending conversion affects both digests. This is a reproducibility defect independent of the gate's behavior in Linux CI.
- **W1–W4:** W1 gate authority has functioning public runs and still has a six-repo distribution gap. The public policy and scripts show W2-style trust checks and preauthorization machinery at different points in the rollout. W3 owner-comment work is open at #73. The W4 re-pin #101 is open and blocked. The lost test-collection manifest and pending signer/owner inputs are reports, corroborated only at the PR-status level. [W3](https://github.com/mojomast/rizzstack/pull/73) · [W4 #101](https://github.com/mojomast/rizzstack/pull/101) · [W4 policy](https://github.com/mojomast/rizzstack/blob/907f894a8a5f89d664c5cb66b79f8ab58f4afc05/policy/preauth.md)

## Baseline corrections

| Baseline lead | Independent disposition |
| --- | --- |
| Identity drift and 35/51 | Reproduced gate drift and 35 owner-only review histories. The GitHub data does not prove reviewer independence, relayed actor or that the review was required for the merge. |
| 30–122 before, 2–15 after | Break confirmed. Include low full days, separate partial 4 December, and separate main from intermediate branch targets. The timing can support a hypothesis about governance. It cannot identify the cause. |
| All seven heads green | Returned check runs were successful on the pinned commits. The umbrella PR-authority trigger and its failures require separate PR evidence. |
| Gate-authority recovered | A workflow started successfully and completed at least once. Later runs include policy-step failures. Typical operational availability remains a separate measurement. |
| Bot merges imply autonomy | The bot account is verified as merger on 45 records. Initiation mode or explicit owner involvement is unknown unless separately evidenced. |
| Review host was out of disk and coordinator silent | The report was real testimony at 16:17Z. Coordinator replies and authentic review submissions then appeared, and the baseline branch gained new evidence. Current free space and recovery durability remain unknown. |
| 19 revisions and 52:46 verdicts | RED r19 is visible. Do not equate its label with 19 independently counted revision events. Separate created-PR verdicts from premerge verdicts on merged PRs. |
| Host-only gaps and apparently unused modules | Packet builder and several CLI modules are reachable. Reported deployed usage varies by component. Runtime reachability and installed parity need explicit evidence. |

## Remediation roadmap

| Horizon | Work and effort | Dependencies | Risk of doing it | Risk of deferring it | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| This week | Restore operational visibility and review health (RZ-02, RZ-05; M) | Host operator, recoverable sanitized state | Repair can lose progress if the cursor is reset incorrectly | Silent stale data and accumulating blocked work | Progress resumes, synthetic gap alerts and recovers, one fresh representative review receipt |
| This week | Approve a gate release and begin historical triage (RZ-01, RZ-03, RZ-07; M) | Owner and reviewer app, working base gate | A rushed deployment can halt valid PRs | Reviewer trust drift stays in the merge path | All seven expected gate versions listed, one authorized canary and disposition on sensitive historical changes |
| This month | Complete identity rollout and release verification (RZ-01, RZ-06, RZ-08; L) | First-week parity and current saved state | Rollout and cleanup can break existing consumers | Same failures after upgrade or platform change | Seven-repo gate parity, wrong-identity and stale-head refusal, clean install and rollback receipts |
| This month | Join queue, gate and inference evidence and surface it in Orbit (RZ-04, RZ-09, RZ-10; M) | Operational ingest and stable correlation keys | Noisy measures can misidentify slow stages | More retries and low-confidence diagnoses | Comparable cohort metrics with unknowns, blocked reasons and next actions visible |
| This quarter | Prove recovery and authorize a small unattended canary (RZ-05, RZ-06, RZ-08; L) | Review availability, recovery, authorization and alerting demonstrated | Unattended side effects during outages | Operators remain the reconciliation mechanism | Restart and duplicate-delivery drills, stop/revoke and rollback receipts, 72-hour bounded observation before expansion |
| This quarter | Consolidate launcher and duplicate tooling where usage permits (RZ-09, RZ-11; M) | Inventory and migration plan | Removing a hidden dependency | Independent fixes and docs drift | Consumer inventory, protocol parity and successful migrations |

## Limits and operator questions

No access to Hermes, the private review-host package, local review artifacts, deployment credentials or production data. No production load, failure injection, deployment or unattended run was attempted. Test counts, skip totals, root-only behavior, flakiness, cost, all incident and retry history, signer installation and private platform settings remain incomplete. Existing CI results are job outcomes, not a normalized inventory of test cases. Public source scans and the findings branch pre-push secret check serve different purposes.

1. Which services, jobs, job modes, app identities and build SHAs are active now? Can the operator supply signed or otherwise authenticated sanitized receipts, including a reconciled s1 measurement time?
2. What recovered review capacity, and what alerts on low disk, review-packet refusal, no successful ingest and no coordinator cursor progress?
3. Which historical product merges have distinct authenticated reviewer receipts or approved carry-forward, particularly those touching controls? Who owns the follow-up screening?
4. Which W1–W4 contracts and signing or manifest facts are actually deployed? What automatic execution was demonstrated under a bounded lease, and what is the tested stop or revocation path?
5. Can 30 days of attempt, stage, retry, cost, incident and recovery timings be correlated to sanitized task/PR/SHA IDs? Which Orbit and Hive views are live, and which changes still require operator intervention?

## Audited repository heads

| Repository | Main SHA | Successful check runs returned at SHA |
| --- | --- | ---: |
| rizzstack | [907f894a8a5f89d664c5cb66b79f8ab58f4afc05](https://github.com/mojomast/rizzstack/tree/907f894a8a5f89d664c5cb66b79f8ab58f4afc05) | 5 |
| workflow | [428674cbcf162cac4cff69e048950be63b03a9bb](https://github.com/mojomast/workflow/tree/428674cbcf162cac4cff69e048950be63b03a9bb) | 26 |
| hyvv | [d32a6c3f6e1ca883d026eeab8afcf3506f6445bb](https://github.com/mojomast/hyvv/tree/d32a6c3f6e1ca883d026eeab8afcf3506f6445bb) | 19 |
| bundlebees | [cb8ba67d499d7afad4453a64a6c6af83e1e72aa7](https://github.com/mojomast/bundlebees/tree/cb8ba67d499d7afad4453a64a6c6af83e1e72aa7) | 11 |
| orbitdesktop | [dc496ada244be3770b82b395c7732ed9eb499768](https://github.com/mojomast/orbitdesktop/tree/dc496ada244be3770b82b395c7732ed9eb499768) | 8 |
| orbit-control-plane | [6d62b3c4496d32b6a5f9a1df899a5991bafad093](https://github.com/mojomast/orbit-control-plane/tree/6d62b3c4496d32b6a5f9a1df899a5991bafad093) | 7 |
| uirizz | [f48417d067fb5f85c98b5b70e6c6173ab0d0357c](https://github.com/mojomast/uirizz/tree/f48417d067fb5f85c98b5b70e6c6173ab0d0357c) | 8 |

## Reproduction and handoff

The machine-readable companion records the seven heads, per-PR provenance, daily series, scope and thresholds. The coordinator prompt is separately copyable. [findings.json](https://github.com/mojomast/rizzstack/blob/7af69443cd699de1ab3ca4b432d9eaaf2b6e456f/docs/audit/2026-12-04-findings/findings.json) · [Coordinator remediation prompt](COORDINATOR-REMEDIATION-PROMPT.md)

**Changes from the original, made for #109** (host review 6198479194):
- The 4 links to `findings.json` now open the pinned copy at `7af69443`. Its size and sha256 are listed in [EVIDENCE.md](EVIDENCE.md).
- The Orbit legacy-launcher citation now uses the full audited orbitdesktop head, `dc496ada…`. The original link dropped a character. The cited line (`.github/workflows/test.yml#L76`, the `legacy-launcher-guard` job) was checked at that revision.

The text is otherwise unchanged from the pinned original.
