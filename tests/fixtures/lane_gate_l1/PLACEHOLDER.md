# PLACEHOLDER: the open-PR run fixture does not exist yet

The bound cases of `tests/test_lane_gate_l1.py` (`pull_request_entry()`) use a pull_requests[] entry **derived** from the recorded shape of a public same-repo run (`public_pull_requests_entry_shape.json`) and from PR #56's number, head and base. Every recorded rizzstack gate run so far (13 of 13) belongs to a closed PR, whose `pull_requests` is `[]`, so rizzstack has no recording of an open PR's run.

Before the final L1 contract hash is computed:
1. Open the C1 lease PR (Hermes prompt in `c1-r5/HERMES-PROMPT.md`, step 10 records the data read-only while the PR is open).
2. Replace `pull_request_entry()` with the recorded run for the lease PR's head: its `pull_requests[]`, `check_suite_id`, `created_at`, plus the suite, the base tip commit and the issue events.
3. Scrub with `scrub_fixtures.py`, add the files to `README.md`, and delete this file.

Until then the contract hash must not be computed or reported.
