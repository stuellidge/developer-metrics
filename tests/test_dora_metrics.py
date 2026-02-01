"""Tests for DORA metrics calculation module."""
import pytest
import pandas as pd
from datetime import datetime, timezone, timedelta

from src.dora_metrics import (
    calculate_deployment_frequency,
    calculate_lead_time,
    calculate_change_failure_rate,
    calculate_mttr,
    classify_tier,
    calculate_all_dora_metrics,
)


class TestDeploymentFrequency:
    """Tests for deployment frequency calculation."""

    def test_daily_deployments(self):
        """Should calculate frequency for daily deployments."""
        # 7 deployments over 7 days = 1/day
        deployments = pd.DataFrame([
            {'deployed_at': datetime(2024, 1, i + 1, tzinfo=timezone.utc)}
            for i in range(7)
        ])

        freq = calculate_deployment_frequency(deployments, days=7)

        assert freq == pytest.approx(1.0, rel=0.1)

    def test_weekly_deployments(self):
        """Should calculate frequency for weekly deployments."""
        # 4 deployments over 28 days = 1/week
        deployments = pd.DataFrame([
            {'deployed_at': datetime(2024, 1, 1, tzinfo=timezone.utc)},
            {'deployed_at': datetime(2024, 1, 8, tzinfo=timezone.utc)},
            {'deployed_at': datetime(2024, 1, 15, tzinfo=timezone.utc)},
            {'deployed_at': datetime(2024, 1, 22, tzinfo=timezone.utc)},
        ])

        freq = calculate_deployment_frequency(deployments, days=28)

        assert freq == pytest.approx(1/7, rel=0.1)

    def test_no_deployments(self):
        """Should return 0 for no deployments."""
        deployments = pd.DataFrame(columns=['deployed_at'])

        freq = calculate_deployment_frequency(deployments, days=30)

        assert freq == 0.0

    def test_using_merged_prs_as_proxy(self):
        """Should work with merged PRs as deployment proxy."""
        prs = pd.DataFrame([
            {'merged_at': datetime(2024, 1, 1, tzinfo=timezone.utc), 'merged': True},
            {'merged_at': datetime(2024, 1, 2, tzinfo=timezone.utc), 'merged': True},
            {'merged_at': None, 'merged': False},
        ])

        freq = calculate_deployment_frequency(
            prs[prs['merged']],
            days=7,
            date_column='merged_at'
        )

        assert freq == pytest.approx(2/7, rel=0.1)


class TestLeadTime:
    """Tests for lead time calculation."""

    def test_simple_lead_time(self):
        """Should calculate lead time from first commit to deploy."""
        prs = pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged': True,
            }
        ])

        lead_time = calculate_lead_time(prs)

        # 24 hours
        assert lead_time['median_hours'] == 24.0

    def test_lead_time_with_multiple_prs(self):
        """Should calculate median lead time across multiple PRs."""
        prs = pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 1, 22, 0, tzinfo=timezone.utc),  # 12 hours
                'merged': True,
            },
            {
                'created_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 4, 10, 0, tzinfo=timezone.utc),  # 48 hours
                'merged': True,
            },
        ])

        lead_time = calculate_lead_time(prs)

        # Median of 12 and 48 = 30
        assert lead_time['median_hours'] == 30.0

    def test_lead_time_excludes_unmerged(self):
        """Should exclude unmerged PRs from lead time calculation."""
        prs = pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 2, tzinfo=timezone.utc),
                'merged': True,
            },
            {
                'created_at': datetime(2024, 1, 1, tzinfo=timezone.utc),
                'merged_at': None,
                'merged': False,
            },
        ])

        lead_time = calculate_lead_time(prs)

        assert lead_time['count'] == 1

    def test_lead_time_empty_df(self):
        """Should handle empty DataFrame."""
        prs = pd.DataFrame(columns=['created_at', 'merged_at', 'merged'])

        lead_time = calculate_lead_time(prs)

        assert lead_time['median_hours'] is None
        assert lead_time['count'] == 0


class TestChangeFailureRate:
    """Tests for change failure rate calculation."""

    def test_no_failures(self):
        """Should return 0% for no failures."""
        deployments = pd.DataFrame([
            {'is_failure': False},
            {'is_failure': False},
            {'is_failure': False},
        ])

        cfr = calculate_change_failure_rate(deployments)

        assert cfr == 0.0

    def test_some_failures(self):
        """Should calculate correct failure rate."""
        deployments = pd.DataFrame([
            {'is_failure': False},
            {'is_failure': True},
            {'is_failure': False},
            {'is_failure': False},
        ])

        cfr = calculate_change_failure_rate(deployments)

        assert cfr == 0.25  # 1/4 = 25%

    def test_all_failures(self):
        """Should return 100% for all failures."""
        deployments = pd.DataFrame([
            {'is_failure': True},
            {'is_failure': True},
        ])

        cfr = calculate_change_failure_rate(deployments)

        assert cfr == 1.0

    def test_empty_deployments(self):
        """Should return 0 for no deployments."""
        deployments = pd.DataFrame(columns=['is_failure'])

        cfr = calculate_change_failure_rate(deployments)

        assert cfr == 0.0


