"""Marks the slowest tests (whole-page runs and hourly sizing) so ``pytest -m "not slow"`` gives a quick check.
The warm-up after a restart (ghe_web/page/warmup.py) is switched off for the page tests."""
import os

import pytest

os.environ["GHE_WARM_UP"] = "0"

SLOW = {"test_app_views.py", "test_hourly.py"}
SLOW_TESTS = {"test_sensitivity", "test_excel_workbook", "test_curve_changes_the_design", "test_zip_bundle",
              "test_pdf_report", "test_reports", "test_size_the_number_of_boreholes_for_a_maximum_length"}


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: takes several seconds (deselect with -m 'not slow')")


def pytest_collection_modifyitems(items):
    for item in items:
        if item.path.name in SLOW or item.originalname in SLOW_TESTS:
            item.add_marker(pytest.mark.slow)
