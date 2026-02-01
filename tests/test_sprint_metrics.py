"""Tests for sprint metrics calculation module."""
import pytest
import pandas as pd
from datetime import datetime, timezone

from src.sprint_metrics import (
    calculate_velocity,
    calculate_completion_rate,
    calculate_cycle_time_stats,
    calculate_moving_average,
    calculate_sprint_metrics,
)


class TestCalculateVelocity:
    """Tests for sprint velocity calculation."""

    def test_simple_velocity(self):
        """Should calculate velocity from completed story points."""
        sprints = pd.DataFrame([
            {'name': 'Sprint 1', 'completed_points': 20, 'committed_points': 25},
            {'name': 'Sprint 2', 'completed_points': 25, 'committed_points': 25},
            {'name': 'Sprint 3', 'completed_points': 22, 'committed_points': 25},
        ])

        velocity = calculate_velocity(sprints)

        assert velocity['average'] == pytest.approx(22.33, rel=0.1)
        assert velocity['total'] == 67

    def test_velocity_from_issues(self):
        """Should calculate velocity from issues with story points."""
        issues = pd.DataFrame([
            {'sprint': 'Sprint 1', 'story_points': 5, 'status': 'Done'},
            {'sprint': 'Sprint 1', 'story_points': 8, 'status': 'Done'},
            {'sprint': 'Sprint 1', 'story_points': 3, 'status': 'In Progress'},
            {'sprint': 'Sprint 2', 'story_points': 10, 'status': 'Done'},
        ])

        velocity = calculate_velocity(issues, points_column='story_points', status_column='status')

        # Sprint 1: 13 points done, Sprint 2: 10 points done
        assert velocity['by_sprint']['Sprint 1'] == 13
        assert velocity['by_sprint']['Sprint 2'] == 10

    def test_empty_sprints(self):
        """Should handle empty sprint data."""
        sprints = pd.DataFrame(columns=['name', 'completed_points'])

        velocity = calculate_velocity(sprints)

        assert velocity['average'] == 0
        assert velocity['total'] == 0


class TestCalculateCompletionRate:
    """Tests for sprint completion rate calculation."""

    def test_full_completion(self):
        """Should return 100% for fully completed sprints."""
        sprints = pd.DataFrame([
            {'committed_points': 20, 'completed_points': 20},
        ])

        rate = calculate_completion_rate(sprints)

        assert rate['average'] == 100.0

    def test_partial_completion(self):
        """Should calculate correct partial completion rate."""
        sprints = pd.DataFrame([
            {'committed_points': 20, 'completed_points': 15},  # 75%
            {'committed_points': 20, 'completed_points': 18},  # 90%
        ])

        rate = calculate_completion_rate(sprints)

        # Average of 75% and 90% = 82.5%
        assert rate['average'] == pytest.approx(82.5, rel=0.1)

    def test_over_completion(self):
        """Should handle over-completion (>100%)."""
        sprints = pd.DataFrame([
            {'committed_points': 20, 'completed_points': 25},
        ])

        rate = calculate_completion_rate(sprints)

        assert rate['average'] == 125.0

    def test_zero_commitment(self):
        """Should handle zero committed points."""
        sprints = pd.DataFrame([
            {'committed_points': 0, 'completed_points': 0},
        ])

        rate = calculate_completion_rate(sprints)

        assert rate['average'] == 0.0


