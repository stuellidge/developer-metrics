"""Data linking module for connecting GitHub PRs to Jira issues."""
import pandas as pd
from typing import Optional


def explode_jira_keys(prs_df: pd.DataFrame) -> pd.DataFrame:
    """
    Explode PRs with multiple Jira keys into separate rows.

    Args:
        prs_df: DataFrame with 'jira_keys' column containing lists

    Returns:
        DataFrame with one row per PR-Jira key combination
    """
    if prs_df.empty:
        return prs_df.assign(jira_key=pd.Series(dtype=str))

    # Filter to PRs that have at least one Jira key
    has_keys = prs_df[prs_df['jira_keys'].apply(len) > 0].copy()

    if has_keys.empty:
        return prs_df.head(0).assign(jira_key=pd.Series(dtype=str))

    # Explode the jira_keys list into separate rows
    exploded = has_keys.explode('jira_keys')
    exploded = exploded.rename(columns={'jira_keys': 'jira_key'})

    return exploded


def link_prs_to_issues(
    prs_df: pd.DataFrame,
    issues_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Link PRs to Jira issues based on Jira keys extracted from PRs.

    Args:
        prs_df: DataFrame of PRs with 'jira_keys' column
        issues_df: DataFrame of Jira issues with 'key' column

    Returns:
        DataFrame with PRs and linked issue information
    """
    if prs_df.empty:
        return prs_df

    # Create a copy to avoid modifying original
    result = prs_df.copy()

    # Explode PRs with Jira keys
    exploded = explode_jira_keys(prs_df)

    if exploded.empty:
        # No PRs have Jira keys, return with empty issue columns
        result['issue_key'] = None
        result['issue_status'] = None
        result['issue_summary'] = None
        return result

    # Prepare issues for merging
    if not issues_df.empty:
        issues_subset = issues_df[['key', 'summary', 'status', 'assignee']].copy()
        issues_subset.columns = ['issue_key', 'issue_summary', 'issue_status', 'issue_assignee']

        # Merge exploded PRs with issues
        linked = exploded.merge(
            issues_subset,
            left_on='jira_key',
            right_on='issue_key',
            how='left'
        )

        # Group back by PR number to handle multiple keys
        # Take the first linked issue if multiple
        linked_grouped = linked.groupby('number').first().reset_index()

        # Merge back to original PRs to preserve unlinked PRs
        result = prs_df.merge(
            linked_grouped[['number', 'issue_key', 'issue_summary', 'issue_status', 'issue_assignee']],
            on='number',
            how='left'
        )
    else:
        result['issue_key'] = None
        result['issue_status'] = None
        result['issue_summary'] = None
        result['issue_assignee'] = None

    return result


def calculate_linking_quality(linked_df: pd.DataFrame) -> dict:
    """
    Calculate data linking quality metrics.

    Args:
        linked_df: DataFrame from link_prs_to_issues

    Returns:
        Dictionary with quality metrics
    """
    if linked_df.empty:
        return {
            'total_prs': 0,
            'prs_with_jira_key': 0,
            'prs_linked_to_issue': 0,
            'link_rate': 0.0,
        }

    total_prs = len(linked_df)

    # PRs that had at least one Jira key extracted
    if 'jira_keys' in linked_df.columns:
        prs_with_key = linked_df['jira_keys'].apply(
            lambda x: len(x) > 0 if isinstance(x, list) else False
        ).sum()
    else:
        prs_with_key = 0

    # PRs that were successfully linked to an issue
    prs_linked = linked_df['issue_key'].notna().sum()

    link_rate = (prs_linked / total_prs * 100) if total_prs > 0 else 0.0

    return {
        'total_prs': total_prs,
        'prs_with_jira_key': prs_with_key,
        'prs_linked_to_issue': prs_linked,
        'link_rate': link_rate,
    }


def find_orphan_prs(
    prs_df: pd.DataFrame,
    issues_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Find PRs that reference Jira keys that don't exist in the issues dataset.

    Args:
        prs_df: DataFrame of PRs with 'jira_keys' column
        issues_df: DataFrame of Jira issues with 'key' column

    Returns:
        DataFrame of PRs with orphan Jira references
    """
    if prs_df.empty:
        return prs_df

    # Get all Jira keys from PRs
    exploded = explode_jira_keys(prs_df)

    if exploded.empty:
        return prs_df.head(0)

    # Get set of valid issue keys
    valid_keys = set(issues_df['key'].values) if not issues_df.empty else set()

    # Find PRs with keys that don't exist in issues
    orphan_keys = exploded[~exploded['jira_key'].isin(valid_keys)]

    # Return unique PRs with orphan keys
    orphan_pr_numbers = orphan_keys['number'].unique()
    return prs_df[prs_df['number'].isin(orphan_pr_numbers)]


def find_orphan_issues(
    prs_df: pd.DataFrame,
    issues_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Find Jira issues that have no linked PRs.

    Args:
        prs_df: DataFrame of PRs with 'jira_keys' column
        issues_df: DataFrame of Jira issues with 'key' column

    Returns:
        DataFrame of issues with no linked PRs
    """
    if issues_df.empty:
        return issues_df

    # Get all Jira keys referenced in PRs
    if prs_df.empty:
        return issues_df

    exploded = explode_jira_keys(prs_df)

    if exploded.empty:
        return issues_df

    referenced_keys = set(exploded['jira_key'].values)

    # Find issues not referenced by any PR
    return issues_df[~issues_df['key'].isin(referenced_keys)]


def create_combined_dataset(
    prs_df: pd.DataFrame,
    issues_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Create a combined dataset with PR and issue information for analysis.

    Args:
        prs_df: DataFrame of PRs
        issues_df: DataFrame of Jira issues

    Returns:
        Combined DataFrame with prefixed columns and calculated metrics
    """
    if prs_df.empty:
        return pd.DataFrame()

    # Link PRs to issues first
    linked = link_prs_to_issues(prs_df, issues_df)

    # Rename PR columns with prefix
    pr_columns = {
        'number': 'pr_number',
        'title': 'pr_title',
        'author': 'pr_author',
        'created_at': 'pr_created_at',
        'merged_at': 'pr_merged_at',
        'merged': 'pr_merged',
        'lines_changed': 'pr_lines_changed',
    }

    result = linked.rename(columns={k: v for k, v in pr_columns.items() if k in linked.columns})

    # Add issue fields with prefix if issues are linked
    if not issues_df.empty:
        # Merge additional issue fields
        issue_cols = ['key', 'created', 'resolved', 'story_points', 'cycle_time_hours']
        issue_subset = issues_df[[c for c in issue_cols if c in issues_df.columns]].copy()
        issue_subset.columns = ['issue_' + c if c != 'key' else 'issue_key' for c in issue_subset.columns]

        if 'issue_key' in result.columns:
            result = result.merge(
                issue_subset,
                on='issue_key',
                how='left'
            )

    # Calculate lead time (issue created to PR merged)
    if 'pr_merged_at' in result.columns and 'issue_created' in result.columns:
        result['lead_time_hours'] = None
        mask = result['pr_merged_at'].notna() & result['issue_created'].notna()
        if mask.any():
            delta = result.loc[mask, 'pr_merged_at'] - result.loc[mask, 'issue_created']
            result.loc[mask, 'lead_time_hours'] = delta.dt.total_seconds() / 3600

    return result
