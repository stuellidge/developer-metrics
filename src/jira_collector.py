"""Jira data collection module for developer productivity metrics."""
from datetime import datetime, timezone
from typing import Optional

from atlassian import Jira
from tqdm import tqdm


def build_jql_query(
    project: Optional[str] = None,
    created_after: Optional[str] = None,
    created_before: Optional[str] = None,
    status: Optional[str] = None,
    issue_types: Optional[list[str]] = None,
    sprint: Optional[str] = None,
) -> str:
    """
    Build a JQL query string from parameters.

    Args:
        project: Project key (e.g., 'PROJ')
        created_after: Include issues created on or after this date (YYYY-MM-DD)
        created_before: Include issues created on or before this date (YYYY-MM-DD)
        status: Filter by status (e.g., 'Done')
        issue_types: List of issue types to include (e.g., ['Story', 'Bug'])
        sprint: Sprint name to filter by

    Returns:
        JQL query string
    """
    conditions = []

    if project:
        conditions.append(f"project = {project}")

    if created_after:
        conditions.append(f"created >= '{created_after}'")

    if created_before:
        conditions.append(f"created <= '{created_before}'")

    if status:
        conditions.append(f"status = '{status}'")

    if issue_types:
        types_str = ", ".join(f"'{t}'" for t in issue_types)
        conditions.append(f"issuetype IN ({types_str})")

    if sprint:
        conditions.append(f"sprint = '{sprint}'")

    return " AND ".join(conditions) if conditions else ""


def extract_status_transitions(changelog: Optional[dict]) -> list[dict]:
    """
    Extract status transitions from a Jira issue changelog.

    Args:
        changelog: Jira changelog dictionary with 'histories' key

    Returns:
        List of status transition dictionaries with timestamp, from_status, to_status
    """
    if not changelog or 'histories' not in changelog:
        return []

    transitions = []

    for history in changelog.get('histories', []):
        timestamp_str = history.get('created')
        timestamp = None
        if timestamp_str:
            # Parse Jira timestamp format
            try:
                timestamp = datetime.strptime(
                    timestamp_str.replace('+0000', '+00:00'),
                    '%Y-%m-%dT%H:%M:%S.%f%z'
                )
            except ValueError:
                try:
                    timestamp = datetime.strptime(
                        timestamp_str[:19],
                        '%Y-%m-%dT%H:%M:%S'
                    ).replace(tzinfo=timezone.utc)
                except ValueError:
                    pass

        for item in history.get('items', []):
            if item.get('field') == 'status':
                transitions.append({
                    'timestamp': timestamp,
                    'field': 'status',
                    'from_status': item.get('fromString'),
                    'to_status': item.get('toString'),
                })

    return transitions


def calculate_cycle_time(
    transitions: list[dict],
    start_statuses: list[str] = None,
    end_statuses: list[str] = None,
) -> Optional[float]:
    """
    Calculate cycle time in hours from status transitions.

    Args:
        transitions: List of status transitions from extract_status_transitions
        start_statuses: Statuses that indicate work started (default: ['In Progress'])
        end_statuses: Statuses that indicate work completed (default: ['Done'])

    Returns:
        Cycle time in hours, or None if not calculable
    """
    if not transitions:
        return None

    start_statuses = start_statuses or ['In Progress']
    end_statuses = end_statuses or ['Done']

    start_time = None
    end_time = None

    for transition in transitions:
        to_status = transition.get('to_status')
        timestamp = transition.get('timestamp')

        if to_status in start_statuses and start_time is None:
            start_time = timestamp

        if to_status in end_statuses:
            end_time = timestamp

    if start_time and end_time:
        delta = end_time - start_time
        return delta.total_seconds() / 3600  # Convert to hours

    return None


def transform_issue_to_dict(
    issue: dict,
    story_points_field: str = 'customfield_10020',
) -> dict:
    """
    Transform a Jira issue to a dictionary.

    Args:
        issue: Jira issue dictionary
        story_points_field: Custom field ID for story points

    Returns:
        Dictionary with normalized issue data
    """
    fields = issue.get('fields', {})

    # Parse dates
    created = None
    resolved = None

    if fields.get('created'):
        try:
            created = datetime.strptime(
                fields['created'].replace('+0000', '+00:00'),
                '%Y-%m-%dT%H:%M:%S.%f%z'
            )
        except ValueError:
            pass

    if fields.get('resolutiondate'):
        try:
            resolved = datetime.strptime(
                fields['resolutiondate'].replace('+0000', '+00:00'),
                '%Y-%m-%dT%H:%M:%S.%f%z'
            )
        except ValueError:
            pass

    # Extract nested fields safely
    status = fields.get('status', {})
    issue_type = fields.get('issuetype', {})
    priority = fields.get('priority', {})
    assignee = fields.get('assignee')
    reporter = fields.get('reporter', {})

    return {
        'key': issue.get('key'),
        'summary': fields.get('summary'),
        'description': fields.get('description'),
        'status': status.get('name') if status else None,
        'issue_type': issue_type.get('name') if issue_type else None,
        'priority': priority.get('name') if priority else None,
        'assignee': assignee.get('displayName') if assignee else None,
        'assignee_email': assignee.get('emailAddress') if assignee else None,
        'reporter': reporter.get('displayName') if reporter else None,
        'created': created,
        'resolved': resolved,
        'story_points': fields.get(story_points_field),
        'labels': fields.get('labels', []),
        'components': [c.get('name') for c in fields.get('components', [])],
    }


