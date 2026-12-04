# Outside review

An **outside review** is an independent check of one pull request at one head sha, done by a
reviewer that sits outside the author's pipeline. Since 2026-11-27 the reviewer is a role any agent
and any model can fill: the coordinator dispatches a **review bee** with the model configured for
the role, and the bee follows `skills/rizzstack-outside-review/SKILL.md`. This page is the coordinator's half
of the protocol: who may review, what the bee gets, how its verdict is checked, and how it reaches
GitHub.

## Who may review

- **Independence is about model family.** The reviewer's model family must differ from the
  author's. For a bee-authored slice, that's the family of the model that produced the patch; for
  a coordinator-authored PR, the coordinator's. The coordinator refuses to dispatch a review whose
  configured family equals the author's (`review_not_independent`).
- **The review sees evidence, not the author's reasoning.** The packet carries the diff, records
  and claims, never the author's transcript.
- **Advisory lanes are not reviewers.** Scheduled lanes that read PRs may comment findings. They
  never post a first line starting `APPROVE`, and nothing they write counts as a review.
- **The owner may review in person.** A human review counts as independent only with the
  independent form: `APPROVE (independent review — owner, human) at <sha>`. In the six product
  repos, whose gates still trust review text, that form posted from the owner's account counts. In
  rizzstack, `gate-authority` counts an independent approval only from `rizzstack-reviewer[bot]`
  (`policy/identities.md`), so the owner's review is relayed there, with the same first line and
  on the owner's typed yes.
  `APPROVE (owner) at <sha>` is an **owner attestation**: the lane requires it on sensitive
  paths, on top of the independent review. It never satisfies the non-slice review rule on its
  own (`independent_review()` in the gate accepts only `approve_independent`).

## Role configuration and routing

The coordinator's config names the role. The model aliases resolve through the launcher's
`models` map like any other bee model, so changing a reviewer model is a config change:

```json
{
  "roles": {
    "reviewer": {
      "models": [
        {"model": "<kimi alias, e.g. k3.1-pro>", "model_family": "kimi"},
        {"model": "<deepseek alias, e.g. nous:deepseek-v4.1-flash-1017>", "model_family": "deepseek"}
      ],
      "kind": "opencode",
      "budget": {"timeout_s": 2700, "max_tool_calls": 120},
      "identity": "rizzstack-reviewer",
      "post_mode": "auto_reject"
    }
  }
}
```

Routing is per PR, from the **author families** recorded for every commit on it:

- bee commits → the model recorded on the attempt; coordinator commits → the coordinator's
  model; anything else (another agent, a human, unknown) → `unknown`;
- the reviewer is the first listed model whose family appears in **no** author family (with the
  list above: Kimi by default, DeepSeek when Kimi wrote any part of the PR);
- if no listed family qualifies (both families authored, or an author is `unknown`), no review
  bee is dispatched: the PR goes to the owner or an outside reviewer (`review_not_independent`).

## Dispatch

1. **Build the packet** (layout in `skills/rizzstack-outside-review/SKILL.md` §1), entirely from trusted
   sources:
   - the GitHub API for the PR, files, check runs and prior reviews
   - the trusted gate run for `class` and `tier`
   - the verify store for records
   - the base branch for leases and contracts
   - canonical repos for `related/` copies
   
   `claims.md` is the coordinator's own report of the PR, written as claims to verify.
2. **Dispatch** a bee with `skills/rizzstack-outside-review/templates/review.brief.template.json` filled in:
   `source_rev` = the PR head, the role's model and budget, a read-only security profile, no push
   or API credentials, and network only to the model provider.
3. **Collect** `review/verdict.json` and `review/scratch/**` as the attempt's artifacts.

## Validation (before anything is posted)

The coordinator refuses the verdict and re-dispatches once (then reports to the owner) if:

- it doesn't validate against `skills/rizzstack-outside-review/verdict.schema.json`;
- `head_sha`, `repo` or `pr` differ from the packet, or the PR head has moved since dispatch (a
  moved head means a new review, never a carried verdict);
- `reviewer.model_family` equals the author's model family;
- a blocking finding cites evidence that isn't in the artifacts;
- the attempt wrote outside `review/verdict.json` and `review/scratch/**`.

## Posting

