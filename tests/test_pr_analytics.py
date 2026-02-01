"""Tests for PR analytics module."""
import pytest
import pandas as pd
from datetime import datetime, timezone

from src.pr_analytics import (
    calculate_pr_cycle_time,
    categorize_pr_size,
    calculate_review_metrics,
    calculate_merge_rate,
    analyze_time_patterns,
    calculate_pr_analytics,
)


class TestCalculatePrCycleTime:
    """Tests for PR cycle time calculation."""

    def test_simple_cycle_time(self):
        """Should calculate cycle time from creation to merge."""
        prs = pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged': True,
            }
        ])

        result = calculate_pr_cycle_time(prs)

        assert result['median_hours'] == 24.0

    def test_cycle_time_multiple_prs(self):
        """Should calculate statistics across multiple PRs."""
        prs = pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 1, 22, 0, tzinfo=timezone.utc),  # 12h
                'merged': True,
            },
            {
                'created_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 3, 10, 0, tzinfo=timezone.utc),  # 24h
                'merged': True,
            },
            {
                'created_at': datetime(2024, 1, 3, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 5, 10, 0, tzinfo=timezone.utc),  # 48h
                'merged': True,
            },
        ])

        result = calculate_pr_cycle_time(prs)

        assert result['median_hours'] == 24.0
        assert result['count'] == 3

    def test_excludes_unmerged(self):
        """Should exclude unmerged PRs."""
        prs = pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged': True,
            },
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': None,
                'merged': False,
            },
        ])

        result = calculate_pr_cycle_time(prs)

        assert result['count'] == 1


class TestCategorizePrSize:
    """Tests for PR size categorization."""

    def test_xs_size(self):
        """Should categorize <= 10 lines as XS."""
        assert categorize_pr_size(5) == 'XS'
        assert categorize_pr_size(10) == 'XS'

    def test_s_size(self):
        """Should categorize 11-50 lines as S."""
        assert categorize_pr_size(11) == 'S'
        assert categorize_pr_size(50) == 'S'

    def test_m_size(self):
        """Should categorize 51-200 lines as M."""
        assert categorize_pr_size(51) == 'M'
        assert categorize_pr_size(200) == 'M'

    def test_l_size(self):
        """Should categorize 201-500 lines as L."""
        assert categorize_pr_size(201) == 'L'
        assert categorize_pr_size(500) == 'L'

    def test_xl_size(self):
        """Should categorize > 500 lines as XL."""
        assert categorize_pr_size(501) == 'XL'
        assert categorize_pr_size(1000) == 'XL'

    def test_zero_lines(self):
        """Should handle zero lines."""
        assert categorize_pr_size(0) == 'XS'

    def test_negative_lines(self):
        """Should handle negative (net deletions)."""
        assert categorize_pr_size(-10) == 'XS'


class TestCalculateReviewMetrics:
    """Tests for review metrics calculation."""

    def test_review_count(self):
        """Should calculate average review count per PR."""
        reviews = pd.DataFrame([
            {'pr_number': 1, 'reviewer': 'user1', 'state': 'APPROVED'},
            {'pr_number': 1, 'reviewer': 'user2', 'state': 'CHANGES_REQUESTED'},
            {'pr_number': 2, 'reviewer': 'user1', 'state': 'APPROVED'},
        ])

        result = calculate_review_metrics(reviews)

        # PR 1 has 2 reviews, PR 2 has 1 review, average = 1.5
        assert result['avg_reviews_per_pr'] == 1.5

    def test_unique_reviewers(self):
        """Should count unique reviewers."""
        reviews = pd.DataFrame([
            {'pr_number': 1, 'reviewer': 'user1', 'state': 'APPROVED'},
            {'pr_number': 2, 'reviewer': 'user1', 'state': 'APPROVED'},
            {'pr_number': 3, 'reviewer': 'user2', 'state': 'APPROVED'},
        ])

        result = calculate_review_metrics(reviews)

        assert result['unique_reviewers'] == 2

    def test_approval_rate(self):
        """Should calculate approval rate."""
        reviews = pd.DataFrame([
            {'pr_number': 1, 'reviewer': 'user1', 'state': 'APPROVED'},
            {'pr_number': 2, 'reviewer': 'user1', 'state': 'APPROVED'},
            {'pr_number': 3, 'reviewer': 'user2', 'state': 'CHANGES_REQUESTED'},
            {'pr_number': 4, 'reviewer': 'user2', 'state': 'COMMENTED'},
        ])

        result = calculate_review_metrics(reviews)

        # 2 APPROVED out of 4 reviews = 50%
        assert result['approval_rate'] == 50.0

    def test_empty_reviews(self):
        """Should handle empty reviews."""
        reviews = pd.DataFrame(columns=['pr_number', 'reviewer', 'state'])

        result = calculate_review_metrics(reviews)

        assert result['avg_reviews_per_pr'] == 0


