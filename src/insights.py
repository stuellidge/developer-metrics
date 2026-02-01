"""Insights generation module for developer productivity metrics."""
from typing import Optional


def generate_dora_insights(metrics: dict) -> list[str]:
    """
    Generate insights from DORA metrics.

    Args:
        metrics: Dictionary from calculate_all_dora_metrics

    Returns:
        List of insight strings
    """
    insights = []

    # Deployment Frequency
    df = metrics.get('deployment_frequency', {})
    tier = df.get('tier', 'Unknown')
    value = df.get('value')

    if tier == 'Elite':
        insights.append("Deployment frequency is at Elite level - excellent continuous delivery practices.")
    elif tier == 'High':
        insights.append("Deployment frequency is High - good release cadence, consider automating more to reach Elite.")
    elif tier == 'Medium':
        insights.append("Deployment frequency is Medium - look for bottlenecks in CI/CD pipeline.")
    elif tier == 'Low':
        insights.append("Deployment frequency is Low - consider adopting trunk-based development and smaller PRs.")

    # Lead Time
    lt = metrics.get('lead_time', {})
    tier = lt.get('tier', 'Unknown')

    if tier == 'Elite':
        insights.append("Lead time is Elite - fast time from commit to production.")
    elif tier == 'High':
        insights.append("Lead time is High - consider reducing PR review time and batch sizes.")
    elif tier in ['Medium', 'Low']:
        insights.append("Lead time needs improvement - break work into smaller chunks and streamline reviews.")

    # Change Failure Rate
    cfr = metrics.get('change_failure_rate', {})
    tier = cfr.get('tier', 'Unknown')

    if tier == 'Elite':
        insights.append("Change failure rate is Elite - excellent quality practices.")
    elif tier == 'High':
        insights.append("Change failure rate is acceptable but could improve with better testing.")
    elif tier in ['Medium', 'Low']:
        insights.append("Change failure rate is high - invest in automated testing and code review processes.")

    # MTTR
    mttr = metrics.get('mttr', {})
    tier = mttr.get('tier', 'Unknown')
    if mttr.get('value') is not None:
        if tier == 'Elite':
            insights.append("MTTR is Elite - excellent incident response capabilities.")
        elif tier in ['Medium', 'Low']:
            insights.append("MTTR needs improvement - consider on-call practices and incident playbooks.")

    return insights


def generate_process_recommendations(
    dora_metrics: dict,
    pr_analytics: dict,
    sprint_metrics: Optional[dict] = None,
) -> list[str]:
    """
    Generate process improvement recommendations.

    Args:
        dora_metrics: DORA metrics dictionary
        pr_analytics: PR analytics dictionary
        sprint_metrics: Sprint metrics dictionary (optional)

    Returns:
        List of recommendation strings
    """
    recommendations = []

    # PR Size recommendations
    size_dist = pr_analytics.get('size_distribution', {})
    large_prs = size_dist.get('L', 0) + size_dist.get('XL', 0)
    total_prs = sum(size_dist.values()) if size_dist else 0

    if total_prs > 0 and large_prs / total_prs > 0.3:
        recommendations.append(
            "Over 30% of PRs are Large or XL. Consider breaking work into smaller, "
            "more reviewable chunks to improve review quality and reduce cycle time."
        )

    # Cycle time recommendations
    cycle_time = pr_analytics.get('cycle_time', {})
    median_hours = cycle_time.get('median_hours')

    if median_hours and median_hours > 72:  # > 3 days
        recommendations.append(
            f"Median PR cycle time is {median_hours/24:.1f} days. Consider setting PR age alerts, "
            "implementing review rotation, or pairing to reduce wait times."
        )

    # Review recommendations
    reviews = pr_analytics.get('reviews', {})
    avg_reviews = reviews.get('avg_reviews_per_pr', 0)

    if avg_reviews < 1:
        recommendations.append(
            "Average reviews per PR is low. Establish code review requirements "
            "to improve code quality and knowledge sharing."
        )

    # Sprint velocity recommendations
    if sprint_metrics:
        velocity = sprint_metrics.get('velocity', {})
        trend = velocity.get('trend', [])

        if len(trend) >= 3:
            recent_avg = sum(trend[-3:]) / 3
            earlier_avg = sum(trend[:3]) / 3 if len(trend) >= 6 else recent_avg

            if recent_avg < earlier_avg * 0.8:
                recommendations.append(
                    "Sprint velocity has declined. Review team capacity, "
                    "technical debt, or process impediments."
                )

    return recommendations


