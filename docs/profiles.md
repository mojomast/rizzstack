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
