"""Keep compact historical fixtures for chart and legacy workflow regressions.

Only the test suite can inject a smaller sample threshold. The unpatched app is
exercised separately for production disclosure and stale configuration inputs.
"""
from unittest.mock import patch
from flask import request


def small_samples(test, default):
    def threshold():
        return int(request.args.get('min_n', default))
    test.enterContext(patch('app.report_minimum', threshold))
