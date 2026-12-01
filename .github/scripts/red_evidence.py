#!/usr/bin/env python3
"""red-evidence: report whether a contract's RED set failed case by case.

This module is the RED stub.  The behaviour is specified by
``tests/test_red_evidence.py`` (wave 2, ``red-evidence``): the evaluator is
pure so the "a parent PASSED line is not red evidence" rule is proven without
running pytest, and the workflow is a thin runner around it.
"""

import sys


def parse_report(text):
    """The pytest report entries as ``[{"outcome", "test", "detail"}]``."""
    raise NotImplementedError("red_evidence.parse_report is not implemented yet")


def evaluate(contract, report_text):
    """The per-criterion verdict for one contract at its RED commit."""
    raise NotImplementedError("red_evidence.evaluate is not implemented yet")


def render_summary(result):
    """The markdown summary: contract id, hash, red sha and one row per case."""
    raise NotImplementedError("red_evidence.render_summary is not implemented yet")


if __name__ == "__main__":
    sys.exit("red_evidence: not implemented")