def generate_individual_flags(individual_metrics: dict) -> list[dict]:
    """
    Generate flags for individuals needing attention.

    Args:
        individual_metrics: Dictionary from calculate_individual_metrics

    Returns:
        List of flag dictionaries
    """
    flags = []

    # Burnout flags
    burnout = individual_metrics.get('burnout_flags', {})
    for author, data in burnout.items():
        flags.append({
            'developer': author,
            'type': 'burnout_risk',
            'reasons': data.get('reasons', []),
            'details': f"Late night: {data.get('late_night_pct', 0):.0f}%, Weekend: {data.get('weekend_pct', 0):.0f}%",
        })

    # High output outliers (might need support or could mentor others)
    outliers = individual_metrics.get('outliers', {})
    for outlier in outliers.get('high_pr_count', []):
        flags.append({
            'developer': outlier.get('name'),
            'type': 'high_contributor',
            'reasons': ['high_pr_count'],
            'details': f"PR count: {outlier.get('pr_count', 0)}",
        })

    # Low output (might need support)
    for outlier in outliers.get('low_pr_count', []):
        flags.append({
            'developer': outlier.get('name'),
            'type': 'low_contributor',
            'reasons': ['low_pr_count'],
            'details': f"PR count: {outlier.get('pr_count', 0)}",
        })

    return flags


def format_executive_summary(
    dora_metrics: dict,
    pr_analytics: dict,
    sprint_metrics: Optional[dict] = None,
    individual_metrics: Optional[dict] = None,
) -> str:
    """
    Format an executive summary of all metrics.

    Args:
        dora_metrics: DORA metrics dictionary
        pr_analytics: PR analytics dictionary
        sprint_metrics: Sprint metrics dictionary (optional)
        individual_metrics: Individual metrics dictionary (optional)

    Returns:
        Formatted summary string
    """
    lines = [
        "# Developer Productivity Executive Summary",
        "",
        "## DORA Metrics Overview",
        "",
    ]

    # DORA Summary
    for metric_name, data in dora_metrics.items():
        tier = data.get('tier', 'Unknown')
        value = data.get('value')
        if value is not None:
            lines.append(f"- **{metric_name.replace('_', ' ').title()}**: {tier}")

    # PR Analytics Summary
    lines.extend([
        "",
        "## PR Analytics Summary",
        "",
        f"- Total PRs: {pr_analytics.get('total_prs', 0)}",
        f"- Merge Rate: {pr_analytics.get('merge_rate', 0):.1f}%",
    ])

    cycle_time = pr_analytics.get('cycle_time', {})
    if cycle_time.get('median_hours'):
        lines.append(f"- Median Cycle Time: {cycle_time['median_hours']/24:.1f} days")

    # Key Insights
    insights = generate_dora_insights(dora_metrics)
    if insights:
        lines.extend([
            "",
            "## Key Insights",
            "",
        ])
        for insight in insights:
            lines.append(f"- {insight}")

    # Recommendations
    recommendations = generate_process_recommendations(dora_metrics, pr_analytics, sprint_metrics)
    if recommendations:
        lines.extend([
            "",
            "## Recommendations",
            "",
        ])
        for rec in recommendations:
            lines.append(f"- {rec}")

    return "\n".join(lines)