The coordinator posts one `COMMENT` review pinned to `commit_id = head_sha`. The **first line** is
fixed, and the gate parses it (`.github/scripts/lease_tamper.py` `parse_review_line`,
`tests/fixtures/review_lines.json`):

- approve: `APPROVE (independent review — <identity>, model family <family>) at <head sha>`
- changes_requested: `CHANGES REQUESTED (independent review — <identity>, model family <family>: <first blocking title>) at <head sha>`
- needs_owner: nothing is posted. The owner gets `summary` and `owner_decisions`.

The body is rendered from the verdict: summary, `checked`, blocking findings (with failure
scenarios), then follow-ups and nits. Evidence files are attached or linked from the attempt record.

`post_mode` decides who presses the button:

| post_mode | changes_requested | approve |
|---|---|---|
| `confirm` (default) | the owner confirms each batch | the owner confirms each batch |
| `auto_reject` | posted automatically | the owner confirms |
| `auto` | posted automatically | posted automatically, except for the paths below |

Whatever the mode, the owner confirms approvals on PRs that touch the gate or merge lane
(`.github/**`, `scripts/merge_lane_*`, the vendored `lease_tamper.py`), the deploy path
(`apply-update`, `deploy_payload.py`, `launcher-admin.ps1`, `start.ps1`), `.rizzstack/**`
(leases and contracts), or `policy/**`.

`auto` needs two things first: the reviewer posts under its own GitHub identity
(`policy/identities.md`), with the gate trusting that login, and **shadow calibration** is
complete. In shadow calibration, review bees review the same heads as the owner or outside
reviewer without posting, until ≥10 PRs (≥3 of them `gate_security` or `deploy_path`) show
zero missed blocking findings and at most 20% false blocks. The owner decides the promotion.
While reviews are posted from the owner's account, the gate can only trust their **text**, so
`post_mode` must stay `confirm` or `auto_reject`.

## Recording

Every verdict, posted or not, gets one line in the campaign record: repo#PR, head sha, verdict,
reviewer model/family, attempt id, and post status. For slice PRs with an ACDD contract, an approve
verdict is also recorded as signed REVIEW evidence (`hermes bundlebees tdd review <contract>
--reviewer <identity> --role reviewer --reviewer-key <enrolled key>`).

## Review rounds

Owner decision (2026-12-04): review rounds are bounded, so that hardening a test helper can't hold up a product change for days. The bound doesn't weaken any gate. PERF-P7 took 19 contract revisions, and the W4 lease took 14.

- **A round cap never clears a finding; it only escalates.** When the cap is reached, the open findings go to the owner. For each one he decides with one line: revise, or out of scope (recorded as a follow-up card). Until he decides, the finding stands. A CHANGES verdict is never turned into an approval: the gates still need a real APPROVE at the head.
- **Contracts:** at most 3 host review rounds per contract id before escalating.
- **Slices:** one fix round before escalating.
- **Always blocking, never subject to the cap:**
  - any change to a frozen test or RED file;
  - any path outside the lease's `assigned_files`;
  - a scope, authority or lease violation;
  - a credential or secret finding;
  - a failing required check.
- **Who proposes and who decides.** The outside-reviewer role proposes on the orchestrator channel, for each finding it believes is out of scope: the finding, the reason and the follow-up card. Only the owner decides. The independent reviewer is never overruled silently. If the owner rules a finding out of scope, the decision is recorded in the PR before any further review is requested.
- **Same branch, same open PR.** Every fix round lands as a fast-forward on the open PR's own branch, never on a new branch or a new PR. This covers only continuing an open PR: once a PR is closed, its branch is not reused for new work.
  - **Slice PRs** (a lease names the branch): that is the branch the lease names. A new branch per round has no lease, so `lease-tamper` refuses it.
  - **Non-slice PRs** (policy, docs, lease landings, scanner or CI config, where no lease names the branch): the PR's own head branch. `lease-tamper` checks these by an independent APPROVE at the exact head, not by a lease, so there is no leased branch to comply with.
- **One review at the final head.** Merge the base and finish any fix commits first, then request the review. A review at a head that is about to change is wasted.

## Review host backend

