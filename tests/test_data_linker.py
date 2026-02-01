"""Tests for data linking module."""
import pytest
import pandas as pd
from datetime import datetime, timezone

from src.data_linker import (
    link_prs_to_issues,
    calculate_linking_quality,
    create_combined_dataset,
    explode_jira_keys,
)


class TestExplodeJiraKeys:
    """Tests for exploding Jira keys from PR data."""

    def test_explode_single_key(self):
        """Should create one row for a PR with one Jira key."""
        prs_df = pd.DataFrame([
            {'number': 1, 'title': 'PR 1', 'jira_keys': ['PROJ-123']}
        ])

        result = explode_jira_keys(prs_df)

        assert len(result) == 1
        assert result.iloc[0]['jira_key'] == 'PROJ-123'

    def test_explode_multiple_keys(self):
        """Should create multiple rows for a PR with multiple Jira keys."""
        prs_df = pd.DataFrame([
            {'number': 1, 'title': 'PR 1', 'jira_keys': ['PROJ-123', 'PROJ-456']}
        ])

        result = explode_jira_keys(prs_df)

        assert len(result) == 2
        assert 'PROJ-123' in result['jira_key'].values
        assert 'PROJ-456' in result['jira_key'].values

    def test_explode_empty_keys(self):
        """Should handle PRs with no Jira keys."""
        prs_df = pd.DataFrame([
            {'number': 1, 'title': 'PR 1', 'jira_keys': []},
            {'number': 2, 'title': 'PR 2', 'jira_keys': ['PROJ-123']}
        ])

        result = explode_jira_keys(prs_df)

        # Only PR 2 should have a row (PR 1 has no keys)
        assert len(result) == 1
        assert result.iloc[0]['number'] == 2


class TestLinkPrsToIssues:
    """Tests for PR-to-Jira issue linking."""

    @pytest.fixture
    def sample_prs(self):
        """Create sample PR DataFrame."""
        return pd.DataFrame([
            {'number': 1, 'title': '[PROJ-123] Fix bug', 'author': 'dev1', 'jira_keys': ['PROJ-123']},
            {'number': 2, 'title': '[PROJ-456] Add feature', 'author': 'dev2', 'jira_keys': ['PROJ-456']},
            {'number': 3, 'title': 'No ticket PR', 'author': 'dev1', 'jira_keys': []},
        ])

    @pytest.fixture
    def sample_issues(self):
        """Create sample issues DataFrame."""
        return pd.DataFrame([
            {'key': 'PROJ-123', 'summary': 'Bug fix needed', 'status': 'Done', 'assignee': 'dev1'},
            {'key': 'PROJ-456', 'summary': 'New feature', 'status': 'In Progress', 'assignee': 'dev2'},
            {'key': 'PROJ-789', 'summary': 'Orphan issue', 'status': 'To Do', 'assignee': 'dev3'},
        ])

    def test_link_matching_keys(self, sample_prs, sample_issues):
        """Should link PRs to issues with matching Jira keys."""
        result = link_prs_to_issues(sample_prs, sample_issues)

        # Check that linked PRs have issue data
        linked = result[result['issue_key'].notna()]
        assert len(linked) == 2

    def test_preserve_unlinked_prs(self, sample_prs, sample_issues):
        """Should preserve PRs without Jira keys in result."""
        result = link_prs_to_issues(sample_prs, sample_issues)

        # PR 3 has no Jira keys
        unlinked = result[result['issue_key'].isna()]
        assert len(unlinked) == 1
        assert unlinked.iloc[0]['number'] == 3

    def test_link_includes_issue_fields(self, sample_prs, sample_issues):
        """Should include issue fields in linked data."""
        result = link_prs_to_issues(sample_prs, sample_issues)

        linked = result[result['issue_key'] == 'PROJ-123']
        assert len(linked) == 1
        assert linked.iloc[0]['issue_status'] == 'Done'
        assert linked.iloc[0]['issue_summary'] == 'Bug fix needed'


