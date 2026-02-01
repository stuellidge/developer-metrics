"""Tests for Jira data collector module."""
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock

from src.jira_collector import (
    JiraCollector,
    build_jql_query,
    extract_status_transitions,
    transform_issue_to_dict,
)


class TestBuildJqlQuery:
    """Tests for JQL query construction."""

    def test_build_basic_project_query(self):
        """Should build basic JQL for a project."""
        jql = build_jql_query(project="PROJ")
        assert "project = PROJ" in jql

    def test_build_query_with_date_range(self):
        """Should include date range in JQL."""
        jql = build_jql_query(
            project="PROJ",
            created_after="2024-01-01",
            created_before="2024-03-01"
        )
        assert "created >= '2024-01-01'" in jql
        assert "created <= '2024-03-01'" in jql

    def test_build_query_with_status(self):
        """Should include status filter in JQL."""
        jql = build_jql_query(project="PROJ", status="Done")
        assert "status = 'Done'" in jql

    def test_build_query_with_issue_types(self):
        """Should include issue type filter in JQL."""
        jql = build_jql_query(project="PROJ", issue_types=["Story", "Bug"])
        assert "issuetype IN ('Story', 'Bug')" in jql

    def test_build_query_with_sprint(self):
        """Should include sprint filter in JQL."""
        jql = build_jql_query(project="PROJ", sprint="Sprint 10")
        assert "sprint = 'Sprint 10'" in jql

    def test_build_query_multiple_conditions(self):
        """Should combine multiple conditions with AND."""
        jql = build_jql_query(
            project="PROJ",
            status="Done",
            created_after="2024-01-01"
        )
        assert " AND " in jql


class TestExtractStatusTransitions:
    """Tests for changelog parsing to extract status transitions."""

    def test_extract_single_transition(self):
        """Should extract a single status transition."""
        changelog = {
            'histories': [
                {
                    'created': '2024-01-15T10:00:00.000+0000',
                    'items': [
                        {
                            'field': 'status',
                            'fromString': 'To Do',
                            'toString': 'In Progress'
                        }
                    ]
                }
            ]
        }
        transitions = extract_status_transitions(changelog)

        assert len(transitions) == 1
        assert transitions[0]['from_status'] == 'To Do'
        assert transitions[0]['to_status'] == 'In Progress'

    def test_extract_multiple_transitions(self):
        """Should extract multiple status transitions in order."""
        changelog = {
            'histories': [
                {
                    'created': '2024-01-15T10:00:00.000+0000',
                    'items': [{'field': 'status', 'fromString': 'To Do', 'toString': 'In Progress'}]
                },
                {
                    'created': '2024-01-16T14:00:00.000+0000',
                    'items': [{'field': 'status', 'fromString': 'In Progress', 'toString': 'Done'}]
                }
            ]
        }
        transitions = extract_status_transitions(changelog)

        assert len(transitions) == 2
        assert transitions[0]['to_status'] == 'In Progress'
        assert transitions[1]['to_status'] == 'Done'

    def test_ignore_non_status_changes(self):
        """Should ignore changelog items that aren't status changes."""
        changelog = {
            'histories': [
                {
                    'created': '2024-01-15T10:00:00.000+0000',
                    'items': [
                        {'field': 'assignee', 'fromString': 'User A', 'toString': 'User B'},
                        {'field': 'status', 'fromString': 'To Do', 'toString': 'In Progress'}
                    ]
                }
            ]
        }
        transitions = extract_status_transitions(changelog)

        assert len(transitions) == 1
        assert transitions[0]['field'] == 'status'

    def test_empty_changelog(self):
        """Should return empty list for empty changelog."""
        changelog = {'histories': []}
        transitions = extract_status_transitions(changelog)
        assert transitions == []

    def test_none_changelog(self):
        """Should return empty list for None changelog."""
        transitions = extract_status_transitions(None)
        assert transitions == []


