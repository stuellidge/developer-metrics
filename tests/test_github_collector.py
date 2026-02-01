"""Tests for GitHub data collector module."""
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock
import pandas as pd

from src.github_collector import (
    extract_jira_keys,
    transform_pr_to_dict,
    GitHubCollector,
)


class TestExtractJiraKeys:
    """Tests for Jira key extraction from text."""

    def test_extract_single_key(self):
        """Should extract a single Jira key from text."""
        text = "Fix bug for PROJ-123"
        assert extract_jira_keys(text) == ["PROJ-123"]

    def test_extract_multiple_keys(self):
        """Should extract multiple Jira keys from text."""
        text = "Implements PROJ-123 and TEAM-456"
        result = extract_jira_keys(text)
        assert "PROJ-123" in result
        assert "TEAM-456" in result
        assert len(result) == 2

    def test_extract_from_pr_title_format(self):
        """Should extract key from common PR title format."""
        text = "[PROJ-123] Add new feature"
        assert extract_jira_keys(text) == ["PROJ-123"]

    def test_extract_with_lowercase_ignored(self):
        """Should not extract lowercase keys (not valid Jira format)."""
        text = "proj-123 is not valid"
        assert extract_jira_keys(text) == []

    def test_extract_with_numbers_in_project(self):
        """Should handle project keys with numbers."""
        text = "Related to ABC2-789"
        assert extract_jira_keys(text) == ["ABC2-789"]

    def test_extract_from_empty_string(self):
        """Should return empty list for empty string."""
        assert extract_jira_keys("") == []

    def test_extract_from_none(self):
        """Should return empty list for None input."""
        assert extract_jira_keys(None) == []

    def test_extract_no_duplicates(self):
        """Should not return duplicate keys."""
        text = "PROJ-123 is related to PROJ-123"
        assert extract_jira_keys(text) == ["PROJ-123"]

    def test_extract_from_branch_name_format(self):
        """Should extract from branch name formats."""
        text = "feature/PROJ-123-add-feature"
        assert extract_jira_keys(text) == ["PROJ-123"]


class TestTransformPrToDict:
    """Tests for PR data transformation."""

    @pytest.fixture
    def mock_pr(self):
        """Create a mock PR object."""
        pr = Mock()
        pr.number = 123
        pr.title = "[PROJ-456] Add new feature"
        pr.body = "This PR implements PROJ-456"
        pr.state = "closed"
        pr.merged = True
        pr.created_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        pr.merged_at = datetime(2024, 1, 16, 14, 30, 0, tzinfo=timezone.utc)
        pr.closed_at = datetime(2024, 1, 16, 14, 30, 0, tzinfo=timezone.utc)
        pr.additions = 100
        pr.deletions = 50
        pr.changed_files = 5

        # Mock user
        pr.user = Mock()
        pr.user.login = "developer1"

        # Mock base repo
        pr.base = Mock()
        pr.base.repo = Mock()
        pr.base.repo.full_name = "org/repo"

        # Mock head (branch info)
        pr.head = Mock()
        pr.head.ref = "feature/PROJ-456-add-feature"

        return pr

    def test_transform_basic_fields(self, mock_pr):
        """Should transform basic PR fields correctly."""
        result = transform_pr_to_dict(mock_pr)

        assert result['number'] == 123
        assert result['title'] == "[PROJ-456] Add new feature"
        assert result['author'] == "developer1"
        assert result['state'] == "closed"
        assert result['merged'] is True

    def test_transform_dates(self, mock_pr):
        """Should transform date fields correctly."""
        result = transform_pr_to_dict(mock_pr)

        assert result['created_at'] == datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        assert result['merged_at'] == datetime(2024, 1, 16, 14, 30, 0, tzinfo=timezone.utc)

    def test_transform_code_changes(self, mock_pr):
        """Should calculate lines changed correctly."""
        result = transform_pr_to_dict(mock_pr)

        assert result['additions'] == 100
        assert result['deletions'] == 50
        assert result['lines_changed'] == 150
        assert result['changed_files'] == 5

    def test_transform_extracts_jira_keys(self, mock_pr):
        """Should extract Jira keys from title, body, and branch."""
        result = transform_pr_to_dict(mock_pr)

        assert "PROJ-456" in result['jira_keys']

    def test_transform_handles_none_body(self, mock_pr):
        """Should handle PRs with no body."""
        mock_pr.body = None
        result = transform_pr_to_dict(mock_pr)

        assert result is not None
        assert "PROJ-456" in result['jira_keys']

    def test_transform_unmerged_pr(self, mock_pr):
        """Should handle unmerged PRs correctly."""
        mock_pr.merged = False
        mock_pr.merged_at = None

        result = transform_pr_to_dict(mock_pr)

        assert result['merged'] is False
        assert result['merged_at'] is None