class TestCalculateLinkingQuality:
    """Tests for data linking quality calculation."""

    def test_all_linked(self):
        """Should return 100% when all PRs are linked."""
        linked_df = pd.DataFrame([
            {'number': 1, 'issue_key': 'PROJ-123', 'jira_keys': ['PROJ-123']},
            {'number': 2, 'issue_key': 'PROJ-456', 'jira_keys': ['PROJ-456']},
        ])

        quality = calculate_linking_quality(linked_df)

        assert quality['prs_with_jira_key'] == 2
        assert quality['prs_linked_to_issue'] == 2
        assert quality['link_rate'] == 100.0

    def test_partial_linking(self):
        """Should calculate correct rate for partial linking."""
        linked_df = pd.DataFrame([
            {'number': 1, 'issue_key': 'PROJ-123'},
            {'number': 2, 'issue_key': None},
            {'number': 3, 'issue_key': None},
        ])

        quality = calculate_linking_quality(linked_df)

        assert quality['total_prs'] == 3
        assert quality['prs_linked_to_issue'] == 1

    def test_no_prs(self):
        """Should handle empty DataFrame."""
        linked_df = pd.DataFrame(columns=['number', 'issue_key'])

        quality = calculate_linking_quality(linked_df)

        assert quality['total_prs'] == 0
        assert quality['link_rate'] == 0.0


class TestCreateCombinedDataset:
    """Tests for creating combined PR/issue dataset."""

    @pytest.fixture
    def sample_prs(self):
        """Create sample PR DataFrame with dates."""
        return pd.DataFrame([
            {
                'number': 1,
                'title': '[PROJ-123] Fix bug',
                'author': 'dev1',
                'jira_keys': ['PROJ-123'],
                'created_at': datetime(2024, 1, 15, tzinfo=timezone.utc),
                'merged_at': datetime(2024, 1, 16, tzinfo=timezone.utc),
                'merged': True,
                'lines_changed': 50,
            },
        ])

    @pytest.fixture
    def sample_issues(self):
        """Create sample issues DataFrame with dates."""
        return pd.DataFrame([
            {
                'key': 'PROJ-123',
                'summary': 'Bug fix needed',
                'status': 'Done',
                'assignee': 'dev1',
                'created': datetime(2024, 1, 10, tzinfo=timezone.utc),
                'resolved': datetime(2024, 1, 16, tzinfo=timezone.utc),
                'story_points': 3,
                'cycle_time_hours': 48.0,
            },
        ])

    def test_combined_has_pr_fields(self, sample_prs, sample_issues):
        """Combined dataset should include PR fields."""
        result = create_combined_dataset(sample_prs, sample_issues)

        assert 'pr_number' in result.columns
        assert 'pr_author' in result.columns
        assert 'pr_created_at' in result.columns

    def test_combined_has_issue_fields(self, sample_prs, sample_issues):
        """Combined dataset should include issue fields."""
        result = create_combined_dataset(sample_prs, sample_issues)

        assert 'issue_key' in result.columns
        assert 'issue_status' in result.columns
        assert 'issue_story_points' in result.columns

    def test_combined_calculates_lead_time(self, sample_prs, sample_issues):
        """Combined dataset should calculate lead time."""
        result = create_combined_dataset(sample_prs, sample_issues)

        # Lead time from issue created to PR merged
        # Jan 10 to Jan 16 = 6 days = 144 hours
        assert 'lead_time_hours' in result.columns
        lead_time = result.iloc[0]['lead_time_hours']
        assert lead_time == pytest.approx(144.0, rel=0.1)


class TestOrphanDetection:
    """Tests for detecting orphaned PRs and issues."""

    def test_identify_orphan_prs(self):
        """Should identify PRs without matching Jira issues."""
        prs_df = pd.DataFrame([
            {'number': 1, 'jira_keys': ['PROJ-123']},
            {'number': 2, 'jira_keys': ['PROJ-999']},  # No matching issue
        ])
        issues_df = pd.DataFrame([
            {'key': 'PROJ-123'},
        ])

        from src.data_linker import find_orphan_prs
        orphans = find_orphan_prs(prs_df, issues_df)

        assert len(orphans) == 1
        assert orphans.iloc[0]['number'] == 2

    def test_identify_orphan_issues(self):
        """Should identify issues without any linked PRs."""
        prs_df = pd.DataFrame([
            {'number': 1, 'jira_keys': ['PROJ-123']},
        ])
        issues_df = pd.DataFrame([
            {'key': 'PROJ-123'},
            {'key': 'PROJ-789'},  # No linked PR
        ])

        from src.data_linker import find_orphan_issues
        orphans = find_orphan_issues(prs_df, issues_df)

        assert len(orphans) == 1
        assert orphans.iloc[0]['key'] == 'PROJ-789'
