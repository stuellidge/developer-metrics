"""DORA metrics calculation module."""
import pandas as pd
from typing import Optional

# DORA Metric Thresholds
THRESHOLDS = {
    'deployment_frequency': {
        'elite': 1.0,      # >= 1 per day
        'high': 1/7,       # >= 1 per week
        'medium': 1/30,    # >= 1 per month
    },
    'lead_time_hours': {
        'elite': 24,       # < 24 hours
        'high': 168,       # < 1 week (168 hours)
        'medium': 720,     # < 1 month (720 hours)
    },
    'change_failure_rate': {
        'elite': 0.05,     # <= 5%
        'high': 0.10,      # <= 10%
        'medium': 0.20,    # <= 20%
    },
    'mttr_hours': {
        'elite': 1,        # < 1 hour
        'high': 24,        # < 24 hours
        'medium': 168,     # < 1 week
    },
}


def calculate_deployment_frequency(
    deployments_df: pd.DataFrame,
    days: int = 30,
    date_column: str = 'deployed_at',
) -> float:
    """
    Calculate deployment frequency (deployments per day).

    Args:
        deployments_df: DataFrame with deployment dates
        days: Number of days for the calculation period
        date_column: Name of the date column

    Returns:
        Deployments per day
    """
    if deployments_df.empty:
        return 0.0

    if date_column not in deployments_df.columns:
        return 0.0

    # Count non-null deployments
    valid_deployments = deployments_df[date_column].dropna()
    count = len(valid_deployments)

    return count / days if days > 0 else 0.0


