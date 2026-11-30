# Recorded GitHub REST payloads for the L1 lane-gate tests

Recorded read-only from mojomast/rizzstack on 2026-11-29 (America/Toronto), scrubbed by `scrub_fixtures.py`
(URLs, node ids of every kind including check_suite_node_id, emails, personal names, app ids, owners and free-text bodies removed; every field the lane reads is kept as recorded).
Nothing is hand-written. Where a test needs a shape that did not occur (a same-named check from another suite),
it clones a recorded object and changes only the named field, and says so in the test.

| file | recorded endpoint | raw sha256 prefix | scrubbed sha256 prefix |
|---|---|---|---|
| run_46182271556.json | actions/runs/46182271556 | 156dc6ebd127e29f | 077aef5d297bb5a3 |
| check_suite_124931336077.json | check-suites/124931336077 | 91d304889c7ca23a | e35aad6c1b16312d |
| check_suite_124931336353.json | check-suites/124931336353 | 0e77850f30655c93 | 52bf7701a8549234 |
| check_runs_all_82e0c6d5.json | commits/82e0c6d5.../check-runs?filter=all | ac862378be644663 | 7f03470ab7ae004c |
| pull_56.json | pulls/56 | 8d455f4fb5d4dd8e | bc429b3064fa0f04 |
| issue_events_56.json | issues/56/events | 2ed7d7a927cbe509 | a39d57718ad6b47a |
| git_ref_main_at_ce6afd90.json | git/ref/heads/main (at ce6afd90) | c0a6407bf8d6623c | 0912b13491528296 |
| gate_authority_runs_list.json | actions/workflows/gate-authority.yml/runs?event=pull_request_target | e222d6df86cf344d | 6e1438af631647af |
| compare_82e0c6d5_f10ce4fb.json | compare/82e0c6d5...f10ce4fb (what the OLD lane read) | ca3ef246d3c06456 | 804b3aa8fef29b6d |
| compare_82e0c6d5_ce6afd90.json | compare/82e0c6d5...ce6afd90 (what the OLD lane read) | d3479a26b31edef2 | f627b39955d804cd |
| run_46303623366_attempt1.json | actions/runs/46303623366 (attempt 1, failure; Hermes) | 1ee487c10ca8ce33 | e571af96c4ecb30a |
| run_46303623366_attempt3.json | actions/runs/46303623366 (attempt 3, success; Hermes) | 3b97785b2a1201f3 | e48a9575d2fa8d50 |
| check_runs_2012e91f.json | commits/2012e91f.../check-runs (Hermes, after the relay) | 2cfb369ad531553d | e7e0f49b9e7d2842 |
| check_runs_2012e91f_before.json | commits/2012e91f.../check-runs (Hermes, before the relay) | 2c3d86ef42ede9a1 | 4c110a08bc563b29 |
| gate_authority_runs_list_pr57.json | actions/workflows/gate-authority.yml/runs (Hermes, after the relay) | b87ccb39d48965ac | 94e7a07b50e032ae |
| issue_events_57.json | issues/57/events (Hermes; empty) | 4f53cda18c2baa0c | 37517e5f3dc66819 |
| check_suite_125252662861.json | check-suites/125252662861 (the run's suite; box, read-only) | f3c3e56f3c49e2e8 | 4a97892354071d95 |
| check_suite_125252662876.json | check-suites/125252662876 (the pull_request-event suite; box, read-only) | bd4554ef2311c20f | 9de148f415d86251 |
| pull_57.json | pulls/57 (the C1 lease PR, merged; box, read-only) | 7ca07ad7da85db03 | 5fcd6460537c4ab1 |
| activity_main_at_32d800b4.json | activity?ref=refs/heads/main&per_page=100 (52 entries; main at 32d800b4; box, read-only) | 588d5b5b8659b245 | 3c4c9329d31c6ac5 |
| commits_head_pulls_clean.json | **not recorded**: rebuilt from pulls/56 (recorded) in the pulls/{n} shape; one PR (#56) | - | - |
| commits_head_pulls_sibling_closed.json | **not recorded**: rebuilt from pulls/56; #56 plus a second CLOSED PR (#99, id/number changed only) on the same head | - | - |
| commits_head_pulls_unreadable.json | **not recorded**: a scrubbed 404 body (`{"message": "Not Found"}`, documentation_url removed) | - | - |

The A1 fixtures (`commits_head_pulls_*`) are the one exception to "nothing is hand-written": the box's materials
contain no recording of `GET /repos/{repo}/commits/{head}/pulls` (only `pulls/56` and `pulls/57`). They are the
recorded `pull_56.json` object — the same `pulls/{n}` response shape the endpoint returns — scrubbed as before,
with the sibling a clone that changes only `id` and `number`. The unreadable case is a 404 body with the URL
removed. The tests serve them as the paged endpoint response; a full page is cloned in test code.

Recording of the open C1 lease PR (#57, owner decision t1813u): the run files, the head's check runs, the runs list and the
issue events were recorded by Hermes on 2026-11-29 (run 46303623366: attempt 1 a failure created 19:55:55Z, attempt 3 a
success after the relay, same created_at, run_started_at 20:04:02Z; `pull_requests[]` = #57, base main@ce6afd90, head
2012e91f) and checked against the sha256 list before use; the two check suites, `pulls/57` and the activity page are
read-only recordings by the box taken after the merge (the suites then show `pull_requests: []`, which is why the run
JSON comes from Hermes' recording and was never re-fetched). Scrubbed by the same scrub as the rest, plus `pull_requests[]`
reduced to number, head and base (ref, sha, repo name).

The activity page (owner decision t1810u) replaces the two git/commits payloads (the base tip's committer date is no longer used). It was scrubbed (kept: id, before, after, ref, timestamp, activity_type, actor.login) and now has 52 entries, the newest being the pr_merge of #57 (ce6afd90 to 32d800b4, 2026-11-29T20:05:57Z by the coordinator app); the 51 older entries are exactly the page recorded earlier. Tests serve the page as it stood when main moved to a given tip (the recorded page minus the newer entries); the push/force_push cases clone the newest entry and change only the named field.

Removed in r5: PLACEHOLDER.md and public_pull_requests_entry_shape.json (the open-PR entry is now recorded from rizzstack's own run), activity_main_at_ce6afd90.json (a prefix of the new page).