class TestMTTR:
    """Tests for Mean Time To Recovery calculation."""

    def test_simple_mttr(self):
        """Should calculate MTTR from incident data."""
        incidents = pd.DataFrame([
            {
                'started_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'resolved_at': datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),  # 2 hours
            },
            {
                'started_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'resolved_at': datetime(2024, 1, 2, 14, 0, tzinfo=timezone.utc),  # 4 hours
            },
        ])

        mttr = calculate_mttr(incidents)

        # Mean of 2 and 4 = 3 hours
        assert mttr['mean_hours'] == 3.0

    def test_mttr_with_unresolved(self):
        """Should exclude unresolved incidents."""
        incidents = pd.DataFrame([
            {
                'started_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'resolved_at': datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),  # 2 hours
            },
            {
                'started_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'resolved_at': None,  # Still open
            },
        ])

        mttr = calculate_mttr(incidents)

        assert mttr['mean_hours'] == 2.0
        assert mttr['count'] == 1

    def test_mttr_no_incidents(self):
        """Should handle no incidents."""
        incidents = pd.DataFrame(columns=['started_at', 'resolved_at'])

        mttr = calculate_mttr(incidents)

        assert mttr['mean_hours'] is None


class TestTierClassification:
    """Tests for DORA tier classification."""

    def test_elite_deployment_frequency(self):
        """Should classify >= 1/day as Elite."""
        tier = classify_tier('deployment_frequency', 1.0)
        assert tier == 'Elite'

        tier = classify_tier('deployment_frequency', 2.0)
        assert tier == 'Elite'

    def test_high_deployment_frequency(self):
        """Should classify >= 1/week as High."""
        tier = classify_tier('deployment_frequency', 1/7)
        assert tier == 'High'

        tier = classify_tier('deployment_frequency', 0.5)
        assert tier == 'High'

    def test_medium_deployment_frequency(self):
        """Should classify >= 1/month as Medium."""
        tier = classify_tier('deployment_frequency', 1/30)
        assert tier == 'Medium'

    def test_low_deployment_frequency(self):
        """Should classify < 1/month as Low."""
        tier = classify_tier('deployment_frequency', 1/60)
        assert tier == 'Low'

    def test_elite_lead_time(self):
        """Should classify < 24h as Elite."""
        tier = classify_tier('lead_time_hours', 12)
        assert tier == 'Elite'

    def test_low_lead_time(self):
        """Should classify > 1 month as Low."""
        tier = classify_tier('lead_time_hours', 1000)
        assert tier == 'Low'

    def test_elite_cfr(self):
        """Should classify <= 5% as Elite."""
        tier = classify_tier('change_failure_rate', 0.03)
        assert tier == 'Elite'

    def test_low_cfr(self):
        """Should classify > 20% as Low."""
        tier = classify_tier('change_failure_rate', 0.30)
        assert tier == 'Low'

    def test_elite_mttr(self):
        """Should classify < 1h as Elite."""
        tier = classify_tier('mttr_hours', 0.5)
        assert tier == 'Elite'


class TestCalculateAllMetrics:
    """Tests for calculating all DORA metrics at once."""

    @pytest.fixture
    def sample_data(self):
        """Create sample data for all metrics."""
        prs = pd.DataFrame([
            {
                'created_at': datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 2, 10, 0, tzinfo=timezone.utc),
                'merged': True,
            },
            {
                'created_at': datetime(2024, 1, 3, 10, 0, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 4, 10, 0, tzinfo=timezone.utc),
                'merged': True,
            },
        ])

        deployments = pd.DataFrame([
            {'deployed_at': datetime(2024, 1, 2, tzinfo=timezone.utc), 'is_failure': False},
            {'deployed_at': datetime(2024, 1, 4, tzinfo=timezone.utc), 'is_failure': False},
        ])

        incidents = pd.DataFrame([
            {
                'started_at': datetime(2024, 1, 5, 10, 0, tzinfo=timezone.utc),
                'resolved_at': datetime(2024, 1, 5, 12, 0, tzinfo=timezone.utc),
            },
        ])

        return {'prs': prs, 'deployments': deployments, 'incidents': incidents}

    def test_returns_all_metrics(self, sample_data):
        """Should return all four DORA metrics."""
        metrics = calculate_all_dora_metrics(
            prs_df=sample_data['prs'],
            deployments_df=sample_data['deployments'],
            incidents_df=sample_data['incidents'],
            days=30
        )

        assert 'deployment_frequency' in metrics
        assert 'lead_time' in metrics
        assert 'change_failure_rate' in metrics
        assert 'mttr' in metrics

    def test_includes_tier_classification(self, sample_data):
        """Should include tier for each metric."""
        metrics = calculate_all_dora_metrics(
            prs_df=sample_data['prs'],
            deployments_df=sample_data['deployments'],
            incidents_df=sample_data['incidents'],
            days=30
        )

        assert 'tier' in metrics['deployment_frequency']
        assert 'tier' in metrics['lead_time']
        assert 'tier' in metrics['change_failure_rate']
        assert 'tier' in metrics['mttr']