def calculate_lead_time(prs_df: pd.DataFrame) -> dict:
    """
    Calculate lead time for changes (time from PR creation to merge).

    Args:
        prs_df: DataFrame with PR data including created_at and merged_at

    Returns:
        Dictionary with lead time statistics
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

    # Calculate lead time in hours
    merged['lead_time'] = (
        pd.to_datetime(merged['merged_at']) -
        pd.to_datetime(merged['created_at'])
    ).dt.total_seconds() / 3600

    result['median_hours'] = merged['lead_time'].median()
    result['mean_hours'] = merged['lead_time'].mean()
    result['p90_hours'] = merged['lead_time'].quantile(0.9)
    result['count'] = len(merged)

    return result


def calculate_change_failure_rate(
    deployments_df: pd.DataFrame,
    failure_column: str = 'is_failure',
) -> float:
    """
    Calculate change failure rate.

    Args:
        deployments_df: DataFrame with deployment data
        failure_column: Column indicating if deployment was a failure

    Returns:
        Failure rate as a decimal (0.0 to 1.0)
    """
    if deployments_df.empty:
        return 0.0

    if failure_column not in deployments_df.columns:
        return 0.0

    total = len(deployments_df)
    failures = deployments_df[failure_column].sum()

    return failures / total if total > 0 else 0.0


def calculate_mttr(
    incidents_df: pd.DataFrame,
    start_column: str = 'started_at',
    end_column: str = 'resolved_at',
) -> dict:
    """
    Calculate Mean Time To Recovery.

    Args:
        incidents_df: DataFrame with incident data
        start_column: Column with incident start time
        end_column: Column with resolution time

    Returns:
        Dictionary with MTTR statistics
    """
    result = {
        'mean_hours': None,
        'median_hours': None,
        'count': 0,
    }

    if incidents_df.empty:
        return result

    # Filter to resolved incidents
    resolved = incidents_df[
        incidents_df[start_column].notna() &
        incidents_df[end_column].notna()
    ].copy()

    if resolved.empty:
        return result

    # Calculate recovery time in hours
    resolved['recovery_time'] = (
        pd.to_datetime(resolved[end_column]) -
        pd.to_datetime(resolved[start_column])
    ).dt.total_seconds() / 3600

    result['mean_hours'] = resolved['recovery_time'].mean()
    result['median_hours'] = resolved['recovery_time'].median()
    result['count'] = len(resolved)

    return result


def classify_tier(metric: str, value: float) -> str:
    """
    Classify a DORA metric value into a performance tier.

    Args:
        metric: One of 'deployment_frequency', 'lead_time_hours',
                'change_failure_rate', 'mttr_hours'
        value: The metric value to classify

    Returns:
        Tier name: 'Elite', 'High', 'Medium', or 'Low'
    """
    if value is None:
        return 'Unknown'

    thresholds = THRESHOLDS.get(metric, {})

    if metric == 'deployment_frequency':
        # Higher is better
        if value >= thresholds.get('elite', float('inf')):
            return 'Elite'
        elif value >= thresholds.get('high', float('inf')):
            return 'High'
        elif value >= thresholds.get('medium', float('inf')):
            return 'Medium'
        else:
            return 'Low'

    elif metric in ['lead_time_hours', 'mttr_hours']:
        # Lower is better
        if value < thresholds.get('elite', 0):
            return 'Elite'
        elif value < thresholds.get('high', 0):
            return 'High'
        elif value < thresholds.get('medium', 0):
            return 'Medium'
        else:
            return 'Low'

    elif metric == 'change_failure_rate':
        # Lower is better
        if value <= thresholds.get('elite', 0):
            return 'Elite'
        elif value <= thresholds.get('high', 0):
            return 'High'
        elif value <= thresholds.get('medium', 0):
            return 'Medium'
        else:
            return 'Low'

    return 'Unknown'


def calculate_all_dora_metrics(
    prs_df: pd.DataFrame,
    deployments_df: Optional[pd.DataFrame] = None,
    incidents_df: Optional[pd.DataFrame] = None,
    days: int = 30,
) -> dict:
    """
    Calculate all four DORA metrics.

    Args:
        prs_df: DataFrame with PR data
        deployments_df: DataFrame with deployment data (optional, uses PRs as proxy)
        incidents_df: DataFrame with incident data (optional)
        days: Number of days for the calculation period

    Returns:
        Dictionary with all DORA metrics and their tiers

    Note:
        When deployments_df is not provided, merged PRs are used as a proxy for
        deployment frequency. However, Change Failure Rate will be returned as
        None since we cannot determine failures without actual deployment data.
        To get accurate CFR, provide deployment data with an 'is_failure' column.
    """
    # Track whether we have real deployment data for CFR calculation
    has_real_deployment_data = deployments_df is not None and not deployments_df.empty

    # Use merged PRs as deployment proxy if no deployment data provided
    if not has_real_deployment_data:
        if not prs_df.empty and 'merged' in prs_df.columns:
            merged_prs = prs_df[prs_df['merged'] == True].copy()
            if not merged_prs.empty and 'merged_at' in merged_prs.columns:
                deployments_df = merged_prs.rename(columns={'merged_at': 'deployed_at'})
            else:
                deployments_df = pd.DataFrame()
        else:
            deployments_df = pd.DataFrame()

    if incidents_df is None:
        incidents_df = pd.DataFrame()

    # Calculate each metric
    dep_freq = calculate_deployment_frequency(deployments_df, days)
    lead_time = calculate_lead_time(prs_df)
    # Only calculate CFR if we have real deployment data with failure information
    cfr = calculate_change_failure_rate(deployments_df) if has_real_deployment_data else None
    mttr = calculate_mttr(incidents_df)

    return {
        'deployment_frequency': {
            'value': dep_freq,
            'unit': 'per day',
            'tier': classify_tier('deployment_frequency', dep_freq),
        },
        'lead_time': {
            'value': lead_time['median_hours'],
            'mean': lead_time['mean_hours'],
            'p90': lead_time['p90_hours'],
            'count': lead_time['count'],
            'unit': 'hours',
            'tier': classify_tier('lead_time_hours', lead_time['median_hours']),
        },
        'change_failure_rate': {
            'value': cfr,
            'unit': 'percentage',
            'tier': classify_tier('change_failure_rate', cfr) if cfr is not None else 'Unknown',
            'note': None if has_real_deployment_data else 'No deployment data available - provide deployments_df with is_failure column',
        },
        'mttr': {
            'value': mttr['mean_hours'],
            'median': mttr['median_hours'],
            'count': mttr['count'],
            'unit': 'hours',
            'tier': classify_tier('mttr_hours', mttr['mean_hours']),
        },
    }


def calculate_dora_trends(
    prs_df: pd.DataFrame,
    deployments_df: Optional[pd.DataFrame] = None,
    incidents_df: Optional[pd.DataFrame] = None,
    period: str = 'W',  # Weekly
) -> pd.DataFrame:
    """
    Calculate DORA metrics over time for trend analysis.

    Args:
        prs_df: DataFrame with PR data
        deployments_df: DataFrame with deployment data
        incidents_df: DataFrame with incident data
        period: Grouping period ('W' for weekly, 'M' for monthly)

    Returns:
        DataFrame with metrics per time period
    """
    if prs_df.empty:
        return pd.DataFrame()

    # Group PRs by period
    prs_df = prs_df.copy()
    if 'merged_at' in prs_df.columns:
        prs_df['period'] = pd.to_datetime(prs_df['merged_at']).dt.to_period(period)
    else:
        return pd.DataFrame()

    trends = []

    for period_val, group in prs_df.groupby('period'):
        days_in_period = 7 if period == 'W' else 30

        # Deployment frequency
        merged = group[group['merged'] == True]
        dep_freq = len(merged) / days_in_period

        # Lead time
        lead_time = calculate_lead_time(group)

        trends.append({
            'period': str(period_val),
            'deployment_frequency': dep_freq,
            'lead_time_hours': lead_time['median_hours'],
            'pr_count': len(group),
            'merged_count': len(merged),
        })

    return pd.DataFrame(trends)