class TestCalculateCycleTimeStats:
    """Tests for cycle time statistics calculation."""

    def test_basic_stats(self):
        """Should calculate median and percentiles."""
        issues = pd.DataFrame([
            {'cycle_time_hours': 24},
            {'cycle_time_hours': 48},
            {'cycle_time_hours': 72},
            {'cycle_time_hours': 96},
            {'cycle_time_hours': 120},
        ])

        stats = calculate_cycle_time_stats(issues)

        assert stats['median'] == 72
        assert stats['count'] == 5

    def test_outlier_filtering(self):
        """Should filter outliers when requested."""
        issues = pd.DataFrame([
            {'cycle_time_hours': 24},
            {'cycle_time_hours': 48},
            {'cycle_time_hours': 72},
            {'cycle_time_hours': 1000},  # Outlier
        ])

        stats = calculate_cycle_time_stats(issues, filter_outliers=True, outlier_threshold=2)

        # With outlier filtered, median should be around 48
        assert stats['median'] < 100

    def test_empty_data(self):
        """Should handle empty data."""
        issues = pd.DataFrame(columns=['cycle_time_hours'])

        stats = calculate_cycle_time_stats(issues)

        assert stats['median'] is None
        assert stats['count'] == 0


class TestCalculateMovingAverage:
    """Tests for moving average calculation."""

    def test_simple_moving_average(self):
        """Should calculate 3-period moving average."""
        series = pd.Series([10, 20, 30, 40, 50])

        ma = calculate_moving_average(series, window=3)

        # First two values are NaN (not enough data)
        assert pd.isna(ma.iloc[0])
        assert pd.isna(ma.iloc[1])
        # Third value: (10+20+30)/3 = 20
        assert ma.iloc[2] == 20
        # Fourth value: (20+30+40)/3 = 30
        assert ma.iloc[3] == 30

    def test_single_value(self):
        """Should handle single value series."""
        series = pd.Series([10])

        ma = calculate_moving_average(series, window=3)

        assert pd.isna(ma.iloc[0])

    def test_empty_series(self):
        """Should handle empty series."""
        series = pd.Series([], dtype=float)

        ma = calculate_moving_average(series, window=3)

        assert len(ma) == 0


class TestCalculateSprintMetrics:
    """Tests for comprehensive sprint metrics calculation."""

    @pytest.fixture
    def sample_issues(self):
        """Create sample issues DataFrame."""
        return pd.DataFrame([
            {
                'key': 'PROJ-1',
                'sprint': 'Sprint 1',
                'story_points': 5,
                'status': 'Done',
                'issue_type': 'Story',
                'cycle_time_hours': 48,
            },
            {
                'key': 'PROJ-2',
                'sprint': 'Sprint 1',
                'story_points': 3,
                'status': 'Done',
                'issue_type': 'Bug',
                'cycle_time_hours': 24,
            },
            {
                'key': 'PROJ-3',
                'sprint': 'Sprint 1',
                'story_points': 8,
                'status': 'In Progress',
                'issue_type': 'Story',
                'cycle_time_hours': None,
            },
            {
                'key': 'PROJ-4',
                'sprint': 'Sprint 2',
                'story_points': 5,
                'status': 'Done',
                'issue_type': 'Story',
                'cycle_time_hours': 72,
            },
        ])

    def test_returns_velocity(self, sample_issues):
        """Should include velocity metrics."""
        metrics = calculate_sprint_metrics(sample_issues)

        assert 'velocity' in metrics
        assert metrics['velocity']['by_sprint']['Sprint 1'] == 8  # 5+3 completed

    def test_returns_cycle_time(self, sample_issues):
        """Should include cycle time statistics."""
        metrics = calculate_sprint_metrics(sample_issues)

        assert 'cycle_time' in metrics
        assert metrics['cycle_time']['median'] is not None

    def test_returns_work_type_breakdown(self, sample_issues):
        """Should include work type distribution."""
        metrics = calculate_sprint_metrics(sample_issues)

        assert 'work_type_distribution' in metrics
        assert 'Story' in metrics['work_type_distribution']
        assert 'Bug' in metrics['work_type_distribution']

    def test_handles_empty_data(self):
        """Should handle empty issues data."""
        issues = pd.DataFrame(columns=['sprint', 'story_points', 'status', 'cycle_time_hours'])

        metrics = calculate_sprint_metrics(issues)

        assert metrics['velocity']['average'] == 0