class JiraCollector:
    """Collects issue and sprint data from Jira API."""

    def __init__(
        self,
        url: str,
        email: str,
        api_token: str,
        story_points_field: str = 'customfield_10020',
    ):
        """
        Initialize the Jira collector.

        Args:
            url: Jira Cloud URL (e.g., https://company.atlassian.net)
            email: Jira account email
            api_token: Jira API token
            story_points_field: Custom field ID for story points
        """
        self.url = url
        self.email = email
        self.story_points_field = story_points_field
        self.jira = Jira(
            url=url,
            username=email,
            password=api_token,
            cloud=True
        )

    def fetch_issues(
        self,
        jql: str,
        max_results: int = 1000,
        show_progress: bool = True,
    ) -> list[dict]:
        """
        Fetch issues using a JQL query.

        Args:
            jql: JQL query string
            max_results: Maximum number of issues to fetch
            show_progress: Whether to show progress bar

        Returns:
            List of issue dictionaries
        """
        issues = []
        start_at = 0
        page_size = 100

        while True:
            result = self.jira.jql(
                jql,
                start=start_at,
                limit=min(page_size, max_results - len(issues)),
                expand='changelog'
            )

            batch = result.get('issues', [])
            if not batch:
                break

            for issue in batch:
                issue_dict = transform_issue_to_dict(issue, self.story_points_field)

                # Extract cycle time from changelog
                changelog = issue.get('changelog')
                if changelog:
                    transitions = extract_status_transitions(changelog)
                    issue_dict['cycle_time_hours'] = calculate_cycle_time(transitions)
                    issue_dict['transitions'] = transitions
                else:
                    issue_dict['cycle_time_hours'] = None
                    issue_dict['transitions'] = []

                issues.append(issue_dict)

            if show_progress:
                print(f"Fetched {len(issues)} / {result.get('total', '?')} issues")

            start_at += page_size

            if len(issues) >= max_results or len(issues) >= result.get('total', 0):
                break

        return issues

    def fetch_sprints(
        self,
        board_id: int,
        count: int = 6,
        state: Optional[str] = None,
    ) -> list[dict]:
        """
        Fetch sprints from a board.

        Args:
            board_id: Jira board ID
            count: Maximum number of sprints to return
            state: Filter by state ('active', 'closed', 'future')

        Returns:
            List of sprint dictionaries
        """
        sprints = self.jira.get_all_sprints_from_board(board_id)

        if state:
            sprints = [s for s in sprints if s.get('state') == state]

        # Sort by start date descending and take the most recent
        sprints = sorted(
            sprints,
            key=lambda s: s.get('startDate', ''),
            reverse=True
        )

        return sprints[:count]

    def fetch_sprint_issues(
        self,
        sprint_id: int,
        show_progress: bool = True,
    ) -> list[dict]:
        """
        Fetch all issues in a sprint.

        Args:
            sprint_id: Sprint ID
            show_progress: Whether to show progress bar

        Returns:
            List of issue dictionaries
        """
        jql = f"sprint = {sprint_id}"
        return self.fetch_issues(jql, show_progress=show_progress)

    def fetch_issue_changelog(self, issue_key: str) -> dict:
        """
        Fetch the changelog for a specific issue.

        Args:
            issue_key: Jira issue key (e.g., 'PROJ-123')

        Returns:
            Changelog dictionary
        """
        return self.jira.get_issue_changelog(issue_key)

    def fetch_issues_with_changelogs(
        self,
        jql: str,
        max_results: int = 1000,
        show_progress: bool = True,
    ) -> list[dict]:
        """
        Fetch issues with full changelog data for cycle time calculation.

        This method is more expensive but provides complete transition history.

        Args:
            jql: JQL query string
            max_results: Maximum number of issues to fetch
            show_progress: Whether to show progress bar

        Returns:
            List of issue dictionaries with cycle time calculated
        """
        # First fetch issues (changelog is included in expand)
        return self.fetch_issues(jql, max_results, show_progress)