Since 2026-11-30 the role can also be filled by a **review host**: a separate machine running the
reviewerbee package, which reviews with an OpenAI model through the operator's existing OpenCode
login. Its model family is `openai`. Its results aren't yet `rizzstack.review-verdict/1`
verdicts, so the schema check in the validation list above can't apply; the host-specific checks
below replace it. Routing, posting rules and recording otherwise follow the sections above.

- **Request.** The coordinator connects over SSH with a key that is limited to one forced command
  and to the coordinator's source address. The only input is
  `review <owner/repo> <pr number> <head sha>`. The coordinator can't add a prompt, claims or
  evidence of its own; the host fetches the PR itself with a read-only token. The PR's title, body
  and files are still author-controlled, and the review treats them as untrusted. Requests run one
  at a time.
- **Repeats.** A repeat request returns the stored review (`cached` true) only when the packed
  input is byte-identical: same PR title and body, base, head, rubric, lessons and package
  version. If any of them changed, the host reviews again. The coordinator can't recompute the
  packed input, and neither `cached` nor its own reads before and after a request show which
  title, body and base the host actually fetched: they can change and change back in between.
  Until the host returns digests of the PR metadata it packed, and the coordinator matches them
  to its own snapshot, a host **approval** is `needs_owner`. Host change requests stay postable.
- **What the model sees.** One prompt, with no tools: the diff, selected changed-file text, PR
  title and body, mechanical checks, an optional codemap slice, the owner's rubric and the lessons
  scoped to that repository. Credential-shaped strings are replaced with `[REDACTED:<rule>]`. A
  private-key header, or the host's own token, stops the review before anything is sent.
- **What it doesn't see yet.** Check runs, prior reviews, verify records, leases and contracts:
  the rest of the packet described in `skills/rizzstack-outside-review/SKILL.md`. The review lists
  them under *Not checked*. A host can't make a finding about evidence it never saw, so what it
  lists can't decide whether its approval is enough. Two coordinator checks decide instead, from
  trusted sources rather than from the review:
  - **Required evidence.** From the gate's class and the changed paths: a slice, or a PR that adds
    or changes a lease or contract, needs evidence the host doesn't have. A host approval for it is
    `needs_owner` (nothing posted; the owner decides or a full-packet reviewer is dispatched). So
    is one for a PR whose correctness rests on CI results the host can't judge: a change to
    `.github/**`, `scripts/merge_lane_*`, the vendored `lease_tamper.py` or the deploy path, or
    to any path the gate's own tier line names under `gate_lane_script`. For any other PR, the
    coordinator reads the list of required checks from the base branch's rules on GitHub
    (rulesets and branch protection), not from the runs present at the head, and confirms each one
    except the review gate has a successful run at the head. If the list can't be read, or a
    required check has no successful run, the approval is `needs_owner`.
  - **Earlier blockers.** Every Blocking finding of every earlier change request on the PR, from
    any reviewer (its reviews on GitHub and the campaign record), gets an explicit disposition:
    *resolved*, citing the commit and the changed lines the coordinator checked against it; or
    *dismissed by the owner*, in the owner's own words on the PR. A later approval doesn't count as
    a disposition by itself. Any blocker without one makes a host approval `needs_owner`. The
    disposition table goes in the campaign record and in the body of the posted approval.
  - **Complete sources.** Both checks need complete inputs: the gate's class line at the head,
    the full changed-path list, every page of the PR's reviews, and a readable campaign record.
    If any of them is missing, malformed or cut short, the host approval is `needs_owner`; an
    empty disposition table proves nothing unless the sources behind it were complete.

  A host **change request** stays postable: its blockers stand on the evidence it cites.
- **Output.** JSON with `ok`, `repo`, `pr`, `head`, `model`, `cached`, `verdict`, `prompt_sha256`,
  `review_sha256`, `cache_key`, `redactions` and `review`. `prompt_sha256` is the SHA-256 of the
  exact redacted prompt the host published to its broker (routing line included); `cache_key`
  binds that digest to the repository, PR, head and model. The review is Markdown that starts
  with `VERDICT: APPROVE` or `VERDICT: REQUEST_CHANGES`, followed by Blocking, Non-blocking and
  Not checked.
- **Routing.** Not for a PR where any author family is `openai` (including coordinator commits
  when the coordinator runs an OpenAI model) or `unknown`: those go to the owner or another
  reviewer (`review_not_independent`).
