# Install profiles (planned)

full | observer | orchestrator | worker | contracts — each documented with its minimum
component set, what it watches/does, and its dependency edges. Spec in progress.

## GitHub identities (orchestrator profile)

An orchestrator that opens, merges or reviews PRs needs two GitHub Apps installed on your repositories, and their private keys on the orchestrator host: the **coordinator** app for building and merging, and the **reviewer** app for posting reviews. Your own account stays the owner and decides. Set them up with [github-apps.md](github-apps.md) and the scripts in [`tools/github-apps/`](../tools/github-apps/). Observer, worker and contracts-only profiles need neither.

## Review host (optional)

A review host fills the outside-reviewer role with a model family your bees don't use. It runs the
reviewerbee package: a fetch account with a read-only GitHub token, a broker on top of your existing
OpenCode login, and one SSH key for the orchestrator, limited to a single review command and to the
orchestrator's address. The orchestrator sends only a repository, PR number and head sha, and gets
back a review it validates. A verdict is posted only after your typed yes for that verdict: relayed
by the orchestrator as the reviewer app where your gate counts only that app's approvals, or posted
from your own account where the gate still trusts review text. Once the dedicated reviewer poster
exists, it posts them as the reviewer app. Rules for routing, validation and posting are in [outside-review.md](../policy/outside-review.md#review-host-backend). The package's own
install guide covers provisioning, acceptance on a PR you choose, and authorizing the orchestrator's
key. A link follows when the package is published.

## The workflow pin (orchestrator and contracts profiles)

bundlebees enforces contracts against one checkout of the `workflow` repository, the **workflow pin**.

- **Where it lives.** It is a git checkout of `workflow` on the orchestrator host. The pin *is* that checkout's `HEAD` commit; there is no separate pin file. To move the pin, check out a different `workflow` commit there.
- **How it is set.** Put the checkout's absolute path in `WORKFLOW_SRC` in the environment the Hermes process runs with. The checkout must contain `tools/feature_packet.py`. A missing checkout is refused whether or not `REQUIRE_WORKFLOW=1` is set; the flag only changes the refusal's wording to say the checkout is required. Both branches of `workflow_src()` in `bundlebees/bundlebees_plugin/packets.py` raise `workflow_unavailable`; the contract gate and packet admission read the pin through it, and dispatch resolves it with its own check that refuses too, so no consumer runs without one.
- **What consumes it.**
  - the contract gate records `git rev-parse HEAD` of the checkout as the attempt's `workflow_ref`;
  - packet admission loads `tools/feature_packet.py` from it;
  - landing validation and recovery load their schemas and tools from it;
  - dispatch records it in the coordinator lease's payload.
- **What a missing or broken pin does.** It fails closed; nothing falls back to a local copy.
  - The contract gate refuses with `provenance_unavailable` when `WORKFLOW_SRC` is unset, has no `tools/feature_packet.py`, does not answer `git rev-parse` in time, or does not resolve to a commit.
  - Packet admission refuses with `workflow_unavailable`.
  - Landing validation and recovery refuse with `workflow_schema_unavailable` and `recovery_protocol_unavailable`.
- **Checking it.** In the same environment Hermes runs in, `git -C "$WORKFLOW_SRC" rev-parse HEAD` must print the commit you mean to enforce, **and** `git -C "$WORKFLOW_SRC" status --porcelain` must print nothing. The tools and schemas are loaded from the checkout's working tree, while `workflow_ref` records only `HEAD`, so an uncommitted edit would run without changing the recorded pin. Keep the checkout clean and read-only to the service.

## Freezing contracts needs pytest in the Hermes interpreter

`contract freeze` collects the approved tests in the sandbox, at the contract's `source_rev`. It runs `pytest --collect-only` with the **same Python interpreter that runs Hermes and bundlebees**, so that interpreter must be able to `import pytest`, along with whatever the tests import.

If it can't, freezing refuses with `tests_uncollectable`: test collection produced no manifest. Install pytest into the environment Hermes runs from, not just into a separate virtualenv on the host.
