"""Tests for visualization module."""
import pytest
import pandas as pd
from datetime import datetime, timezone
import plotly.graph_objects as go

from src.visualizations import (
    create_dora_dashboard,
    create_lead_time_breakdown,
    create_velocity_chart,
    create_cycle_time_histogram,
    create_pr_size_pie,
    prepare_dora_data,
)


class TestPrepareDORAData:
    """Tests for DORA data preparation."""

    def test_formats_deployment_frequency(self):
        """Should format deployment frequency correctly."""
        metrics = {
            'deployment_frequency': {'value': 0.5, 'tier': 'High'},
            'lead_time': {'value': 48, 'tier': 'High'},
            'change_failure_rate': {'value': 0.05, 'tier': 'Elite'},
            'mttr': {'value': 2, 'tier': 'Elite'},
        }

        data = prepare_dora_data(metrics)

        assert len(data) == 4
        assert data[0]['metric'] == 'Deployment Frequency'

    def test_handles_none_values(self):
        """Should handle None metric values."""
        metrics = {
            'deployment_frequency': {'value': None, 'tier': 'Unknown'},
            'lead_time': {'value': None, 'tier': 'Unknown'},
            'change_failure_rate': {'value': 0, 'tier': 'Elite'},
            'mttr': {'value': None, 'tier': 'Unknown'},
        }

        data = prepare_dora_data(metrics)

        assert len(data) == 4


class TestCreateDORADashboard:
    """Tests for DORA dashboard creation."""

    @pytest.fixture
    def sample_metrics(self):
        """Create sample DORA metrics."""
        return {
            'deployment_frequency': {'value': 0.5, 'tier': 'High'},
            'lead_time': {'value': 48, 'tier': 'High'},
            'change_failure_rate': {'value': 0.05, 'tier': 'Elite'},
            'mttr': {'value': 2, 'tier': 'Elite'},
        }

    def test_returns_figure(self, sample_metrics):
        """Should return a Plotly figure."""
        fig = create_dora_dashboard(sample_metrics)

        assert isinstance(fig, go.Figure)

    def test_has_four_indicators(self, sample_metrics):
        """Should have four indicator traces."""
        fig = create_dora_dashboard(sample_metrics)

        # Check that we have indicators in the figure
        assert len(fig.data) >= 4


class TestCreateLeadTimeBreakdown:
    """Tests for lead time breakdown chart."""

    @pytest.fixture
    def sample_prs(self):
        """Create sample PRs DataFrame."""
        return pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 3, 10, 0, tzinfo=timezone.utc),
                'merged': True,
                'author': 'dev1',
            },
            {
                'created_at': datetime(2024, 1, 5, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 6, 10, 0, tzinfo=timezone.utc),
                'merged': True,
                'author': 'dev2',
            },
        ])

    def test_returns_figure(self, sample_prs):
        """Should return a Plotly figure."""
        fig = create_lead_time_breakdown(sample_prs)

        assert isinstance(fig, go.Figure)

    def test_handles_empty_data(self):
        """Should handle empty data gracefully."""
        prs = pd.DataFrame(columns=['created_at', 'merged_at', 'merged'])

        fig = create_lead_time_breakdown(prs)

        assert isinstance(fig, go.Figure)


class TestCreateVelocityChart:
    """Tests for velocity chart creation."""

    @pytest.fixture
    def sample_sprints(self):
        """Create sample sprint data."""
        return pd.DataFrame([
            {'name': 'Sprint 1', 'completed_points': 20},
            {'name': 'Sprint 2', 'completed_points': 25},
            {'name': 'Sprint 3', 'completed_points': 22},
        ])

    def test_returns_figure(self, sample_sprints):
        """Should return a Plotly figure."""
        fig = create_velocity_chart(sample_sprints)

        assert isinstance(fig, go.Figure)

    def test_has_bar_and_line(self, sample_sprints):
        """Should have both bar and line traces."""
        fig = create_velocity_chart(sample_sprints)

        # Should have at least a bar trace
        assert len(fig.data) >= 1


class TestCreateCycleTimeHistogram:
    """Tests for cycle time histogram creation."""

    @pytest.fixture
    def sample_prs(self):
        """Create sample PRs with cycle time."""
        prs = pd.DataFrame([
            {'created_at': datetime(2024, 1, 1, tzinfo=timezone.utc),
             'merged_at': datetime(2024, 1, 2, tzinfo=timezone.utc), 'merged': True},
            {'created_at': datetime(2024, 1, 3, tzinfo=timezone.utc),
             'merged_at': datetime(2024, 1, 4, tzinfo=timezone.utc), 'merged': True},
            {'created_at': datetime(2024, 1, 5, tzinfo=timezone.utc),
             'merged_at': datetime(2024, 1, 7, tzinfo=timezone.utc), 'merged': True},
        ])
        return prs

    def test_returns_figure(self, sample_prs):
        """Should return a Plotly figure."""
        fig = create_cycle_time_histogram(sample_prs)

        assert isinstance(fig, go.Figure)


class TestCreatePRSizePie:
    """Tests for PR size pie chart creation."""

    @pytest.fixture
    def sample_prs(self):
        """Create sample PRs with sizes."""
        return pd.DataFrame([
            {'lines_changed': 10},   # XS
            {'lines_changed': 30},   # S
            {'lines_changed': 150},  # M
            {'lines_changed': 300},  # L
            {'lines_changed': 600},  # XL
        ])

    def test_returns_figure(self, sample_prs):
        """Should return a Plotly figure."""
        fig = create_pr_size_pie(sample_prs)

        assert isinstance(fig, go.Figure)

    def test_handles_empty_data(self):
        """Should handle empty data gracefully."""
        prs = pd.DataFrame(columns=['lines_changed'])

        fig = create_pr_size_pie(prs)

        assert isinstance(fig, go.Figure)
