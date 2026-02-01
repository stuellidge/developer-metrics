# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Jupyter notebook-based proof-of-concept for developer productivity metrics. The notebook collects data from GitHub and Jira APIs, calculates DORA metrics and individual contribution patterns, and produces visualizations for CTO-level analysis.

## Development Environment

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Launch JupyterLab
jupyter lab
```

Required Python 3.10+ (recommend 3.11 or 3.12).

## Key Dependencies

- **API Clients**: PyGithub, atlassian-python-api
- **Data Processing**: pandas, numpy
- **Visualization**: plotly (primary), matplotlib, seaborn (secondary)
- **Utilities**: python-dotenv, tqdm, nbconvert

## Authentication

Environment variables required in `.env`:
- `GITHUB_TOKEN` - GitHub Personal Access Token (fine-grained, with read permissions for Contents, Pull requests, Issues)
- `GITHUB_ORG` - GitHub organization name
- `JIRA_URL` - Jira Cloud URL (https://yourcompany.atlassian.net)
- `JIRA_EMAIL` - Jira account email
- `JIRA_API_TOKEN` - Jira API token

Never commit `.env` to version control.

## Notebook Structure

Single comprehensive notebook with sections:
1. Configuration - env vars, date ranges, imports
2. GitHub Data Collection - PRs, reviews, deployments
3. Jira Data Collection - issues, sprints, changelogs
4. Data Linking - extract Jira keys from PRs using regex pattern `\b[A-Z][A-Z0-9]+-\d+\b`
5. DORA Metrics - deployment frequency, lead time, CFR, MTTR
6. Sprint Metrics - velocity, completion rate, cycle time
7. PR Analytics - cycle time, review time, size distribution
8. Team-Level Visualizations
9. Individual Contribution Analysis (CTO-Only, confidential)
10. Insights and Recommendations
11. Export - HTML report, CSV data

## DORA Metric Thresholds

| Metric | Elite | High | Medium | Low |
|--------|-------|------|--------|-----|
| Deployment Freq | ≥1/day | ≥1/week | ≥1/month | <1/month |
| Lead Time | <24h | <1 week | <1 month | >1 month |
| Change Failure Rate | ≤5% | ≤10% | ≤20% | >20% |
| MTTR | <1h | <24h | <1 week | >1 week |

## Export Commands

```bash
# Export notebook to HTML
jupyter nbconvert --to html --output-dir=./reports productivity_metrics.ipynb

# Export to PDF (requires LaTeX)
jupyter nbconvert --to pdf productivity_metrics.ipynb
```

## API Rate Limits

- GitHub: 5,000 requests/hour (authenticated)
- Each PR + reviews ≈ 3-5 API calls
- Use caching for repeat runs to avoid hitting limits

## Data Caching Pattern

```python
import pickle
from pathlib import Path

def fetch_with_cache(cache_file, fetch_function):
    cache_path = Path(cache_file)
    if cache_path.exists():
        with open(cache_path, 'rb') as f:
            return pickle.load(f)
    data = fetch_function()
    with open(cache_path, 'wb') as f:
        pickle.dump(data, f)
    return data
```
