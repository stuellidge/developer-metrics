"""Export module for developer productivity metrics."""
import json
import subprocess
from pathlib import Path
from datetime import datetime
import pandas as pd


def export_to_html(
    notebook_path: str,
    output_dir: str,
    output_name: str = None,
) -> str:
    """
    Export notebook to HTML using nbconvert.

    Args:
        notebook_path: Path to the Jupyter notebook
        output_dir: Directory to save the HTML file
        output_name: Optional output filename (without extension)

    Returns:
        Path to the exported HTML file
    """
    notebook_path = Path(notebook_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if output_name is None:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_name = f"{notebook_path.stem}_{timestamp}"

    output_path = output_dir / f"{output_name}.html"

    cmd = [
        'jupyter', 'nbconvert',
        '--to', 'html',
        '--output-dir', str(output_dir),
        '--output', output_name,
        str(notebook_path)
    ]

    try:
        subprocess.run(cmd, check=True, capture_output=True)
        return str(output_path)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Failed to export notebook: {e.stderr.decode()}")


def export_data_to_csv(
    dataframes: dict[str, pd.DataFrame],
    output_dir: str,
) -> list[str]:
    """
    Export DataFrames to CSV files.

    Args:
        dataframes: Dictionary mapping names to DataFrames
        output_dir: Directory to save CSV files

    Returns:
        List of paths to exported CSV files
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    exported = []

    for name, df in dataframes.items():
        if df is not None and not df.empty:
            output_path = output_dir / f"{name}.csv"
            df.to_csv(output_path, index=False)
            exported.append(str(output_path))

    return exported


def export_summary_json(
    summary: dict,
    output_path: str,
) -> str:
    """
    Export summary statistics to JSON.

    Args:
        summary: Dictionary of summary statistics
        output_path: Path to save JSON file

    Returns:
        Path to the exported JSON file
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert any non-serializable types
    def make_serializable(obj):
        if isinstance(obj, pd.Timestamp):
            return obj.isoformat()
        elif isinstance(obj, (pd.Series, pd.DataFrame)):
            return obj.to_dict()
        elif hasattr(obj, '__dict__'):
            return str(obj)
        return obj

    def convert_dict(d):
        if isinstance(d, dict):
            return {k: convert_dict(make_serializable(v)) for k, v in d.items()}
        elif isinstance(d, list):
            return [convert_dict(make_serializable(item)) for item in d]
        return make_serializable(d)

    serializable = convert_dict(summary)

    with open(output_path, 'w') as f:
        json.dump(serializable, f, indent=2, default=str)

    return str(output_path)


def create_export_summary(
    dora_metrics: dict,
    pr_analytics: dict,
    sprint_metrics: dict = None,
    individual_metrics: dict = None,
    linking_quality: dict = None,
) -> dict:
    """
    Create a comprehensive summary for export.

    Args:
        dora_metrics: DORA metrics dictionary
        pr_analytics: PR analytics dictionary
        sprint_metrics: Sprint metrics dictionary (optional)
        individual_metrics: Individual metrics dictionary (optional)
        linking_quality: Data linking quality metrics (optional)

    Returns:
        Summary dictionary ready for export
    """
    summary = {
        'generated_at': datetime.now().isoformat(),
        'dora_metrics': {
            'deployment_frequency': {
                'value': dora_metrics.get('deployment_frequency', {}).get('value'),
                'tier': dora_metrics.get('deployment_frequency', {}).get('tier'),
            },
            'lead_time': {
                'value': dora_metrics.get('lead_time', {}).get('value'),
                'tier': dora_metrics.get('lead_time', {}).get('tier'),
            },
            'change_failure_rate': {
                'value': dora_metrics.get('change_failure_rate', {}).get('value'),
                'tier': dora_metrics.get('change_failure_rate', {}).get('tier'),
            },
            'mttr': {
                'value': dora_metrics.get('mttr', {}).get('value'),
                'tier': dora_metrics.get('mttr', {}).get('tier'),
            },
        },
        'pr_analytics': {
            'total_prs': pr_analytics.get('total_prs', 0),
            'merged_prs': pr_analytics.get('merged_prs', 0),
            'merge_rate': pr_analytics.get('merge_rate', 0),
            'median_cycle_time_hours': pr_analytics.get('cycle_time', {}).get('median_hours'),
            'size_distribution': pr_analytics.get('size_distribution', {}),
        },
    }

    if sprint_metrics:
        summary['sprint_metrics'] = {
            'average_velocity': sprint_metrics.get('velocity', {}).get('average', 0),
            'median_cycle_time': sprint_metrics.get('cycle_time', {}).get('median'),
        }

    if linking_quality:
        summary['data_quality'] = linking_quality

    if individual_metrics:
        summary['team_size'] = len(individual_metrics.get('contributions', {}))
        summary['burnout_flags_count'] = len(individual_metrics.get('burnout_flags', {}))

    return summary
