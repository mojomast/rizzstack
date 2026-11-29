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
| activity_main_at_ce6afd90.json | activity?ref=refs/heads/main&per_page=100 (51 entries, newest first; main at ce6afd90) | 5fad12e8223f3615 | 70a58ec8d920a0c8 |
| gate_authority_runs_list.json | actions/workflows/gate-authority.yml/runs?event=pull_request_target | e222d6df86cf344d | 6e1438af631647af |
| compare_82e0c6d5_f10ce4fb.json | compare/82e0c6d5...f10ce4fb (what the OLD lane read) | ca3ef246d3c06456 | 804b3aa8fef29b6d |
| compare_82e0c6d5_ce6afd90.json | compare/82e0c6d5...ce6afd90 (what the OLD lane read) | d3479a26b31edef2 | f627b39955d804cd |

The activity page (owner decision t1810u) replaces the two git/commits payloads (the base tip's committer date is no longer used). It was scrubbed by `scrub_activity.py` (kept: id, before, after, ref, timestamp, activity_type, actor.login). Tests serve the page as it stood when main moved to a given tip (the recorded page minus the newer entries); the push/force_push/stale cases clone the newest entry and change only the named field.