- **Validation.** All of these, or nothing is posted (re-request once, then report to the owner):
  - `ok` is true, and `repo`, `pr` and `head` equal the request;
  - the review's first line is `VERDICT: APPROVE` or `VERDICT: REQUEST_CHANGES`, and the JSON
    `verdict` says the same (`APPROVE` or `REQUEST_CHANGES`); a mismatch is refused, never resolved
    either way;
  - the review has `Blocking:`, `Non-blocking:` and `Not checked:` sections, in that order, each
    with numbered findings or the word `none`; a missing or unparseable section is refused, never
    read as empty;
  - `REQUEST_CHANGES` has at least one Blocking finding, and `APPROVE` has `none`;
  - `prompt_sha256`, `review_sha256` and `cache_key` are present, each 64 lowercase hex
    characters; a missing or malformed digest is refused;
  - `cache_key` recomputes from the request, not from the reply: SHA-256 of the UTF-8 bytes of
    `["packed-v1", "<repo>", <pr>, "<head>", "<model>", "<prompt_sha256>"]` followed by one
    newline (JSON with `", "` separators; `pr` as a number), using the requested repo, PR and
    head. `model` must be the host's configured full-review model, or its light model when every
    changed path is a lease, contract, docs-parity or slop-baseline file;
  - `review_sha256` recomputes: SHA-256 over the ASCII bytes `review-v1`, one NUL byte, the 32
    raw bytes of `prompt_sha256` (hex-decoded), then the UTF-8 bytes of `review` exactly as
    returned;
  - `redactions` is a list of `{rule, path, line, length}` entries, never values. A non-empty list
    blocks posting an approval until the owner has said the redacted strings are test fixtures or
    examples;
  - the PR's live head still equals `head` at posting time.

  These checks show that the review, the prompt digest, the request and the model belong
  together. They can't show what the prompt contained: the coordinator never sees it, so for that
  it relies on the host, its packer and its redaction. Records call these digests *consistent*,
  not proof of the prompt's content.
- **Posting.** With the canonical first line and `model family openai`; a change request takes its
  title from the first Blocking finding. The body is the review verbatim, then model, cached,
  `prompt_sha256`, `review_sha256` and redactions, and for an approval the disposition table.
  Where a posted verdict counts depends on the repository's gate (`policy/identities.md`). In
  rizzstack, `gate-authority` counts an approval only from `rizzstack-reviewer[bot]`. In all seven
  factory repos the coordinator relays each verdict as `rizzstack-reviewer[bot]` — one verdict at a
  time and only on the owner's typed yes for that verdict — until the reviewer poster exists. In the
  six product repos, which still trust review text, a post from the owner's account on the owner's
  yes is equally acceptable. The coordinator never posts a verdict under its own identity and never
  relays one without that yes. Once the poster exists, it posts them as `rizzstack-reviewer` with `post_mode`
  `auto_reject` until shadow calibration is complete.
- **Recording.** One campaign-record line per verdict, as above, with the host's checked
  `review_sha256`, `prompt_sha256` and `cache_key` in place of an attempt id, and the post status (including
  "withheld" and why).

Two follow-ups make this backend a full peer of review bees: the host builds the standard packet
(with bundlebees' review-packet builder) and returns a `rizzstack.review-verdict/1` verdict, so the
same validator and poster handle it; and the package is published and pinned in the code map.

## Status and follow-ups

This page and `skills/rizzstack-outside-review/` define the protocol. Until the pieces below land, a human
operator or an outside agent can follow the same skill by hand: the packet assembled manually, the
verdict posted after the owner's yes.

1. Packet builder (bundlebees): `review-packet <repo>#<pr>` → the staged `review/` tree.
2. Review dispatch (hyvv/bundlebees): the `roles.reviewer` config, the independence check, and a
   read-only security profile for review bees.
3. Verdict validator and poster (bundlebees): schema validation, rendering, `post_mode`, and the
   campaign record line.
4. Reviewer identity: the `rizzstack-reviewer` GitHub App (`policy/identities.md`). The gate then
   accepts `approve_independent` only from that app's login or the owner's, instead of trusting the text.
5. Move `verdict.schema.json` to workflow `schemas/` as the canonical `rizzstack.review-verdict/1`.