class TestCalculateMergeRate:
    """Tests for merge rate calculation."""

    def test_all_merged(self):
        """Should return 100% when all PRs are merged."""
        prs = pd.DataFrame([
            {'merged': True, 'state': 'closed'},
            {'merged': True, 'state': 'closed'},
        ])

        rate = calculate_merge_rate(prs)

        assert rate == 100.0

    def test_partial_merge(self):
        """Should calculate correct partial rate."""
        prs = pd.DataFrame([
            {'merged': True, 'state': 'closed'},
            {'merged': False, 'state': 'closed'},
            {'merged': False, 'state': 'open'},
        ])

        rate = calculate_merge_rate(prs)

        # 1 merged out of 3 = 33.33%
        assert rate == pytest.approx(33.33, rel=0.1)

    def test_empty_prs(self):
        """Should handle empty PRs."""
        prs = pd.DataFrame(columns=['merged'])

        rate = calculate_merge_rate(prs)

        assert rate == 0.0


class TestAnalyzeTimePatterns:
    """Tests for time pattern analysis."""

    def test_hour_distribution(self):
        """Should calculate hour distribution."""
        prs = pd.DataFrame([
            {'created_at': datetime(2024, 1, 1, 9, 0, tzinfo=timezone.utc)},
            {'created_at': datetime(2024, 1, 2, 9, 0, tzinfo=timezone.utc)},
            {'created_at': datetime(2024, 1, 3, 14, 0, tzinfo=timezone.utc)},
        ])

        result = analyze_time_patterns(prs)

        assert result['by_hour'][9] == 2
        assert result['by_hour'][14] == 1

    def test_day_of_week_distribution(self):
        """Should calculate day of week distribution."""
        prs = pd.DataFrame([
            {'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc)},  # Monday
            {'created_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc)},  # Tuesday
            {'created_at': datetime(2024, 1, 6, 10, 0, tzinfo=timezone.utc)},  # Saturday
        ])

        result = analyze_time_patterns(prs)

        assert 'by_day_of_week' in result

    def test_weekend_vs_weekday(self):
        """Should calculate weekend vs weekday split."""
        prs = pd.DataFrame([
            {'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc)},  # Monday
            {'created_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc)},  # Tuesday
            {'created_at': datetime(2024, 1, 6, 10, 0, tzinfo=timezone.utc)},  # Saturday
        ])

        result = analyze_time_patterns(prs)

        assert result['weekend_count'] == 1
        assert result['weekday_count'] == 2


class TestCalculatePrAnalytics:
    """Tests for comprehensive PR analytics."""

    @pytest.fixture
    def sample_prs(self):
        """Create sample PRs DataFrame."""
        return pd.DataFrame([
            {
                'number': 1,
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged': True,
                'lines_changed': 50,
                'author': 'dev1',
            },
            {
                'number': 2,
                'created_at': datetime(2024, 1, 3, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 4, 10, 0, tzinfo=timezone.utc),
                'merged': True,
                'lines_changed': 200,
                'author': 'dev2',
            },
        ])

    @pytest.fixture
    def sample_reviews(self):
        """Create sample reviews DataFrame."""
        return pd.DataFrame([
            {'pr_number': 1, 'reviewer': 'dev2', 'state': 'APPROVED'},
            {'pr_number': 2, 'reviewer': 'dev1', 'state': 'APPROVED'},
        ])

    def test_returns_cycle_time(self, sample_prs, sample_reviews):
        """Should include cycle time metrics."""
        result = calculate_pr_analytics(sample_prs, sample_reviews)

        assert 'cycle_time' in result

    def test_returns_size_distribution(self, sample_prs, sample_reviews):
        """Should include size distribution."""
        result = calculate_pr_analytics(sample_prs, sample_reviews)

        assert 'size_distribution' in result
        assert 'S' in result['size_distribution']
        assert 'M' in result['size_distribution']

    def test_returns_review_metrics(self, sample_prs, sample_reviews):
        """Should include review metrics."""
        result = calculate_pr_analytics(sample_prs, sample_reviews)

        assert 'reviews' in result

    def test_handles_empty_data(self):
        """Should handle empty data."""
        prs = pd.DataFrame(columns=['number', 'created_at', 'merged_at', 'merged', 'lines_changed'])
        reviews = pd.DataFrame(columns=['pr_number', 'reviewer', 'state'])

        result = calculate_pr_analytics(prs, reviews)

        assert result['merge_rate'] == 0.0
