# Gaps, drift and open questions found while mapping

Observed at the pinned SHAs. Each is a candidate task, not a decision.

1. **Two observability schema ids.** `rizzstack.observability/snapshot/1` (workflow collector → Observatory) and `rizzstack.observability/1` (orbit-control-plane collector → rizzobs) are different documents with confusingly similar names, and the umbrella `docs/protocol.md` lists only the first. Decide whether to rename the control-plane one (e.g. a `chat-card` suffix) or document both.
2. **Resolved:** orbit-control-plane has GitHub Actions since [orbit-control-plane #5](https://github.com/mojomast/orbit-control-plane/pull/5) (Node 22 tests, rizzobs pytest, gitleaks; slop-lint is report-only for now). Making slop-lint blocking is still open.
3. **Resolved:** uirizz runs gitleaks and a blocking slop-lint ratchet since [uirizz #27](https://github.com/mojomast/uirizz/pull/27). The desktop JSX is not covered by slop-lint.
4. **Resolved:** the bundlebees risk-module docstrings now say what dispatch enforces ([bundlebees #251](https://github.com/mojomast/bundlebees/pull/251)). The tier → process table now lives unwired in `bundlebees/contrib/unwired/risk_policy.py`.
5. **orbit-control-plane design doc says uirizz has "two" hooks;** `uirizz/plugin.yaml` declares three (`pre_llm_call`, `pre_tool_call`, `post_tool_call`).
6. **Legacy launcher copy.** `orbitdesktop/pc-launcher/launcher.py` (~1k lines) predates `hyvv/launcher.py` (~3.4k lines). Agents may edit the wrong one; hyvv is the maintained host.
7. **Vendored code drift (mostly resolved).** `rizzstack_rails` has manifest checks, and the slop-lint copies in hyvv, bundlebees and uirizz now fail CI on drift (`scripts/vendor_slop_lint.py --check`, [hyvv #38](https://github.com/mojomast/hyvv/pull/38), [bundlebees #254](https://github.com/mojomast/bundlebees/pull/254), [uirizz #27](https://github.com/mojomast/uirizz/pull/27)). orbitdesktop's JS port and orbit-control-plane's `scripts/slop-lint.mjs` can still drift in rule semantics.
8. **hyvv status table lags `main`.** Provisioning and landing-export routes are merged but not in `hyvv/contract/v1/STATUS.json`.
9. **Resolved:** `docs/protocol.md` now says Rails is merged in all four repos with the release on hold ([rizzstack #9](https://github.com/mojomast/rizzstack/pull/9)). Refresh again when the next release decision lands.
10. **Map limits.** The generator is regex/AST-based, not a compiler index: JS/TS re-exports, dynamic imports, Python `__all__` and call graphs are not resolved, and ranking is a heuristic. For precise references use the repo's own tooling or a SCIP indexer.
11. **Reviews are trusted by text.** Every actor posts as the owner's account, so the gate trusts the review line's wording. The fix (reviewer and coordinator GitHub Apps, a gate that checks logins, the owner's token off the coordinator host) is planned in `policy/identities.md`.
12. **Outside-review pipeline not built.** Packet builder, review dispatch with model-family routing, verdict poster and triggers are specified in `policy/outside-review.md` but not implemented. Reviews are done by hand with `skills/rizzstack-outside-review/SKILL.md`, or requested from the review host backend (model family `openai`, same file). The coordinator validates host results; until the reviewer poster exists they are posted on the owner's yes, relayed as `rizzstack-reviewer[bot]` in rizzstack and from the owner's account in the product repos, so gap 11 still applies to them. The host doesn't yet see the full packet or return a `rizzstack.review-verdict/1` verdict.
13. **hyvv restart time grows quadratically** with the attempt count (about 414 s at about 1,300 attempts; [hyvv #106](https://github.com/mojomast/hyvv/issues/106)). The 1200 s health wait in `hyvv/scripts/start.ps1` is a margin, not a fix.
14. **Merge lane v5 is in dry run**, and pre-authorization envelopes (planned `policy/preauth.md`) don't exist yet, so every merge and deploy still waits on a review or a typed yes.
15. **Held gate change.** [rizzstack #40](https://github.com/mojomast/rizzstack/pull/40) (always-T3 for `.jsx`/`.cjs`/`.mts`) is held, to be batched with the next substantive gate change so the six vendored copies are re-vendored once.
16. **Host-only app-identity patches are lost on the next agent update.** The fail-closed `gh` work touched
    four files outside this repo: `~/.local/bin/gh`, `~/.local/bin/gh-app`, `hermes_cli/web_git.py` and
    `hermes_cli/doctor_state.py`. Backup directory: `appfix-backup-20261128T190155Z`. sha256:
    `gh` `bc116bdca8a152bdc2c509279d944c623f2d0eb5309ac2a8ec3139f9329d5e56`,
    `gh-app` `39ef2c29bf834de43650b78f1b2d8c5110f8ce51477ec871a62a562ecaa9831c`,
    `web_git.py` `6daec0b2b42a701ec6e3416f790f2309caac29d071fa0b7a8e05fac6e8c7d2f9`,
    `doctor_state.py` `197969c219759f954d6e9fbe4e3a89100995f697a0ff1d84067d9d6d3f621333`.
    Re-apply or upstream before the next agent update: the wrapper's app-only behaviour (auth status,
    graphql mapping, review refusal) and the ship-flow `--repo`/`repo_unresolved` handling depend on them.
17. **reviewerbee is not in the code map.** The review host package lives in its own repository, still private, so it isn't pinned in `scripts/codemap/sources.json` and has no L1 page. Pin it, and link it from `docs/profiles.md`, once it is published.
