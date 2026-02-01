"""GitHub data collection module for developer productivity metrics."""
import re
from datetime import datetime, timezone
from typing import Optional

from github import Github
from tqdm import tqdm


def extract_jira_keys(text: Optional[str]) -> list[str]:
    """
    Extract Jira issue keys from text using regex pattern.

    Args:
        text: Text to search for Jira keys (PR title, body, branch name)

    Returns:
        List of unique Jira keys found (e.g., ['PROJ-123', 'TEAM-456'])
    """
    if not text:
        return []

    # Pattern: uppercase letters (optionally with numbers), dash, digits
    pattern = r'\b[A-Z][A-Z0-9]+-\d+\b'
    matches = re.findall(pattern, text)

    # Return unique keys while preserving order
    seen = set()
    unique_keys = []
    for key in matches:
        if key not in seen:
            seen.add(key)
            unique_keys.append(key)

    return unique_keys


def transform_pr_to_dict(pr) -> dict:
    """
    Transform a PyGithub PullRequest object to a dictionary.

    Args:
        pr: PyGithub PullRequest object

    Returns:
        Dictionary with normalized PR data
    """
    # Extract Jira keys from title, body, and branch name
    jira_keys = set()
    jira_keys.update(extract_jira_keys(pr.title))
    jira_keys.update(extract_jira_keys(pr.body))
    jira_keys.update(extract_jira_keys(pr.head.ref))

    return {
        'number': pr.number,
        'title': pr.title,
        'body': pr.body,
        'author': pr.user.login if pr.user else None,
        'state': pr.state,
        'merged': pr.merged,
        'created_at': pr.created_at,
        'merged_at': pr.merged_at,
        'closed_at': pr.closed_at,
        'additions': pr.additions,
        'deletions': pr.deletions,
        'lines_changed': pr.additions + pr.deletions,
        'changed_files': pr.changed_files,
        'repo': pr.base.repo.full_name,
        'branch': pr.head.ref,
        'jira_keys': list(jira_keys),
    }


class GitHubCollector:
    """Collects PR and review data from GitHub API."""

    def __init__(self, token: str, org: str):
        """
        Initialize the GitHub collector.

        Args:
            token: GitHub Personal Access Token
            org: GitHub organization name
        """
        self.token = token
        self.org = org
        self.github = Github(token)

    def get_repos(self, include_archived: bool = False) -> list:
        """
        Get all repositories in the organization.

        Args:
            include_archived: Whether to include archived repos (default: False)

        Returns:
            List of repository objects
        """
        org = self.github.get_organization(self.org)
        repos = list(org.get_repos())

        if not include_archived:
            repos = [r for r in repos if not r.archived]

        return repos

    def _filter_by_date(self, prs, since_date: datetime) -> list:
        """
        Filter PRs by creation date.

        Args:
            prs: List of PR objects
            since_date: Include PRs created on or after this date

        Returns:
            Filtered list of PRs
        """
        return [pr for pr in prs if pr.created_at >= since_date]

    def fetch_pull_requests(
        self,
        repos: Optional[list] = None,
        since_date: Optional[datetime] = None,
        state: str = 'all',
        show_progress: bool = True,
    ) -> list[dict]:
        """
        Fetch pull requests from specified repositories.

        Args:
            repos: List of repo objects or names. If None, fetches from all org repos.
            since_date: Only include PRs created on or after this date
            state: PR state filter ('open', 'closed', 'all')
            show_progress: Whether to show progress bar

        Returns:
            List of PR dictionaries
        """
        if repos is None:
            repos = self.get_repos()

        all_prs = []
        repo_iterator = tqdm(repos, desc="Fetching PRs") if show_progress else repos

        for repo in repo_iterator:
            # Handle both repo objects and repo names
            if isinstance(repo, str):
                repo = self.github.get_repo(f"{self.org}/{repo}")

            try:
                prs = repo.get_pulls(state=state, sort='created', direction='desc')

                for pr in prs:
                    # Stop early if we've gone past the date range
                    if since_date and pr.created_at < since_date:
                        break

                    pr_dict = transform_pr_to_dict(pr)
                    all_prs.append(pr_dict)

            except Exception as e:
                print(f"Error fetching PRs from {repo.full_name}: {e}")
                continue

        return all_prs

    def fetch_pr_reviews(self, repo_name: str, pr_number: int) -> list[dict]:
        """
        Fetch reviews for a specific pull request.

        Args:
            repo_name: Full repository name (org/repo)
            pr_number: Pull request number

        Returns:
            List of review dictionaries
        """
        repo = self.github.get_repo(repo_name)
        pr = repo.get_pull(pr_number)
        reviews = pr.get_reviews()

        review_list = []
        for review in reviews:
            review_list.append({
                'pr_number': pr_number,
                'repo': repo_name,
                'reviewer': review.user.login if review.user else None,
                'state': review.state,
                'submitted_at': review.submitted_at,
            })

        return review_list

    def fetch_prs_with_reviews(
        self,
        repos: Optional[list] = None,
        since_date: Optional[datetime] = None,
        show_progress: bool = True,
    ) -> tuple[list[dict], list[dict]]:
        """
        Fetch pull requests and their reviews.

        Args:
            repos: List of repo objects or names
            since_date: Only include PRs created on or after this date
            show_progress: Whether to show progress bar

        Returns:
            Tuple of (pr_list, review_list)
        """
        prs = self.fetch_pull_requests(repos, since_date, show_progress=show_progress)

        all_reviews = []
        pr_iterator = tqdm(prs, desc="Fetching reviews") if show_progress else prs

        for pr in pr_iterator:
            try:
                reviews = self.fetch_pr_reviews(pr['repo'], pr['number'])
                all_reviews.extend(reviews)
            except Exception as e:
                print(f"Error fetching reviews for {pr['repo']}#{pr['number']}: {e}")
                continue

        return prs, all_reviews
