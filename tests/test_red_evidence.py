"""Contract for the red-evidence report (wave 2).

The ``red-evidence`` job checks out each contract's RED commit, runs the
contract's tests, and reports whether the RED set failed case by case while
the regression pins kept passing.  It reports a check; it is not a required
check, and nothing here decides a merge.

Every case drives the pure evaluator, so the rule that a parent ``PASSED``
line is not red evidence is proven without running pytest.
"""

import hashlib
import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "red_evidence.py"
WORKFLOW = ROOT / ".github" / "workflows" / "red-evidence.yml"
CI = ROOT / ".github" / "workflows" / "gitleaks.yml"

TEST_ID = "tests/test_red_evidence.py::RedEvidenceFixture::test_red_case"
REGRESSION_ID = "tests/test_red_evidence.py::RedEvidenceFixture::test_pin"


def load_module():
    spec = importlib.util.spec_from_file_location("red_evidence_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def contract_document(criteria, red="a" * 40, contract_id="red-evidence"):
    return {
        "contract_version": "acdd/1",
        "id": contract_id,
        "title": "red-evidence",
        "source_rev": red,
        "scope": {
            "assigned_files": [".github/scripts/red_evidence.py"],
            "test_files": ["tests/test_red_evidence.py"],
            "prohibited": [],
            "read_only": [],
        },
        "acceptance_criteria": criteria,
    }


def red_criterion(test_id=TEST_ID, ac="AC-001"):
    return {"id": ac, "verification": "test", "regression": False, "tests": [test_id]}


def regression_criterion(test_id=REGRESSION_ID, ac="AC-002"):
    return {"id": ac, "verification": "test", "regression": True, "tests": [test_id]}


def report(*lines):
    return "\n".join(lines) + ("\n" if lines else "")


def canonical_hash(document):
    body = {key: value for key, value in document.items() if key != "review"}
    text = json.dumps(body, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class RedEvidenceEvaluationTests(unittest.TestCase):
    def evaluate(self, document, text):
        return load_module().evaluate(document, text)

    def test_a_parent_passed_line_is_not_red_evidence(self):
        document = contract_document([red_criterion()])
        result = self.evaluate(document, report("PASSED %s - ok" % TEST_ID))
        self.assertFalse(result["ok"])
        self.assertIn("red_not_demonstrated:%s" % TEST_ID, result["problems"])
        row = [item for item in result["criteria"] if item["test"] == TEST_ID][0]
        self.assertFalse(row["ok"])
        self.assertEqual(row["observed"], ["PASSED"])

    def test_a_subfailed_subtest_is_red_evidence(self):
        document = contract_document([red_criterion()])
        result = self.evaluate(
            document,
            report(
                "PASSED %s - parent" % TEST_ID,
                "SUBFAILED(p1) %s[p1] - AssertionError" % TEST_ID,
            ),
        )
        self.assertTrue(result["ok"], result["problems"])
        row = [item for item in result["criteria"] if item["test"] == TEST_ID][0]
        self.assertTrue(row["ok"])
        self.assertIn("SUBFAILED", " ".join(row["observed"]))

    def test_a_failed_line_is_red_evidence(self):
        document = contract_document([red_criterion()])
        result = self.evaluate(document, report("FAILED %s - AssertionError" % TEST_ID))
        self.assertTrue(result["ok"], result["problems"])

    def test_an_uncollected_red_test_fails_closed(self):
        document = contract_document([red_criterion()])
        result = self.evaluate(document, report("PASSED tests/other.py::test_other - ok"))
        self.assertFalse(result["ok"])
        self.assertIn("red_uncollected:%s" % TEST_ID, result["problems"])

    def test_a_failing_regression_pin_fails_the_report(self):
        document = contract_document(
            [red_criterion(), regression_criterion()]
        )
        result = self.evaluate(
            document,
            report(
                "FAILED %s - boom" % TEST_ID,
                "FAILED %s - broke the pin" % REGRESSION_ID,
            ),
        )
        self.assertFalse(result["ok"])
        self.assertIn("regression_failed:%s" % REGRESSION_ID, result["problems"])

    def test_a_passing_regression_pin_is_accepted(self):
        document = contract_document([red_criterion(), regression_criterion()])
        result = self.evaluate(
            document,
            report(
                "SUBFAILED(p) %s[p] - nope" % TEST_ID,
                "PASSED %s - ok" % REGRESSION_ID,
            ),
        )
        self.assertTrue(result["ok"], result["problems"])
        self.assertEqual(result["problems"], [])

    def test_a_contract_with_no_red_test_fails(self):
        document = contract_document([regression_criterion()])
        result = self.evaluate(document, report("PASSED %s - ok" % REGRESSION_ID))
        self.assertFalse(result["ok"])
        self.assertIn("red_set_empty", result["problems"])

    def test_the_summary_names_contract_hash_red_and_every_case(self):
        document = contract_document([red_criterion(), regression_criterion()])
        result = self.evaluate(
            document,
            report(
                "FAILED %s - AssertionError" % TEST_ID,
                "PASSED %s - ok" % REGRESSION_ID,
            ),
        )
        summary = load_module().render_summary(result)
        self.assertIn("red-evidence", summary)
        self.assertIn(canonical_hash(document), summary)
        self.assertIn(document["source_rev"], summary)
        self.assertIn("AC-001", summary)
        self.assertIn("AC-002", summary)
        self.assertIn("expected", summary)
        self.assertIn("observed", summary)

    def test_a_correct_report_is_accepted(self):
        document = contract_document([red_criterion(), regression_criterion()])
        result = self.evaluate(
            document,
            report(
                "SUBFAILED(case) %s[case] - AssertionError" % TEST_ID,
                "PASSED %s - ok" % REGRESSION_ID,
            ),
        )
        self.assertTrue(result["ok"], result["problems"])
        self.assertEqual(len(result["criteria"]), 2)

    def test_an_empty_or_malformed_report_fails_closed(self):
        document = contract_document([red_criterion(), regression_criterion()])
        for text in ("", "\n\n", "this is not a pytest report\n", "FAILED\n"):
            result = self.evaluate(document, text)
            self.assertFalse(result["ok"], repr(text))
            self.assertIn("no_report_cases", result["problems"], repr(text))

    def test_an_error_is_not_red_evidence(self):
        """A setup/teardown error, and a collection error, demonstrate nothing."""
        document = contract_document([red_criterion()])
        result = self.evaluate(document, report("ERROR %s - teardown error" % TEST_ID))
        self.assertFalse(result["ok"])
        self.assertIn("red_not_demonstrated:%s" % TEST_ID, result["problems"])

    def test_a_collection_error_is_never_red_evidence(self):
        document = contract_document([red_criterion()])
        result = self.evaluate(
            document,
            report("ERROR tests/test_red_evidence.py - ImportError while importing"),
        )
        self.assertFalse(result["ok"])
        self.assertIn("red_uncollected:%s" % TEST_ID, result["problems"])


class RedEvidenceTargetTests(unittest.TestCase):
    """The RED revision is validated before any test code runs (data, not shell)."""

    def test_a_red_branch_tip_is_a_valid_red_target(self):
        module = load_module()
        refs = "refs/heads/red/a %s\nrefs/heads/red/b %s\n" % ("a" * 40, "b" * 40)
        self.assertEqual(module.resolve_red_target("b" * 40, refs), "refs/heads/red/b")
        self.assertIsNone(module.resolve_red_target("c" * 40, refs))
        self.assertIsNone(module.resolve_red_target("not-a-sha", refs))
        self.assertIsNone(module.resolve_red_target("b" * 40, "refs/heads/main %s\n" % ("b" * 40)))

    def test_only_added_contract_json_files_are_read(self):
        module = load_module()
        diff = (
            "A\t.rizzstack/contracts/%s.json\n" % ("a" * 64)
            + "M\t.rizzstack/contracts/%s.json\n" % ("b" * 64)
            + "A\t.rizzstack/leases/other.json\n"
            + "A\ttests/test_other.py\n"
            + "A\t.rizzstack/contracts/not-a-hash.json\n"
        )
        self.assertEqual(
            module.added_contract_paths(diff),
            [".rizzstack/contracts/%s.json" % ("a" * 64)],
        )

    def test_the_test_child_environment_carries_no_token(self):
        module = load_module()
        ambient = {
            "PATH": "/usr/bin",
            "HOME": "/home/runner",
            "LANG": "C.UTF-8",
            "GITHUB_TOKEN": "secret",
            "GH_TOKEN": "secret",
            "ACTIONS_RUNTIME_TOKEN": "secret",
        }
        env = module.child_env(ambient)
        self.assertEqual(env["PATH"], "/usr/bin")
        for key in ("GITHUB_TOKEN", "GH_TOKEN", "ACTIONS_RUNTIME_TOKEN"):
            self.assertNotIn(key, env)
        self.assertEqual(set(env), {"PATH", "HOME", "LANG"})


class RedEvidenceWorkflowTests(unittest.TestCase):
    def text(self):
        self.assertTrue(WORKFLOW.is_file(), "missing .github/workflows/red-evidence.yml")
        return WORKFLOW.read_text(encoding="utf-8")

    def test_it_is_a_pull_request_report_with_a_stable_name(self):
        text = self.text()
        self.assertIn("pull_request:", text)
        self.assertNotIn("pull_request_target", text)
        self.assertRegex(text, r"(?m)^  red-evidence:\s*$")
        self.assertRegex(text, r"(?m)^    name:\s*red-evidence\s*$")
        self.assertRegex(text, r"timeout-minutes:\s*\d+")

    def test_it_is_read_only_and_uses_no_secrets(self):
        text = self.text()
        self.assertNotIn("secrets.", text)
        block = re.search(r"(?m)^permissions:\s*\n((?:[ \t]+.*\n)+)", text)
        self.assertIsNotNone(block)
        self.assertNotIn("write", block.group(1))

    def test_every_action_is_pinned_and_the_token_is_dropped(self):
        text = self.text()
        for ref in re.findall(r"(?m)^\s*-?\s*uses:\s*(\S+)", text):
            if ref.startswith("./"):
                continue
            self.assertRegex(ref, r"@[0-9a-f]{40}$", ref)
        for block in re.findall(
            r"(?ms)^\s*-?\s*uses:\s*actions/checkout@[^\n]*\n((?:\s+.*\n)+?)(?=\s*-|\Z)",
            text,
        ):
            self.assertIn("persist-credentials: false", block)

    def test_it_is_reported_and_not_required(self):
        """Reporting-only: ci-gate must not need the new job yet."""
        ci = CI.read_text(encoding="utf-8")
        gate = ci.split("  ci-gate:", 1)[1]
        needs = gate.split("needs:", 1)[1].split("runs-on:", 1)[0]
        self.assertNotIn("red-evidence", needs)

class RedEvidenceR3Tests(unittest.TestCase):
    """The review round's three real findings, as tests.

    Test code comes from the pull request, so its stdout can lie: the runner
    keeps the machine-readable result in a file outside the worktree, executes
    pytest from an argv list, refuses a pin that sub-failed, and fails closed on
    a malformed record while ignoring harmless unknown lines.
    """

    def evaluate(self, document, text):
        return load_module().evaluate(document, text)

    def test_the_junit_path_is_outside_the_worktree(self):
        module = load_module()
        worktree = Path("/home/runner/work/rizzstack/rizzstack")
        path = Path(module.junit_path(str(worktree)))
        self.assertNotEqual(path, worktree)
        self.assertNotIn(worktree, path.parents, "the junit file must live outside the worktree")

    def test_pytest_is_run_from_argv_with_the_junit_file(self):
        module = load_module()
        argv = module.pytest_argv(["tests/test_red_evidence.py"], "/tmp/red-evidence/junit.xml")
        self.assertIsInstance(argv, list)
        self.assertTrue(all(isinstance(part, str) for part in argv))
        self.assertIn("--junitxml=/tmp/red-evidence/junit.xml", argv)
        self.assertEqual(argv[0], "python3", argv)

    def test_a_regression_pin_with_a_subfailed_fails_the_report(self):
        document = contract_document([red_criterion(), regression_criterion()])
        result = self.evaluate(
            document,
            report(
                "SUBFAILED(p) %s[p] - nope" % TEST_ID,
                "PASSED %s - parent" % REGRESSION_ID,
                "SUBFAILED(q) %s[q] - broke" % REGRESSION_ID,
            ),
        )
        self.assertFalse(result["ok"])
        self.assertIn("regression_subfailed:%s" % REGRESSION_ID, result["problems"])

    def test_a_malformed_result_record_fails_closed(self):
        document = contract_document([red_criterion()])
        result = self.evaluate(
            document,
            report("FAILED %s - AssertionError" % TEST_ID, "SUBFAILED( %s - truncated" % TEST_ID),
        )
        self.assertFalse(result["ok"])
        self.assertIn("malformed_record", result["problems"])

    def test_a_harmless_unknown_line_is_ignored(self):
        document = contract_document([red_criterion(), regression_criterion()])
        result = self.evaluate(
            document,
            report(
                "== 3 failed, 1 passed in 0.12s ==",
                "FAILED %s - AssertionError" % TEST_ID,
                "PASSED %s - ok" % REGRESSION_ID,
            ),
        )
        self.assertTrue(result["ok"], result["problems"])
        self.assertNotIn("malformed_record", result["problems"])

class RedEvidenceJobSplitTests(unittest.TestCase):
    """The trust boundary between untrusted test code and the parser.

    The runner controls the junit it writes: it only ever runs the RED commit
    (main plus the owner-approved frozen tests), so the split protects the
    token and the parser, not junit authenticity.  These are static checks on
    the workflow, because the properties are permissions and job shape.
    """

    RUNNER = "red-evidence-runner:"
    PARSER = "  red-evidence:"

    def text(self):
        self.assertTrue(WORKFLOW.is_file(), "missing .github/workflows/red-evidence.yml")
        return WORKFLOW.read_text(encoding="utf-8")

    def block(self, marker):
        text = self.text()
        start = text.find(marker)
        self.assertNotEqual(start, -1, "missing job %r" % marker.strip())
        rest = text[start + len(marker):]
        match = re.search(r"(?m)^  [A-Za-z0-9_-]+:\s*$", rest)
        return rest[: match.start()] if match else rest

    def test_the_runner_job_is_read_only_and_carries_no_token(self):
        block = self.block(self.RUNNER)
        self.assertRegex(block, r"(?m)^\s+contents:\s*read\s*$")
        self.assertNotRegex(block, r"(?m)^\s+[A-Z_]*TOKEN\b")
        self.assertNotIn("secrets.", block)
        self.assertNotRegex(block, r"(?m)^\s+[a-z-]+:\s*write\s*$")

    def test_the_runner_job_uploads_the_junit_artifact(self):
        block = self.block(self.RUNNER)
        self.assertRegex(block, r"uses:\s*actions/upload-artifact@[0-9a-f]{40}")
        self.assertRegex(block, r"(?ms)with:\s*\n(?:\s+.*\n)*?\s+path:.*junit")

    def test_the_runner_job_only_ever_checks_out_the_red_commit(self):
        block = self.block(self.RUNNER)
        refs = re.findall(r"(?m)^\s+ref:\s*(\S.*)$", block)
        self.assertTrue(refs, "the runner must pin the commit it runs")
        for ref in refs:
            self.assertIn("RED", ref.upper(), "the runner checked out something other than the RED commit: %s" % ref)
            self.assertNotIn("head.sha", ref)

    def test_the_parser_job_reads_the_base_ref_and_the_artifact(self):
        block = self.block(self.PARSER)
        refs = re.findall(r"(?m)^\s+ref:\s*(\S.*)$", block)
        self.assertTrue(refs, "the parser must pin the ref it reads")
        for ref in refs:
            self.assertIn("base", ref.lower(), "the parser checked out more than the base ref: %s" % ref)
            self.assertNotIn("head.sha", ref)
        self.assertRegex(block, r"uses:\s*actions/download-artifact@[0-9a-f]{40}")

    def test_the_parser_never_executes_test_code(self):
        block = self.block(self.PARSER)
        self.assertNotIn("pytest", block, "the parser must not run pytest")
        self.assertNotRegex(block, r"(?i)\bpython3?\s+-m\s+unittest")
        self.assertNotIn("RED_SHA", block.replace("RED", "LEAKED"))  # no RED handle in the parser

JUNIT_HEAD = '<?xml version="1.0" encoding="utf-8"?>\n<testsuites><testsuite name="pytest">\n'
JUNIT_TAIL = "</testsuite></testsuites>\n"


def junit_case(classname, name, outcome):
    if outcome == "PASSED":
        return '<testcase classname="%s" name="%s"/>' % (classname, name)
    tag = {"FAILED": "failure", "ERROR": "error", "SKIPPED": "skipped"}[outcome]
    return '<testcase classname="%s" name="%s"><%s message="m"/></testcase>' % (classname, name, tag)


class RedEvidenceHandoffTests(unittest.TestCase):
    """The handoff: the parser reads junit and the text report, and neither alone decides."""

    def module(self):
        return load_module()

    def test_the_parser_requires_the_text_cross_check(self):
        document = contract_document([red_criterion()])
        cases = [{"nodeid": TEST_ID, "outcome": "FAILED"}]
        result = self.module().evaluate_cases(document, cases, "")
        self.assertFalse(result["ok"])
        self.assertIn("cross_check_missing", result["problems"])

    def test_a_junit_text_conflict_fails_closed(self):
        document = contract_document([red_criterion()])
        cases = [{"nodeid": TEST_ID, "outcome": "FAILED"}]
        result = self.module().evaluate_cases(document, cases, report("PASSED %s - ok" % TEST_ID))
        self.assertFalse(result["ok"])
        self.assertIn("junit_text_conflict", result["problems"])

    def test_a_parent_passed_with_a_subfailed_child_in_junit_is_red(self):
        document = contract_document([red_criterion()])
        xml = JUNIT_HEAD + junit_case("tests.test_red_evidence.RedEvidenceFixture", "test_red_case", "PASSED")
        xml += junit_case("tests.test_red_evidence.RedEvidenceFixture", "test_red_case[p1]", "FAILED") + JUNIT_TAIL
        cases = self.module().parse_junit(xml)
        result = self.module().evaluate_cases(
            document, cases, report("PASSED %s - parent" % TEST_ID, "SUBFAILED(p1) %s[p1] - boom" % TEST_ID)
        )
        self.assertTrue(result["ok"], result["problems"])

    def test_unreadable_junit_fails_closed(self):
        document = contract_document([red_criterion()])
        cases = self.module().parse_junit("<testsuites><testsuite")
        result = self.module().evaluate_cases(document, cases if cases is not None else [], "")
        self.assertFalse(result["ok"])
        self.assertIn("junit_unreadable", result["problems"])


class RedEvidenceNonGoalTests(unittest.TestCase):
    """A non-goal stated as a test: this job never judges approval authenticity."""

    def test_it_judges_red_behaviour_only_and_never_reports_approval(self):
        document = contract_document([red_criterion()])
        document.pop("review", None)
        module = load_module()
        result = module.evaluate(document, report("FAILED %s - AssertionError" % TEST_ID))
        self.assertTrue(result["ok"], result["problems"])
        blob = (json.dumps(result) + module.render_summary(result) + WORKFLOW.read_text(encoding="utf-8")).lower()
        for word in ("approval", "authenticity", "approved_by", "owner_comment"):
            self.assertNotIn(word, blob, "red-evidence must not report on %r" % word)


if __name__ == "__main__":
    unittest.main()