class TestGitHubCollector:
    """Tests for GitHubCollector class."""

    @pytest.fixture
    def collector(self):
        """Create a GitHubCollector instance with mocked GitHub client."""
        with patch('src.github_collector.Github') as mock_github:
            collector = GitHubCollector("fake-token", "test-org")
            collector.github = mock_github.return_value
            return collector

    def test_init_creates_github_client(self):
        """Should create GitHub client on initialization."""
        with patch('src.github_collector.Github') as mock_github:
            collector = GitHubCollector("test-token", "test-org")
            mock_github.assert_called_once_with("test-token")

    def test_filter_prs_by_date(self, collector):
        """Should filter PRs by date correctly."""
        since_date = datetime(2024, 1, 1, tzinfo=timezone.utc)

        pr_old = Mock()
        pr_old.created_at = datetime(2023, 12, 15, tzinfo=timezone.utc)

        pr_new = Mock()
        pr_new.created_at = datetime(2024, 1, 15, tzinfo=timezone.utc)

        prs = [pr_old, pr_new]
        filtered = collector._filter_by_date(prs, since_date)

        assert len(filtered) == 1
        assert filtered[0].created_at == datetime(2024, 1, 15, tzinfo=timezone.utc)

    def test_get_repos_from_org(self, collector):
        """Should fetch repositories from organization."""
        mock_org = Mock()
        mock_repo = Mock()
        mock_repo.archived = False
        mock_org.get_repos.return_value = [mock_repo]
        collector.github.get_organization.return_value = mock_org

        repos = collector.get_repos()

        collector.github.get_organization.assert_called_once_with("test-org")
        assert len(repos) == 1

    def test_get_repos_excludes_archived(self, collector):
        """Should exclude archived repositories."""
        mock_org = Mock()
        active_repo = Mock()
        active_repo.archived = False
        archived_repo = Mock()
        archived_repo.archived = True
        mock_org.get_repos.return_value = [active_repo, archived_repo]
        collector.github.get_organization.return_value = mock_org

        repos = collector.get_repos()

        assert len(repos) == 1


class TestDateFiltering:
    """Tests for date filtering logic."""

    def test_filter_includes_boundary_date(self):
        """PRs created exactly on since_date should be included."""
        with patch('src.github_collector.Github'):
            collector = GitHubCollector("token", "org")

            since_date = datetime(2024, 1, 15, tzinfo=timezone.utc)
            pr = Mock()
            pr.created_at = datetime(2024, 1, 15, tzinfo=timezone.utc)

            filtered = collector._filter_by_date([pr], since_date)
            assert len(filtered) == 1

    def test_filter_excludes_before_date(self):
        """PRs created before since_date should be excluded."""
        with patch('src.github_collector.Github'):
            collector = GitHubCollector("token", "org")

            since_date = datetime(2024, 1, 15, tzinfo=timezone.utc)
            pr = Mock()
            pr.created_at = datetime(2024, 1, 14, tzinfo=timezone.utc)

            filtered = collector._filter_by_date([pr], since_date)
            assert len(filtered) == 0