class TestTransformIssueToDict:
    """Tests for Jira issue data transformation."""

    @pytest.fixture
    def mock_issue(self):
        """Create a mock Jira issue."""
        issue = {
            'key': 'PROJ-123',
            'fields': {
                'summary': 'Implement feature X',
                'description': 'Detailed description here',
                'status': {'name': 'Done'},
                'issuetype': {'name': 'Story'},
                'priority': {'name': 'High'},
                'assignee': {'displayName': 'John Doe', 'emailAddress': 'john@example.com'},
                'reporter': {'displayName': 'Jane Smith'},
                'created': '2024-01-10T09:00:00.000+0000',
                'updated': '2024-01-20T15:30:00.000+0000',
                'resolutiondate': '2024-01-20T15:30:00.000+0000',
                'customfield_10020': 5.0,  # Story points (common field)
                'labels': ['backend', 'api'],
                'components': [{'name': 'Auth'}],
            }
        }
        return issue

    def test_transform_basic_fields(self, mock_issue):
        """Should transform basic issue fields correctly."""
        result = transform_issue_to_dict(mock_issue)

        assert result['key'] == 'PROJ-123'
        assert result['summary'] == 'Implement feature X'
        assert result['status'] == 'Done'
        assert result['issue_type'] == 'Story'

    def test_transform_people_fields(self, mock_issue):
        """Should transform assignee and reporter fields."""
        result = transform_issue_to_dict(mock_issue)

        assert result['assignee'] == 'John Doe'
        assert result['reporter'] == 'Jane Smith'

    def test_transform_dates(self, mock_issue):
        """Should transform date fields correctly."""
        result = transform_issue_to_dict(mock_issue)

        assert result['created'] is not None
        assert result['resolved'] is not None

    def test_transform_handles_none_assignee(self, mock_issue):
        """Should handle unassigned issues."""
        mock_issue['fields']['assignee'] = None
        result = transform_issue_to_dict(mock_issue)

        assert result['assignee'] is None

    def test_transform_story_points(self, mock_issue):
        """Should extract story points from custom field."""
        result = transform_issue_to_dict(mock_issue, story_points_field='customfield_10020')

        assert result['story_points'] == 5.0

    def test_transform_labels(self, mock_issue):
        """Should transform labels correctly."""
        result = transform_issue_to_dict(mock_issue)

        assert 'backend' in result['labels']
        assert 'api' in result['labels']


class TestJiraCollector:
    """Tests for JiraCollector class."""

    @pytest.fixture
    def collector(self):
        """Create a JiraCollector instance with mocked Jira client."""
        with patch('src.jira_collector.Jira') as mock_jira:
            collector = JiraCollector(
                url="https://test.atlassian.net",
                email="test@example.com",
                api_token="fake-token"
            )
            collector.jira = mock_jira.return_value
            return collector

    def test_init_creates_jira_client(self):
        """Should create Jira client on initialization."""
        with patch('src.jira_collector.Jira') as mock_jira:
            collector = JiraCollector(
                url="https://test.atlassian.net",
                email="test@example.com",
                api_token="fake-token"
            )
            mock_jira.assert_called_once()

    def test_fetch_issues_calls_jql(self, collector):
        """Should call Jira API with JQL query."""
        collector.jira.jql.return_value = {'issues': [], 'total': 0}

        collector.fetch_issues("project = PROJ")

        collector.jira.jql.assert_called()

    def test_fetch_sprints_from_board(self, collector):
        """Should fetch sprints from a board."""
        mock_sprints = [
            {'id': 1, 'name': 'Sprint 1', 'state': 'closed'},
            {'id': 2, 'name': 'Sprint 2', 'state': 'active'},
        ]
        collector.jira.get_all_sprints_from_board.return_value = mock_sprints

        sprints = collector.fetch_sprints(board_id=123, count=2)

        assert len(sprints) <= 2

    def test_fetch_issue_changelog(self, collector):
        """Should fetch changelog for an issue."""
        mock_changelog = {'histories': []}
        collector.jira.get_issue_changelog.return_value = mock_changelog

        changelog = collector.fetch_issue_changelog("PROJ-123")

        collector.jira.get_issue_changelog.assert_called_with("PROJ-123")


class TestCycleTimeCalculation:
    """Tests for calculating cycle time from transitions."""

    def test_calculate_cycle_time_simple(self):
        """Should calculate cycle time from In Progress to Done."""
        transitions = [
            {
                'timestamp': datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc),
                'from_status': 'To Do',
                'to_status': 'In Progress'
            },
            {
                'timestamp': datetime(2024, 1, 17, 10, 0, tzinfo=timezone.utc),
                'from_status': 'In Progress',
                'to_status': 'Done'
            }
        ]

        from src.jira_collector import calculate_cycle_time
        cycle_time = calculate_cycle_time(transitions)

        # Should be 2 days = 48 hours
        assert cycle_time == 48.0

    def test_calculate_cycle_time_no_start(self):
        """Should return None if no 'In Progress' transition found."""
        transitions = [
            {
                'timestamp': datetime(2024, 1, 17, 10, 0, tzinfo=timezone.utc),
                'from_status': 'To Do',
                'to_status': 'Done'
            }
        ]

        from src.jira_collector import calculate_cycle_time
        cycle_time = calculate_cycle_time(transitions)

        assert cycle_time is None

    def test_calculate_cycle_time_not_done(self):
        """Should return None if issue not yet Done."""
        transitions = [
            {
                'timestamp': datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc),
                'from_status': 'To Do',
                'to_status': 'In Progress'
            }
        ]

        from src.jira_collector import calculate_cycle_time
        cycle_time = calculate_cycle_time(transitions)

        assert cycle_time is None
