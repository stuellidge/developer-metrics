"""PR analytics module for developer productivity metrics."""
import pandas as pd
from typing import Optional
from collections import defaultdict

# PR Size Thresholds (lines changed)
SIZE_THRESHOLDS = {
    'XS': 10,
    'S': 50,
    'M': 200,
    'L': 500,
}


def calculate_pr_cycle_time(prs_df: pd.DataFrame) -> dict:
    """
    Calculate PR cycle time (time from creation to merge).

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Dictionary with cycle time statistics
    """
    result = {
        'median_hours': None,
        'mean_hours': None,
        'p90_hours': None,
        'count': 0,
    }

    if prs_df.empty:
        return result

    # Filter to merged PRs with valid dates
    merged = prs_df[
        (prs_df['merged'] == True) &
        prs_df['created_at'].notna() &
        prs_df['merged_at'].notna()
    ].copy()

    if merged.empty:
        return result

    # Calculate cycle time in hours
    merged['cycle_time'] = (
        pd.to_datetime(merged['merged_at']) -
        pd.to_datetime(merged['created_at'])
    ).dt.total_seconds() / 3600

    result['median_hours'] = merged['cycle_time'].median()
    result['mean_hours'] = merged['cycle_time'].mean()
    result['p90_hours'] = merged['cycle_time'].quantile(0.9)
    result['count'] = len(merged)

    return result


def categorize_pr_size(lines_changed: int) -> str:
    """
    Categorize PR size based on lines changed.

    Args:
        lines_changed: Total lines added + deleted

    Returns:
        Size category: 'XS', 'S', 'M', 'L', or 'XL'
    """
    lines = abs(lines_changed) if lines_changed else 0

    if lines <= SIZE_THRESHOLDS['XS']:
        return 'XS'
    elif lines <= SIZE_THRESHOLDS['S']:
        return 'S'
    elif lines <= SIZE_THRESHOLDS['M']:
        return 'M'
    elif lines <= SIZE_THRESHOLDS['L']:
        return 'L'
    else:
        return 'XL'


def calculate_review_metrics(reviews_df: pd.DataFrame) -> dict:
    """
    Calculate PR review metrics.

    Args:
        reviews_df: DataFrame with review data

    Returns:
        Dictionary with review statistics
    """
    result = {
        'avg_reviews_per_pr': 0,
        'unique_reviewers': 0,
        'approval_rate': 0.0,
        'total_reviews': 0,
    }

    if reviews_df.empty:
        return result

    # Average reviews per PR
    reviews_per_pr = reviews_df.groupby('pr_number').size()
    result['avg_reviews_per_pr'] = reviews_per_pr.mean() if not reviews_per_pr.empty else 0

    # Unique reviewers
    if 'reviewer' in reviews_df.columns:
        result['unique_reviewers'] = reviews_df['reviewer'].nunique()

    # Approval rate
    if 'state' in reviews_df.columns:
        total = len(reviews_df)
        approved = (reviews_df['state'] == 'APPROVED').sum()
        result['approval_rate'] = (approved / total * 100) if total > 0 else 0.0

    result['total_reviews'] = len(reviews_df)

    return result


def calculate_merge_rate(prs_df: pd.DataFrame) -> float:
    """
    Calculate PR merge rate.

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Merge rate as percentage
    """
    if prs_df.empty or 'merged' not in prs_df.columns:
        return 0.0

    total = len(prs_df)
    merged = prs_df['merged'].sum()

    return (merged / total * 100) if total > 0 else 0.0


