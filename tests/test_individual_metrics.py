"""Tests for individual contribution metrics module."""
import pytest
import pandas as pd
from datetime import datetime, timezone

from src.individual_metrics import (
    calculate_contribution_distribution,
    calculate_review_participation,
    detect_outliers,
    analyze_temporal_patterns,
    flag_burnout_risk,
    calculate_work_type_distribution,
    calculate_individual_metrics,
)


class TestCalculateContributionDistribution:
    """Tests for contribution distribution calculation."""

    def test_basic_distribution(self):
        """Should calculate PR counts per author."""
        prs = pd.DataFrame([
            {'author': 'dev1', 'merged': True},
            {'author': 'dev1', 'merged': True},
            {'author': 'dev2', 'merged': True},
            {'author': 'dev3', 'merged': False},
        ])

        result = calculate_contribution_distribution(prs)

        assert result['dev1']['pr_count'] == 2
        assert result['dev2']['pr_count'] == 1
        assert result['dev3']['pr_count'] == 1

    def test_includes_merge_rate(self):
        """Should calculate per-author merge rate."""
        prs = pd.DataFrame([
            {'author': 'dev1', 'merged': True},
            {'author': 'dev1', 'merged': False},
            {'author': 'dev2', 'merged': True},
        ])

        result = calculate_contribution_distribution(prs)

        assert result['dev1']['merge_rate'] == 50.0
        assert result['dev2']['merge_rate'] == 100.0

    def test_empty_data(self):
        """Should handle empty data."""
        prs = pd.DataFrame(columns=['author', 'merged'])

        result = calculate_contribution_distribution(prs)

        assert result == {}


class TestCalculateReviewParticipation:
    """Tests for review participation calculation."""

    def test_basic_participation(self):
        """Should calculate reviews per reviewer."""
        reviews = pd.DataFrame([
            {'reviewer': 'dev1', 'state': 'APPROVED'},
            {'reviewer': 'dev1', 'state': 'COMMENTED'},
            {'reviewer': 'dev2', 'state': 'APPROVED'},
        ])

        result = calculate_review_participation(reviews)

        assert result['dev1']['review_count'] == 2
        assert result['dev2']['review_count'] == 1

    def test_includes_approval_rate(self):
        """Should calculate approval rate per reviewer."""
        reviews = pd.DataFrame([
            {'reviewer': 'dev1', 'state': 'APPROVED'},
            {'reviewer': 'dev1', 'state': 'CHANGES_REQUESTED'},
            {'reviewer': 'dev2', 'state': 'APPROVED'},
        ])

        result = calculate_review_participation(reviews)

        assert result['dev1']['approval_rate'] == 50.0
        assert result['dev2']['approval_rate'] == 100.0


class TestDetectOutliers:
    """Tests for outlier detection."""

    def test_detects_high_outlier(self):
        """Should detect values above threshold."""
        df = pd.DataFrame({
            'name': ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'],
            'value': [10, 10, 10, 10, 10, 10, 10, 100],  # 100 is extreme outlier
        })

        high, low = detect_outliers(df, 'value', std_threshold=2)

        assert 'h' in high['name'].values
        assert len(low) == 0

    def test_detects_low_outlier(self):
        """Should detect values below threshold."""
        df = pd.DataFrame({
            'name': ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'],
            'value': [100, 100, 100, 100, 100, 100, 100, 10],  # 10 is extreme outlier
        })

        high, low = detect_outliers(df, 'value', std_threshold=2)

        assert 'h' in low['name'].values

    def test_no_outliers(self):
        """Should return empty when no outliers."""
        df = pd.DataFrame({
            'name': ['a', 'b', 'c'],
            'value': [10, 11, 12],
        })

        high, low = detect_outliers(df, 'value', std_threshold=2)

        assert len(high) == 0
        assert len(low) == 0


class TestAnalyzeTemporalPatterns:
    """Tests for temporal pattern analysis."""

    def test_late_night_count(self):
        """Should count late night work (10pm-6am)."""
        prs = pd.DataFrame([
            {'author': 'dev1', 'created_at': datetime(2024, 1, 1, 23, 0, tzinfo=timezone.utc)},
            {'author': 'dev1', 'created_at': datetime(2024, 1, 2, 5, 0, tzinfo=timezone.utc)},
            {'author': 'dev1', 'created_at': datetime(2024, 1, 3, 10, 0, tzinfo=timezone.utc)},
        ])

        result = analyze_temporal_patterns(prs)

        assert result['dev1']['late_night_count'] == 2

    def test_weekend_count(self):
        """Should count weekend work."""
        prs = pd.DataFrame([
            {'author': 'dev1', 'created_at': datetime(2024, 1, 6, 10, 0, tzinfo=timezone.utc)},  # Saturday
            {'author': 'dev1', 'created_at': datetime(2024, 1, 7, 10, 0, tzinfo=timezone.utc)},  # Sunday
            {'author': 'dev1', 'created_at': datetime(2024, 1, 8, 10, 0, tzinfo=timezone.utc)},  # Monday
        ])

        result = analyze_temporal_patterns(prs)

        assert result['dev1']['weekend_count'] == 2
        assert result['dev1']['weekday_count'] == 1


