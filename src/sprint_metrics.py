"""Sprint metrics calculation module."""
import pandas as pd
import numpy as np
from typing import Optional


def calculate_velocity(
    data: pd.DataFrame,
    points_column: str = 'completed_points',
    sprint_column: str = 'sprint',
    status_column: Optional[str] = None,
    done_statuses: list[str] = None,
) -> dict:
    """
    Calculate sprint velocity (completed story points).

    Args:
        data: DataFrame with sprint or issue data
        points_column: Column containing story points
        sprint_column: Column containing sprint name
        status_column: If provided, filter by done status
        done_statuses: List of statuses considered "done"

    Returns:
        Dictionary with velocity statistics
    """
    if data.empty:
        return {
            'average': 0,
            'total': 0,
            'by_sprint': {},
            'trend': [],
        }

    done_statuses = done_statuses or ['Done', 'Closed', 'Resolved']

    # If we have pre-calculated sprint data
    if points_column in data.columns and sprint_column not in data.columns:
        # Direct sprint summary data
        total = data[points_column].sum()
        average = data[points_column].mean()
        by_sprint = {}
        if 'name' in data.columns:
            by_sprint = dict(zip(data['name'], data[points_column]))
        return {
            'average': average if not pd.isna(average) else 0,
            'total': total if not pd.isna(total) else 0,
            'by_sprint': by_sprint,
            'trend': data[points_column].tolist(),
        }

    # Calculate from issues
    if status_column and status_column in data.columns:
        # Filter to done issues
        done_issues = data[data[status_column].isin(done_statuses)]
    else:
        done_issues = data

    if done_issues.empty or points_column not in done_issues.columns:
        return {
            'average': 0,
            'total': 0,
            'by_sprint': {},
            'trend': [],
        }

    # Calculate points by sprint
    if sprint_column in done_issues.columns:
        by_sprint = done_issues.groupby(sprint_column)[points_column].sum().to_dict()
        sprint_totals = list(by_sprint.values())
        total = sum(sprint_totals)
        average = np.mean(sprint_totals) if sprint_totals else 0
    else:
        total = done_issues[points_column].sum()
        average = total
        by_sprint = {}
        sprint_totals = []

    return {
        'average': average if not pd.isna(average) else 0,
        'total': total if not pd.isna(total) else 0,
        'by_sprint': by_sprint,
        'trend': sprint_totals,
    }


def calculate_completion_rate(
    sprints: pd.DataFrame,
    committed_column: str = 'committed_points',
    completed_column: str = 'completed_points',
) -> dict:
    """
    Calculate sprint completion rate (completed/committed).

    Args:
        sprints: DataFrame with sprint data
        committed_column: Column with committed points
        completed_column: Column with completed points

    Returns:
        Dictionary with completion rate statistics
    """
    if sprints.empty:
        return {
            'average': 0.0,
            'by_sprint': {},
            'trend': [],
        }

    if committed_column not in sprints.columns or completed_column not in sprints.columns:
        return {
            'average': 0.0,
            'by_sprint': {},
            'trend': [],
        }

    # Calculate rate per sprint
    rates = []
    by_sprint = {}

    for _, row in sprints.iterrows():
        committed = row[committed_column]
        completed = row[completed_column]

        if committed > 0:
            rate = (completed / committed) * 100
        else:
            rate = 0.0

        rates.append(rate)

        if 'name' in sprints.columns:
            by_sprint[row['name']] = rate

    average = np.mean(rates) if rates else 0.0

    return {
        'average': average,
        'by_sprint': by_sprint,
        'trend': rates,
    }


def calculate_cycle_time_stats(
    issues: pd.DataFrame,
    cycle_time_column: str = 'cycle_time_hours',
    filter_outliers: bool = False,
    outlier_threshold: float = 2.0,
) -> dict:
    """
    Calculate cycle time statistics.

    Args:
        issues: DataFrame with issue data
        cycle_time_column: Column containing cycle time in hours
        filter_outliers: Whether to filter outliers
        outlier_threshold: Number of standard deviations for outlier detection

    Returns:
        Dictionary with cycle time statistics
    """
    if issues.empty or cycle_time_column not in issues.columns:
        return {
            'median': None,
            'mean': None,
            'p90': None,
            'count': 0,
        }

    cycle_times = issues[cycle_time_column].dropna()

    if cycle_times.empty:
        return {
            'median': None,
            'mean': None,
            'p90': None,
            'count': 0,
        }

    if filter_outliers and len(cycle_times) > 3:
        mean = cycle_times.mean()
        std = cycle_times.std()
        lower = mean - outlier_threshold * std
        upper = mean + outlier_threshold * std
        cycle_times = cycle_times[(cycle_times >= lower) & (cycle_times <= upper)]

    return {
        'median': cycle_times.median(),
        'mean': cycle_times.mean(),
        'p90': cycle_times.quantile(0.9),
        'count': len(cycle_times),
    }


def calculate_moving_average(
    series: pd.Series,
    window: int = 3,
) -> pd.Series:
    """
    Calculate moving average for a time series.

    Args:
        series: Pandas Series of values
        window: Window size for moving average

    Returns:
        Series with moving average values
    """
    if series.empty:
        return series

    return series.rolling(window=window).mean()


def calculate_sprint_metrics(
    issues: pd.DataFrame,
    sprint_column: str = 'sprint',
    points_column: str = 'story_points',
    status_column: str = 'status',
    type_column: str = 'issue_type',
    cycle_time_column: str = 'cycle_time_hours',
) -> dict:
    """
    Calculate comprehensive sprint metrics.

    Args:
        issues: DataFrame with issue data
        sprint_column: Column containing sprint name
        points_column: Column containing story points
        status_column: Column containing issue status
        type_column: Column containing issue type
        cycle_time_column: Column containing cycle time

    Returns:
        Dictionary with all sprint metrics
    """
    # Velocity
    velocity = calculate_velocity(
        issues,
        points_column=points_column,
        sprint_column=sprint_column,
        status_column=status_column,
    )

    # Cycle time
    cycle_time = calculate_cycle_time_stats(issues, cycle_time_column)

    # Work type distribution
    work_type_distribution = {}
    if not issues.empty and type_column in issues.columns:
        work_type_distribution = issues[type_column].value_counts().to_dict()

    # Status distribution
    status_distribution = {}
    if not issues.empty and status_column in issues.columns:
        status_distribution = issues[status_column].value_counts().to_dict()

    # Sprint summary
    sprint_summary = []
    if not issues.empty and sprint_column in issues.columns:
        for sprint_name, group in issues.groupby(sprint_column):
            done_issues = group[group[status_column].isin(['Done', 'Closed', 'Resolved'])]
            sprint_summary.append({
                'sprint': sprint_name,
                'total_issues': len(group),
                'completed_issues': len(done_issues),
                'completed_points': done_issues[points_column].sum() if points_column in done_issues.columns else 0,
                'completion_rate': len(done_issues) / len(group) * 100 if len(group) > 0 else 0,
            })

    return {
        'velocity': velocity,
        'cycle_time': cycle_time,
        'work_type_distribution': work_type_distribution,
        'status_distribution': status_distribution,
        'sprint_summary': sprint_summary,
    }