def analyze_time_patterns(
    prs_df: pd.DataFrame,
    date_column: str = 'created_at',
) -> dict:
    """
    Analyze PR creation time patterns.

    Args:
        prs_df: DataFrame with PR data
        date_column: Column containing timestamps

    Returns:
        Dictionary with time pattern analysis
    """
    result = {
        'by_hour': defaultdict(int),
        'by_day_of_week': defaultdict(int),
        'weekend_count': 0,
        'weekday_count': 0,
        'late_night_count': 0,  # 10pm - 6am
    }

    if prs_df.empty or date_column not in prs_df.columns:
        result['by_hour'] = dict(result['by_hour'])
        result['by_day_of_week'] = dict(result['by_day_of_week'])
        return result

    dates = pd.to_datetime(prs_df[date_column])

    for dt in dates.dropna():
        hour = dt.hour
        day_of_week = dt.dayofweek  # 0=Monday, 6=Sunday

        result['by_hour'][hour] += 1
        result['by_day_of_week'][day_of_week] += 1

        if day_of_week >= 5:  # Saturday or Sunday
            result['weekend_count'] += 1
        else:
            result['weekday_count'] += 1

        if hour >= 22 or hour < 6:
            result['late_night_count'] += 1

    result['by_hour'] = dict(result['by_hour'])
    result['by_day_of_week'] = dict(result['by_day_of_week'])

    return result


def calculate_cycle_time_by_size(prs_df: pd.DataFrame) -> dict:
    """
    Calculate cycle time grouped by PR size.

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Dictionary mapping size category to cycle time stats
    """
    if prs_df.empty or 'lines_changed' not in prs_df.columns:
        return {}

    # Add size category
    prs = prs_df.copy()
    prs['size_category'] = prs['lines_changed'].apply(categorize_pr_size)

    # Filter to merged PRs
    merged = prs[
        (prs['merged'] == True) &
        prs['created_at'].notna() &
        prs['merged_at'].notna()
    ]

    if merged.empty:
        return {}

    # Calculate cycle time
    merged = merged.copy()
    merged['cycle_time_hours'] = (
        pd.to_datetime(merged['merged_at']) -
        pd.to_datetime(merged['created_at'])
    ).dt.total_seconds() / 3600

    # Group by size
    result = {}
    for size, group in merged.groupby('size_category'):
        result[size] = {
            'median_hours': group['cycle_time_hours'].median(),
            'mean_hours': group['cycle_time_hours'].mean(),
            'count': len(group),
        }

    return result


def calculate_pr_analytics(
    prs_df: pd.DataFrame,
    reviews_df: Optional[pd.DataFrame] = None,
) -> dict:
    """
    Calculate comprehensive PR analytics.

    Args:
        prs_df: DataFrame with PR data
        reviews_df: DataFrame with review data (optional)

    Returns:
        Dictionary with all PR analytics
    """
    if reviews_df is None:
        reviews_df = pd.DataFrame()

    # Cycle time
    cycle_time = calculate_pr_cycle_time(prs_df)

    # Size distribution
    size_distribution = {}
    if not prs_df.empty and 'lines_changed' in prs_df.columns:
        prs_with_size = prs_df.copy()
        prs_with_size['size_category'] = prs_with_size['lines_changed'].apply(categorize_pr_size)
        size_distribution = prs_with_size['size_category'].value_counts().to_dict()

    # Cycle time by size
    cycle_time_by_size = calculate_cycle_time_by_size(prs_df)

    # Review metrics
    reviews = calculate_review_metrics(reviews_df)

    # Merge rate
    merge_rate = calculate_merge_rate(prs_df)

    # Time patterns
    time_patterns = analyze_time_patterns(prs_df)

    # Author distribution
    author_distribution = {}
    if not prs_df.empty and 'author' in prs_df.columns:
        author_distribution = prs_df['author'].value_counts().to_dict()

    return {
        'cycle_time': cycle_time,
        'size_distribution': size_distribution,
        'cycle_time_by_size': cycle_time_by_size,
        'reviews': reviews,
        'merge_rate': merge_rate,
        'time_patterns': time_patterns,
        'author_distribution': author_distribution,
        'total_prs': len(prs_df),
        'merged_prs': prs_df['merged'].sum() if not prs_df.empty and 'merged' in prs_df.columns else 0,
    }
