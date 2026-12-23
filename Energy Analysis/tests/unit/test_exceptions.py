import unittest

import energy_analytics

from energy_analytics.exceptions import (
    EnergyAnalyticsError,
    EnergyDataError,
    EnergyQueryError,
    EnergySummarizationError,
    EnergyVisualizationError,
)


class TestExceptionHierarchy(unittest.TestCase):
    """Unit tests verifying the custom exception hierarchy and top-level package exports."""

    def test_base_exception_inherits_from_builtin_exception(self):
        """[Normal] Verify EnergyAnalyticsError derives directly from Exception."""
        self.assertTrue(issubclass(EnergyAnalyticsError, Exception))

    def test_domain_exceptions_inherit_from_base_package_error(self):
        """[Normal] Verify all four subpackage exceptions inherit from EnergyAnalyticsError."""
        domain_exceptions = (
            EnergyDataError,
            EnergyQueryError,
            EnergySummarizationError,
            EnergyVisualizationError,
        )
        for exc_cls in domain_exceptions:
            with self.subTest(exception=exc_cls.__name__):
                self.assertTrue(issubclass(exc_cls, EnergyAnalyticsError))
                self.assertTrue(issubclass(exc_cls, Exception))
                with self.assertRaises(EnergyAnalyticsError):
                    raise exc_cls(f"Sample {exc_cls.__name__} message")

    def test_top_level_package_exports_and_all_integrity(self):
        """[Normal] Verify every symbol in energy_analytics.__all__ is importable and resolves."""
        expected_exports = {
            "EnergyAnalyticsError",
            "EnergyDataError",
            "EnergyQueryError",
            "EnergySummarizationError",
            "EnergyVisualizationError",
            "EnergyQuery",
            "EnergySummarizer",
            "summarize_energy",
            "EnergyVisualizer",
            "HeatmapVisualizer",
            "BarLineVisualizer",
            "plot_heatmap",
            "plot_barline",
        }
        self.assertEqual(set(energy_analytics.__all__), expected_exports)

        for name in energy_analytics.__all__:
            with self.subTest(export=name):
                self.assertTrue(hasattr(energy_analytics, name))
                self.assertIsNotNone(getattr(energy_analytics, name))


if __name__ == "__main__":
    unittest.main()
