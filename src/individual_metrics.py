"""Individual contribution metrics module for developer productivity analysis."""
import pandas as pd
import numpy as np
from typing import Optional
from collections import defaultdict


def calculate_contribution_distribution(prs_df: pd.DataFrame) -> dict:
    """
    Calculate contribution metrics per developer.

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Dictionary mapping author to contribution metrics
    """
    if prs_df.empty or 'author' not in prs_df.columns:
        return {}

    result = {}

    for author, group in prs_df.groupby('author'):
        pr_count = len(group)
        merged_count = group['merged'].sum() if 'merged' in group.columns else 0
        merge_rate = (merged_count / pr_count * 100) if pr_count > 0 else 0

        lines_changed = group['lines_changed'].sum() if 'lines_changed' in group.columns else 0

        result[author] = {
            'pr_count': pr_count,
            'merged_count': merged_count,
            'merge_rate': merge_rate,
            'lines_changed': lines_changed,
            'avg_pr_size': lines_changed / pr_count if pr_count > 0 else 0,
        }

    return result


def calculate_review_participation(reviews_df: pd.DataFrame) -> dict:
    """
    Calculate review participation metrics per developer.

    Args:
        reviews_df: DataFrame with review data

    Returns:
        Dictionary mapping reviewer to participation metrics
    """
    if reviews_df.empty or 'reviewer' not in reviews_df.columns:
        return {}

    result = {}

    for reviewer, group in reviews_df.groupby('reviewer'):
        if reviewer is None:
            continue

        review_count = len(group)
        approvals = (group['state'] == 'APPROVED').sum() if 'state' in group.columns else 0
        approval_rate = (approvals / review_count * 100) if review_count > 0 else 0

        result[reviewer] = {
            'review_count': review_count,
            'approvals': approvals,
            'approval_rate': approval_rate,
        }

    return result


