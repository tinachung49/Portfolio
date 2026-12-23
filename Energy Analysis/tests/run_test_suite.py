"""Explicit unittest.TestSuite runner with a per-class breakdown summary."""

import sys
import unittest

# Unit test classes across all three subpackages
from tests.unit.query.test_query import TestEnergyQuery
from tests.unit.summarize.test_summarize import TestEnergySummarizer
from tests.unit.visualize.test_base import TestEnergyVisualizerBase
from tests.unit.visualize.test_barline import TestBarLineVisualizer
from tests.unit.visualize.test_heatmap import TestHeatmapVisualizer
from tests.unit.test_exceptions import TestExceptionHierarchy

# End-to-end stored-data integration test class
from tests.integration.test_e2e_energy_analytics import TestEnergyAnalyticsPipeline

TEST_CLASSES = [
    TestEnergyQuery,
    TestEnergySummarizer,
    TestEnergyVisualizerBase,
    TestBarLineVisualizer,
    TestHeatmapVisualizer,
    TestExceptionHierarchy,
    TestEnergyAnalyticsPipeline,
]


def build_suite() -> unittest.TestSuite:
    """Explicitly load all unit and integration test classes into a single TestSuite."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for test_cls in TEST_CLASSES:
        suite.addTests(loader.loadTestsFromTestCase(test_cls))
    return suite


def print_class_breakdown(result: unittest.TestResult) -> None:
    """Print a per-class summary of tests run, passed, and failed."""
    loader = unittest.TestLoader()
    failed_ids = {getattr(test, "test_case", test).id() for test, _ in result.failures + result.errors}

    print("\n" + "=" * 62)
    print(f"{'Test Class':<36} {'Total':>6} {'Passed':>8} {'Failed':>8}")
    print("-" * 62)

    for test_cls in TEST_CLASSES:
        cls_suite = loader.loadTestsFromTestCase(test_cls)
        test_ids = [t.id() for t in cls_suite]
        total = len(test_ids)
        failed = sum(1 for tid in test_ids if tid in failed_ids)
        passed = total - failed
        print(f"{test_cls.__name__:<36} {total:>6} {passed:>8} {failed:>8}")

    print("=" * 62)


if __name__ == "__main__":
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(build_suite())
    print_class_breakdown(result)
    sys.exit(0 if result.wasSuccessful() else 1)
