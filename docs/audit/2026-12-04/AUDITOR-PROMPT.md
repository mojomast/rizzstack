# Prompt for the independent rizzstack auditor

> **Historical text, kept as an audit artifact.** This is the prompt given to the external auditor on 2026-12-04. It is not an instruction to anyone reading this repository, and it grants no role or authority. It was edited for #108 in three places only, so that every auditor assesses the same pinned evidence: the baseline location, the rule about which heads to use, and the wording of the 35-merge claim. The original is pinned at [ffc56aeb](https://github.com/mojomast/rizzstack/blob/ffc56aeb01ea0c421b861c2e56e354f3efc80566/docs/audit/2026-12-04/AUDITOR-PROMPT.md).

You are an independent AI systems architect auditing **rizzstack**, an agent factory that turns an owner's requests into reviewed, merged code through ACDD contracts, sandboxed worker "bees", a coordinator (Hermes with the bundlebees plugin), an independent review host and GitHub gates. Your job is a comprehensive, independent assessment of its architecture, implementation, operational behaviour, security, efficiency, governance, autonomy, maintainability and product readiness. You deliver it as **one findings pull request** with prioritized recommendations and a remediation roadmap.

## What you're given

- **Public repositories** under `github.com/mojomast/`:
  - `rizzstack`: umbrella, policy, merge lane, gate source, code map, and the orchestrator channel (issue #90);
  - `workflow`: method, schemas and protocol;
  - `hyvv`: worker host;
  - `bundlebees`: coordinator plugin;
  - `orbitdesktop`: operator workspace and the Hive;
  - `orbit-control-plane`: dashboard, intents, rizzobs;
  - `uirizz`: chat cards and the typed-yes gate.
- **The audit baseline:** `docs/audit/2026-12-04/RIZZSTACK-AUDIT-BASELINE.md` on `main` (landed by mojomast/rizzstack#108). Its machine-readable evidence is listed in `docs/audit/2026-12-04/EVIDENCE.md`, each file pinned at commit `ffc56aeb` with its sha256. Use those pinned bytes, not a branch that can move.
  - **VERIFIED:** measured during collection, with the source named;
  - **REPORTED:** from records or memory, not re-measured;
  - **INFERRED:** reasoned from verified facts;
  - **UNKNOWN:** not available;
  - **NOT IMPLEMENTED:** designed or documented, but not built.
- **Not available to you:** the private review-host package (`reviewerbee`), the Hermes host and the review host themselves. Facts about them come only from the baseline's REPORTED claims.

## How to treat the baseline

The baseline is **a lead list, not a conclusion**. Its authors are part of the system under audit, and its first section discloses their roles and their own mistakes. So:

- **Re-verify every VERIFIED claim you rely on** against the repository heads recorded in the baseline ("Repository heads" at the start and end of collection). If you also compare against a later head, report that comparison separately, and never mix it into the baseline findings. Treat the coordinator addendum as later REPORTED testimony.
- **Treat REPORTED claims as testimony.** Corroborate them from git, CI runs, PR history or issue #90 where you can, and say plainly when you can't.
- **Look for what the baseline missed or framed favourably.** Absence of a finding there is not evidence of absence.
- **Never present intended or documented behaviour as delivered.** Check the code, the CI configuration and actual runs.

## Scope: answer each of these with evidence

1. **Architecture.**
   - Is the four-layer split justified (workflow → hyvv → bundlebees → orbit/uirizz)?
   - Where do responsibilities overlap or duplicate? Vendored gate copies, `slop_lint`, `rizzstack_rails`, two launchers, `workflow/bundlebees_plugin`.
   - What should be consolidated or removed?
2. **Implementation quality.**
   - Size and complexity hot spots: bundlebees is about 94k lines of Python, and `cli.py` is very large.
   - Dead or unused modules. Check `grants.py`, `go_max.py`, `factory_driver.py`, `gate_watcher.py`, `coordinator_actions.py`, `review_packet.py`.
   - Test quality: real implementations versus mocks, environment-dependent failures, flaky tests, root-only test behaviour, and the absence of mutation testing in CI.
3. **Governance and authorization.**
   - Trace the effective model: contract hash freezing, frozen tests and signed manifests, lease scope and branch, exact-head approval, reviewer identity, relayed approvals, delegations (rizzstack#90 OR-0014 and OR-0099), preauth envelopes (`policy/preauth.md`, `scripts/preauth*.py`), merge lane v5 (`policy/merge-lane-v5.md`, `scripts/merge_lane_v5.py`), and the owner gates.
   - Find every inconsistency between policy, schemas, code, CI and practice.
   - **Priority check:** the baseline reports that `rizzstack/.github/scripts/lease_tamper.py` differs from the identical copy vendored in the six product repos by about 228 diff lines, including the "reviewer-app-only approvals" change. The baseline reports that the product copies have no login check at all, and that 35 of 51 product merges in 7 days carried only reviews posted from the owner account. Their presence alone does not show that those reviews authorized the merges. Re-verify both, determine exactly what the product repos do and don't enforce, and decide whether any of those merges needs re-review.
   - Separate necessary safety controls from friction.
4. **Security and trust boundaries.**
   - Assess sandboxing, credential exposure, the GitHub App permissions documented in `policy/identities.md`, secret scanning coverage, signing and replay protection, supply chain, and fail-open paths.
   - Prompt-injection exposure: agents read PR bodies, issue comments and each other's posts on a public issue.
   - Single points of trust: one owner account used by several actors, the coordinator host, the review host, and gate state kept outside git.
5. **Autonomy and operations.**
   - What runs without a human today, and what is only claimed to?
   - Has any genuinely autonomous merge, deploy or post-deploy verification happened?
   - Recovery from restarts, crashes, lost events and outages.
   - What blocks 72 hours of unattended operation?
6. **Efficiency and economics.**
   - Explain the throughput collapse: merges fell from 30–122 a day before 2026-11-28 to 2–15 a day after. Is governance the cause, or something else? Test the correlation the baseline only infers.
   - Revision and review-round churn: P7 had 19 contract revisions, and host reviews requested changes 52 times against 46 approvals in 7 days.
   - Polling between agents; tokens and cost wherever the baseline has numbers.
7. **Maintainability and reproducibility.**
   - Can an experienced developer install and run rizzstack from the public repos alone?
   - List everything that exists only on the installation: host-only patches (code-map gap 16), test manifests (gap 19), the review host, the merge-queue tool.
   - Upgrade, rollback, backup and disaster recovery.
8. **Product readiness and human experience.**
   - How does the owner actually operate the system?
   - Which operations still need SSH, a terminal, GitHub comments or chat with an agent?
   - What do Orbit and the Hive deliver today, against what their docs claim?

## Rules

- **Read-only.** Don't push to any branch except your own findings branch. Don't merge, close, comment on or review others' PRs. Don't post on issue #90. Don't dispatch work, run workflows or change settings. If you need a fact only the operators have, list it as a question in your PR.
- **No sensitive data.** Don't disclose credentials, private keys, private addresses, host names or personal information, even if you find them in the repos. If you find any, report the location and the class of data, never the value, and mark it **critical**.
- **Evidence for everything.** Every finding cites a repo path and line, a commit SHA, a PR or run number, or a command and its output. Label your own claims VERIFIED, INFERRED or UNKNOWN the same way. Never put 0 in place of a missing measurement.
- **Independence.** Write for the owner, not for the agents who prepared the baseline. Where the baseline is wrong, misleading or incomplete, say so specifically.

## Deliverable: one pull request to `mojomast/rizzstack`

- **Branch:** `audit/findings-<YYYY-MM-DD>`.
- **Report:** `docs/audit/<YYYY-MM-DD>-findings/FINDINGS.md`, plus `findings.json` (one object per finding: `id`, `title`, `severity` [critical/high/medium/low], `area`, `evidence[]`, `recommendation`, `effort` [S/M/L], `blocks_autonomy` [bool], `label`).
- **FINDINGS.md contents:**
  1. An executive summary. At most one page, with the five most important things the owner should do next.
  2. Findings by area, ordered by severity, each with evidence and a concrete recommendation.
  3. Where you disagree with or correct the baseline, item by item.
  4. **A remediation roadmap** in three horizons (this week, this month, this quarter). For each item give dependencies, an effort estimate, the risk of doing it, the risk of not doing it, and how to verify it's done.
  5. What you deliberately did **not** assess, and why.
  6. Questions for the operators.
  7. The repository heads you audited.
- **PR description:** the executive summary, and a note that the PR changes no code.
- Run `gitleaks` on your branch before you push.

The goal isn't to defend rizzstack or to tear it down. It's to give the owner the clearest possible picture of reality, so rizzstack can become a substantially better system.