def detect_outliers(
    df: pd.DataFrame,
    column: str,
    std_threshold: float = 2.0,
    name_column: str = 'name',
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Detect outliers using standard deviation method.

    Args:
        df: DataFrame with data
        column: Column to check for outliers
        std_threshold: Number of standard deviations for threshold
        name_column: Column to use for identifying rows

    Returns:
        Tuple of (high_outliers_df, low_outliers_df)
    """
    if df.empty or column not in df.columns:
        empty = pd.DataFrame(columns=df.columns if not df.empty else [])
        return empty, empty

    values = df[column]
    mean = values.mean()
    std = values.std()

    if std == 0 or pd.isna(std):
        empty = pd.DataFrame(columns=df.columns)
        return empty, empty

    upper_bound = mean + std_threshold * std
    lower_bound = mean - std_threshold * std

    high_outliers = df[values > upper_bound]
    low_outliers = df[values < lower_bound]

    return high_outliers, low_outliers


def analyze_temporal_patterns(
    prs_df: pd.DataFrame,
    date_column: str = 'created_at',
) -> dict:
    """
    Analyze temporal work patterns per developer.

    Args:
        prs_df: DataFrame with PR data
        date_column: Column containing timestamps

    Returns:
        Dictionary mapping author to temporal patterns
    """
    if prs_df.empty or 'author' not in prs_df.columns:
        return {}

    result = {}

    for author, group in prs_df.groupby('author'):
        if date_column not in group.columns:
            continue

        dates = pd.to_datetime(group[date_column])
        valid_dates = dates.dropna()

        late_night_count = 0
        weekend_count = 0
        weekday_count = 0

        for dt in valid_dates:
            hour = dt.hour
            day_of_week = dt.dayofweek

            # Late night: 10pm to 6am
            if hour >= 22 or hour < 6:
                late_night_count += 1

            # Weekend: Saturday (5) or Sunday (6)
            if day_of_week >= 5:
                weekend_count += 1
            else:
                weekday_count += 1

        result[author] = {
            'late_night_count': late_night_count,
            'weekend_count': weekend_count,
            'weekday_count': weekday_count,
            'total': len(valid_dates),
        }

    return result


def flag_burnout_risk(
    patterns: dict,
    late_night_threshold: int = 30,
    weekend_threshold: int = 20,
) -> dict:
    """
    Flag developers showing potential burnout risk.

    Args:
        patterns: Dictionary from analyze_temporal_patterns
        late_night_threshold: Percentage of late night work to flag
        weekend_threshold: Percentage of weekend work to flag

    Returns:
        Dictionary of flagged developers with reasons
    """
    flags = {}

    for author, pattern in patterns.items():
        total = pattern.get('total', 0)
        if total == 0:
            continue

        late_night_pct = pattern.get('late_night_count', 0) / total * 100
        weekend_pct = pattern.get('weekend_count', 0) / total * 100

        reasons = []

        if late_night_pct >= late_night_threshold:
            reasons.append('late_night')

        if weekend_pct >= weekend_threshold:
            reasons.append('weekend')

        if reasons:
            flags[author] = {
                'reasons': reasons,
                'late_night_pct': late_night_pct,
                'weekend_pct': weekend_pct,
            }

    return flags


def calculate_work_type_distribution(issues_df: pd.DataFrame) -> dict:
    """
    Calculate work type distribution per developer.

    Args:
        issues_df: DataFrame with issue data

    Returns:
        Dictionary mapping assignee to work type counts
    """
    if issues_df.empty or 'assignee' not in issues_df.columns:
        return {}

    result = {}

    for assignee, group in issues_df.groupby('assignee'):
        if assignee is None:
            continue

        if 'issue_type' in group.columns:
            type_counts = group['issue_type'].value_counts().to_dict()
            result[assignee] = type_counts

    return result


def calculate_individual_metrics(
    prs_df: pd.DataFrame,
    reviews_df: Optional[pd.DataFrame] = None,
    issues_df: Optional[pd.DataFrame] = None,
) -> dict:
    """
    Calculate comprehensive individual metrics.

    Args:
        prs_df: DataFrame with PR data
        reviews_df: DataFrame with review data (optional)
        issues_df: DataFrame with Jira issue data (optional)

    Returns:
        Dictionary with all individual metrics
    """
    if reviews_df is None:
        reviews_df = pd.DataFrame()
    if issues_df is None:
        issues_df = pd.DataFrame()

    # Contribution distribution
    contributions = calculate_contribution_distribution(prs_df)

    # Review participation
    review_participation = calculate_review_participation(reviews_df)

    # Temporal patterns
    temporal_patterns = analyze_temporal_patterns(prs_df)

    # Burnout flags
    burnout_flags = flag_burnout_risk(temporal_patterns)

    # Work type distribution
    work_type = calculate_work_type_distribution(issues_df)

    # Create summary DataFrame for outlier detection
    if contributions:
        contrib_df = pd.DataFrame([
            {'name': k, 'pr_count': v['pr_count'], 'lines_changed': v['lines_changed']}
            for k, v in contributions.items()
        ])

        high_pr, low_pr = detect_outliers(contrib_df, 'pr_count', std_threshold=2)
        high_lines, low_lines = detect_outliers(contrib_df, 'lines_changed', std_threshold=2)
    else:
        high_pr = low_pr = high_lines = low_lines = pd.DataFrame()

    return {
        'contributions': contributions,
        'review_participation': review_participation,
        'temporal_patterns': temporal_patterns,
        'burnout_flags': burnout_flags,
        'work_type': work_type,
        'outliers': {
            'high_pr_count': high_pr.to_dict('records') if not high_pr.empty else [],
            'low_pr_count': low_pr.to_dict('records') if not low_pr.empty else [],
            'high_lines': high_lines.to_dict('records') if not high_lines.empty else [],
            'low_lines': low_lines.to_dict('records') if not low_lines.empty else [],
        },
    }