class TestFlagBurnoutRisk:
    """Tests for burnout risk flagging."""

    def test_flags_high_late_night(self):
        """Should flag developers with high late night activity."""
        patterns = {
            'dev1': {'late_night_count': 35, 'weekend_count': 5, 'total': 100},
            'dev2': {'late_night_count': 5, 'weekend_count': 2, 'total': 100},
        }

        flags = flag_burnout_risk(patterns, late_night_threshold=30, weekend_threshold=20)

        assert 'dev1' in flags
        assert 'late_night' in flags['dev1']['reasons']
        assert 'dev2' not in flags

    def test_flags_high_weekend(self):
        """Should flag developers with high weekend activity."""
        patterns = {
            'dev1': {'late_night_count': 5, 'weekend_count': 25, 'total': 100},
        }

        flags = flag_burnout_risk(patterns, late_night_threshold=30, weekend_threshold=20)

        assert 'dev1' in flags
        assert 'weekend' in flags['dev1']['reasons']

    def test_no_flags_when_below_threshold(self):
        """Should not flag when below thresholds."""
        patterns = {
            'dev1': {'late_night_count': 5, 'weekend_count': 5, 'total': 100},
        }

        flags = flag_burnout_risk(patterns, late_night_threshold=30, weekend_threshold=20)

        assert len(flags) == 0


class TestCalculateWorkTypeDistribution:
    """Tests for work type distribution calculation."""

    def test_basic_distribution(self):
        """Should calculate issue types per assignee."""
        issues = pd.DataFrame([
            {'assignee': 'dev1', 'issue_type': 'Story'},
            {'assignee': 'dev1', 'issue_type': 'Bug'},
            {'assignee': 'dev1', 'issue_type': 'Story'},
            {'assignee': 'dev2', 'issue_type': 'Bug'},
        ])

        result = calculate_work_type_distribution(issues)

        assert result['dev1']['Story'] == 2
        assert result['dev1']['Bug'] == 1
        assert result['dev2']['Bug'] == 1

    def test_handles_none_assignee(self):
        """Should handle unassigned issues."""
        issues = pd.DataFrame([
            {'assignee': 'dev1', 'issue_type': 'Story'},
            {'assignee': None, 'issue_type': 'Bug'},
        ])

        result = calculate_work_type_distribution(issues)

        assert 'dev1' in result
        assert None not in result or result.get(None) is None


class TestCalculateIndividualMetrics:
    """Tests for comprehensive individual metrics."""

    @pytest.fixture
    def sample_prs(self):
        """Create sample PRs."""
        return pd.DataFrame([
            {
                'author': 'dev1',
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged': True,
                'lines_changed': 100,
            },
            {
                'author': 'dev2',
                'created_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged': True,
                'lines_changed': 50,
            },
        ])

    @pytest.fixture
    def sample_reviews(self):
        """Create sample reviews."""
        return pd.DataFrame([
            {'reviewer': 'dev1', 'state': 'APPROVED'},
            {'reviewer': 'dev2', 'state': 'APPROVED'},
        ])

    @pytest.fixture
    def sample_issues(self):
        """Create sample issues."""
        return pd.DataFrame([
            {'assignee': 'dev1', 'issue_type': 'Story', 'status': 'Done'},
            {'assignee': 'dev2', 'issue_type': 'Bug', 'status': 'Done'},
        ])

    def test_returns_contributions(self, sample_prs, sample_reviews, sample_issues):
        """Should include contribution data."""
        result = calculate_individual_metrics(sample_prs, sample_reviews, sample_issues)

        assert 'contributions' in result
        assert 'dev1' in result['contributions']

    def test_returns_temporal_patterns(self, sample_prs, sample_reviews, sample_issues):
        """Should include temporal patterns."""
        result = calculate_individual_metrics(sample_prs, sample_reviews, sample_issues)

        assert 'temporal_patterns' in result

    def test_returns_burnout_flags(self, sample_prs, sample_reviews, sample_issues):
        """Should include burnout risk flags."""
        result = calculate_individual_metrics(sample_prs, sample_reviews, sample_issues)

        assert 'burnout_flags' in result
