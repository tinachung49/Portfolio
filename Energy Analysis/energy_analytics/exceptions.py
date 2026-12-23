"""Custom exception hierarchy for the energy_analytics package.

Allows callers to distinguish between CSV data/schema failures, query filter
errors, summarization input errors, and visualization configuration mistakes
rather than catching generic built-in exceptions.
"""


class EnergyAnalyticsError(Exception):
    """Base exception for all domain-specific errors in energy_analytics."""


class EnergyDataError(EnergyAnalyticsError):
    """Raised when an energy readings or config CSV is missing, empty, or malformed."""


class EnergyQueryError(EnergyAnalyticsError):
    """Raised when invalid filter parameters or timestamps are passed to EnergyQuery."""


class EnergySummarizationError(EnergyAnalyticsError):
    """Raised when invalid group_by columns or aggregation inputs are passed to EnergySummarizer."""


class EnergyVisualizationError(EnergyAnalyticsError):
    """Raised when invalid chart parameters (such as unsupported metrics or modes) are provided."""
