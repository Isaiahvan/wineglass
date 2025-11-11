"""Additional widget types for the dashboard."""

from .widgets import (
    LeaderboardWidget,
    CohortWidget,
    ChurnPanelWidget,
    SparklineWidget,
    get_widget_renderer,
    WIDGET_RENDERERS,
)

__all__ = [
    "LeaderboardWidget",
    "CohortWidget",
    "ChurnPanelWidget",
    "SparklineWidget",
    "get_widget_renderer",
    "WIDGET_RENDERERS",
]

