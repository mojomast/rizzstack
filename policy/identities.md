# Identities: who acts on GitHub

**Status (2026-11-27): apps created; migration in progress.** Both GitHub Apps exist, with the
permissions below. The coordinator is moving its GitHub calls to its app. The gates still trust the
**text** of a review (`APPROVE (independent review…)`), and switching them to logins is a separate,
per-repository change that needs the owner's yes. Until migration step 5, the owner's account token
is also still on the coordinator host, so anything there can still act as the owner. The setup steps
for reproducing this on another account go in `docs/github-apps.md`. This page is the policy.

**Status (2026-11-28): reviewer key custody = Hermes host custody.** The poster OS user was not
created on this host: the coordinator's OS user is in `sudo` and `docker`, both root-equivalent, so a
separate local key owner would protect nothing. The reviewer key therefore stays under the
coordinator's user until the poster runs off-host (proposal pending).

**Gate state, rizzstack vs the six product repos (2026-11-28).** In rizzstack the gate now trusts the
reviewer **login**: `gate-authority` is a required check and counts `approve_independent` only from
`rizzstack-reviewer[bot]`. Neither the owner's text review nor the outside reviewer's comment
satisfies the gate for a non-slice PR there; only a reviewer-bot approval at the exact head does. The
six product repos (workflow, hyvv, bundlebees, orbitdesktop, orbit-control-plane, uirizz) still trust
the **text** of a review until `gate-authority` is vendored into them.

| Identity | Who | May | May not |
|---|---|---|---|
| owner account (`mojomast`) | the owner, a human | decide: owner attestations, typed yeses, settings, rulesets, app creation | be used by any agent or service once the migration below completes |
| `rizzstack-coordinator[bot]` (GitHub App) | the coordinator (Hermes) and its lanes | open, update and merge PRs; push branches; open issues; re-run CI jobs | review, change rulesets, settings or secrets, administer repos |
| `rizzstack-reviewer[bot]` (GitHub App) | the review-bee poster (`policy/outside-review.md`) | post PR reviews (APPROVED or CHANGES REQUESTED) | push, merge, comment outside reviews, or anything else |

## App permissions

Both apps are owned by the owner's account. Neither has a webhook, OAuth or client secret. They
should be installed only on workflow, hyvv, bundlebees, orbitdesktop, orbit-control-plane, uirizz
and rizzstack. **Open:** both are currently installed on all of the owner's repositories, which
gives the coordinator's write access a wider reach than it needs. The owner narrows this in each
app's installation settings ("Only select repositories").

Using an app: build an RS256 JWT from its key (`iss` = App ID, `iat` = now − 60 s, `exp` ≤ 10 min),
exchange it at `POST /app/installations/<installation id>/access_tokens` for a token **scoped down**
(`permissions`, and `repositories` where possible) to the job, use it for that job only, and revoke
it with `DELETE /installation/token`. Never print, log or commit a key, JWT or token.

- **rizzstack-reviewer:** pull requests read/write, contents read, checks read, metadata read.
- **rizzstack-coordinator:** contents write, pull requests write, issues write, actions write
  (rerun jobs), workflows write (CI files are edited through PRs), checks read, statuses read,
  metadata read. No administration, secrets, members or environments.

Neither app is a ruleset bypass actor.

## Key custody

The identity split is only as strong as who can read each private key.

- The reviewer key belongs to a separate OS user on the coordinator host that runs only the
  verdict poster, at mode 600. **Not implemented (2026-11-28): reviewer key custody = Hermes host
  custody.** The coordinator's user can become root (member of `sudo` and `docker`), so placing the
  key under another local user would not stop the coordinator from reading it; the poster was
  therefore not installed here. Consequences, in order:
  1. The gates trust the reviewer login.
  2. Because the reviewer key's custody equals the Hermes host, and that host's user is
     root-equivalent, a reviewer-bot approval is only as trustworthy as that host.
  3. Therefore every T3 / security-boundary PR also needs the owner's own merge yes.
  4. The reviewer bot posts only verdicts authored by the outside reviewer or review bees, each
     relayed on the owner's yes, and never the coordinator's own judgement.

  A review-bee verdict will be tied to a real review-bee attempt in the launcher's records (attempt
  id, routed model family, packet hash). Outside-reviewer verdicts are relayed by the coordinator on
  the owner's yes and are not tied to a bee attempt.
- The coordinator key sits in the coordinator's secret store.
- Keys never appear in repos, logs, chat, PRs or issues. Rotating a key means generating a new one on
  the app page and deleting the old one.

## What the gate checks

- **rizzstack (`gate-authority`, required since 2026-11-28):** `approve_independent` counts only when
  the review's `user.login` is `rizzstack-reviewer[bot]` and the review is bound to the exact head.
  The owner's text review and the outside reviewer's comment do not satisfy a non-slice PR there.
- **The six product repos (until `gate-authority` is vendored):** the gate still parses the review
  **text**; the reviewer's login is not checked.
- A plain GitHub **APPROVED** review state is classified `approve_independent`; it counts only from
  `rizzstack-reviewer[bot]`. An identical plain APPROVED from the owner login counts for nothing.
- The owner rule needs the exact first line `APPROVE (owner) at <sha>` as a **COMMENT** review from
  the owner login. A plain GitHub **Approve** from the owner does not satisfy it.
- Reviews by the coordinator's bot count for nothing.

Because PRs are now authored by the coordinator's bot, the reviewer bot can submit real APPROVED /
CHANGES REQUESTED states, and the owner's approval must use the canonical owner text above.

## Migration

1. Done (2026-11-27): create and install both apps. Open: narrow the installations to the seven repos.
2. Move the coordinator's GitHub calls to the coordinator app's installation tokens, and confirm
   that PRs, pushes, merges and job reruns work.
3. Move the reviewer key to the poster's own OS user, then route review posting through the poster as
   `rizzstack-reviewer[bot]` (`post_mode: auto_reject`). The first line keeps the canonical text form
   until step 4, because the gates still parse text.
4. Gate PR (owner + outside review): trust logins as above. Re-vendor to all six product repos.
5. **Remove the owner's personal token from the coordinator host.** Until this step, the
   coordinator can still act as the owner, and the split protects nothing.
