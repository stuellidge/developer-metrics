"""Visualization module for developer productivity metrics."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .pr_analytics import categorize_pr_size


# Color scheme
TIER_COLORS = {
    'Elite': '#00C853',   # Green
    'High': '#2196F3',    # Blue
    'Medium': '#FF9800',  # Orange
    'Low': '#F44336',     # Red
    'Unknown': '#9E9E9E', # Gray
}

SIZE_COLORS = {
    'XS': '#4CAF50',
    'S': '#8BC34A',
    'M': '#FFC107',
    'L': '#FF9800',
    'XL': '#F44336',
}


def prepare_dora_data(metrics: dict) -> list[dict]:
    """
    Prepare DORA metrics for visualization.

    Args:
        metrics: Dictionary from calculate_all_dora_metrics

    Returns:
        List of formatted metric dictionaries
    """
    data = []

    # Deployment Frequency
    df = metrics.get('deployment_frequency', {})
    value = df.get('value')
    if value is not None:
        if value >= 1:
            display = f"{value:.1f}/day"
        elif value >= 1/7:
            display = f"{value*7:.1f}/week"
        else:
            display = f"{value*30:.1f}/month"
    else:
        display = "N/A"

    data.append({
        'metric': 'Deployment Frequency',
        'value': value or 0,
        'display': display,
        'tier': df.get('tier', 'Unknown'),
    })

    # Lead Time
    lt = metrics.get('lead_time', {})
    value = lt.get('value')
    if value is not None:
        if value < 24:
            display = f"{value:.0f} hrs"
        elif value < 168:
            display = f"{value/24:.1f} days"
        else:
            display = f"{value/168:.1f} weeks"
    else:
        display = "N/A"

    data.append({
        'metric': 'Lead Time',
        'value': value or 0,
        'display': display,
        'tier': lt.get('tier', 'Unknown'),
    })

    # Change Failure Rate
    cfr = metrics.get('change_failure_rate', {})
    value = cfr.get('value')
    display = f"{value*100:.1f}%" if value is not None else "N/A"

    data.append({
        'metric': 'Change Failure Rate',
        'value': value or 0,
        'display': display,
        'tier': cfr.get('tier', 'Unknown'),
    })

    # MTTR
    mttr = metrics.get('mttr', {})
    value = mttr.get('value')
    if value is not None:
        if value < 1:
            display = f"{value*60:.0f} min"
        elif value < 24:
            display = f"{value:.1f} hrs"
        else:
            display = f"{value/24:.1f} days"
    else:
        display = "N/A"

    data.append({
        'metric': 'MTTR',
        'value': value or 0,
        'display': display,
        'tier': mttr.get('tier', 'Unknown'),
    })

    return data


def create_dora_dashboard(metrics: dict) -> go.Figure:
    """
    Create a 2x2 DORA metrics dashboard with KPI indicators.

    Args:
        metrics: Dictionary from calculate_all_dora_metrics

    Returns:
        Plotly Figure with four indicator charts
    """
    data = prepare_dora_data(metrics)

    fig = make_subplots(
        rows=2, cols=2,
        specs=[[{"type": "indicator"}, {"type": "indicator"}],
               [{"type": "indicator"}, {"type": "indicator"}]],
        subplot_titles=[d['metric'] for d in data]
    )

    positions = [(1, 1), (1, 2), (2, 1), (2, 2)]

    for i, (d, pos) in enumerate(zip(data, positions)):
        color = TIER_COLORS.get(d['tier'], '#9E9E9E')

        fig.add_trace(
            go.Indicator(
                mode="number",
                value=None,  # We'll use text instead
                number={'font': {'size': 24}},
                title={'text': f"<b>{d['display']}</b><br><span style='color:{color}'>{d['tier']}</span>"},
            ),
            row=pos[0], col=pos[1]
        )

    fig.update_layout(
        title="DORA Metrics Dashboard",
        height=400,
        margin=dict(t=80, b=20, l=20, r=20),
    )

    return fig


def create_lead_time_breakdown(prs_df: pd.DataFrame) -> go.Figure:
    """
    Create a lead time breakdown chart.

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Plotly Figure
    """
    if prs_df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data available", x=0.5, y=0.5, showarrow=False)
        return fig

    # Calculate lead time for merged PRs
    merged = prs_df[prs_df['merged'] == True].copy()

    if merged.empty:
        fig = go.Figure()
        fig.add_annotation(text="No merged PRs", x=0.5, y=0.5, showarrow=False)
        return fig

    merged['lead_time_hours'] = (
        pd.to_datetime(merged['merged_at']) -
        pd.to_datetime(merged['created_at'])
    ).dt.total_seconds() / 3600

    # Group by week
    merged['week'] = pd.to_datetime(merged['merged_at']).dt.to_period('W').astype(str)

    weekly = merged.groupby('week')['lead_time_hours'].agg(['median', 'mean', 'count']).reset_index()

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=weekly['week'],
        y=weekly['median'],
        name='Median Lead Time (hours)',
        marker_color='#2196F3'
    ))

    fig.update_layout(
        title="Lead Time by Week",
        xaxis_title="Week",
        yaxis_title="Hours",
        height=400,
    )

    return fig


def create_velocity_chart(sprints_df: pd.DataFrame) -> go.Figure:
    """
    Create a sprint velocity chart with bar and trend line.

    Args:
        sprints_df: DataFrame with sprint data

    Returns:
        Plotly Figure
    """
    if sprints_df.empty or 'completed_points' not in sprints_df.columns:
        fig = go.Figure()
        fig.add_annotation(text="No sprint data available", x=0.5, y=0.5, showarrow=False)
        return fig

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # Bar chart for velocity
    fig.add_trace(
        go.Bar(
            x=sprints_df['name'],
            y=sprints_df['completed_points'],
            name='Completed Points',
            marker_color='#4CAF50'
        ),
        secondary_y=False
    )

    # Moving average line
    ma = sprints_df['completed_points'].rolling(window=3, min_periods=1).mean()
    fig.add_trace(
        go.Scatter(
            x=sprints_df['name'],
            y=ma,
            name='3-Sprint Average',
            line=dict(color='#FF9800', width=3)
        ),
        secondary_y=False
    )

    fig.update_layout(
        title="Sprint Velocity Trend",
        xaxis_title="Sprint",
        yaxis_title="Story Points",
        height=400,
        legend=dict(yanchor="top", y=0.99, xanchor="right", x=0.99)
    )

    return fig


def create_cycle_time_histogram(prs_df: pd.DataFrame) -> go.Figure:
    """
    Create a histogram of PR cycle times.

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Plotly Figure
    """
    if prs_df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data available", x=0.5, y=0.5, showarrow=False)
        return fig

    # Calculate cycle time for merged PRs
    merged = prs_df[prs_df['merged'] == True].copy()

    if merged.empty:
        fig = go.Figure()
        fig.add_annotation(text="No merged PRs", x=0.5, y=0.5, showarrow=False)
        return fig

    merged['cycle_time_hours'] = (
        pd.to_datetime(merged['merged_at']) -
        pd.to_datetime(merged['created_at'])
    ).dt.total_seconds() / 3600

    fig = px.histogram(
        merged,
        x='cycle_time_hours',
        nbins=20,
        title="PR Cycle Time Distribution",
        labels={'cycle_time_hours': 'Cycle Time (hours)'},
    )

    # Add median line
    median = merged['cycle_time_hours'].median()
    fig.add_vline(x=median, line_dash="dash", line_color="red",
                  annotation_text=f"Median: {median:.1f}h")

    fig.update_layout(height=400)

    return fig


def create_pr_size_pie(prs_df: pd.DataFrame) -> go.Figure:
    """
    Create a pie chart of PR size distribution.

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Plotly Figure
    """
    if prs_df.empty or 'lines_changed' not in prs_df.columns:
        fig = go.Figure()
        fig.add_annotation(text="No data available", x=0.5, y=0.5, showarrow=False)
        return fig

    # Categorize PR sizes
    prs = prs_df.copy()
    prs['size'] = prs['lines_changed'].apply(categorize_pr_size)

    # Count by size
    size_counts = prs['size'].value_counts()

    # Ensure consistent ordering
    size_order = ['XS', 'S', 'M', 'L', 'XL']
    sizes = [s for s in size_order if s in size_counts.index]
    counts = [size_counts[s] for s in sizes]
    colors = [SIZE_COLORS[s] for s in sizes]

    fig = go.Figure(data=[go.Pie(
        labels=sizes,
        values=counts,
        marker_colors=colors,
        hole=0.4,
    )])

    fig.update_layout(
        title="PR Size Distribution",
        height=400,
    )

    return fig


def create_author_contribution_bar(prs_df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    """
    Create a bar chart of top contributors.

    Args:
        prs_df: DataFrame with PR data
        top_n: Number of top contributors to show

    Returns:
        Plotly Figure
    """
    if prs_df.empty or 'author' not in prs_df.columns:
        fig = go.Figure()
        fig.add_annotation(text="No data available", x=0.5, y=0.5, showarrow=False)
        return fig

    author_counts = prs_df['author'].value_counts().head(top_n)

    fig = go.Figure(data=[go.Bar(
        x=author_counts.values,
        y=author_counts.index,
        orientation='h',
        marker_color='#2196F3'
    )])

    fig.update_layout(
        title=f"Top {top_n} Contributors by PR Count",
        xaxis_title="Number of PRs",
        yaxis_title="Author",
        height=400,
        yaxis={'categoryorder': 'total ascending'}
    )

    return fig


def create_pr_activity_heatmap(prs_df: pd.DataFrame) -> go.Figure:
    """
    Create a heatmap of PR activity by day of week and hour.

    Args:
        prs_df: DataFrame with PR data

    Returns:
        Plotly Figure
    """
    if prs_df.empty or 'created_at' not in prs_df.columns:
        fig = go.Figure()
        fig.add_annotation(text="No data available", x=0.5, y=0.5, showarrow=False)
        return fig

    prs = prs_df.copy()
    prs['created_at'] = pd.to_datetime(prs['created_at'])
    prs['hour'] = prs['created_at'].dt.hour
    prs['day_of_week'] = prs['created_at'].dt.dayofweek

    # Create pivot table
    heatmap_data = prs.groupby(['day_of_week', 'hour']).size().unstack(fill_value=0)

    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

    fig = go.Figure(data=go.Heatmap(
        z=heatmap_data.values,
        x=list(range(24)),
        y=[days[i] for i in heatmap_data.index],
        colorscale='Blues',
    ))

    fig.update_layout(
        title="PR Creation Activity Heatmap",
        xaxis_title="Hour of Day",
        yaxis_title="Day of Week",
        height=400,
    )

    return fig
