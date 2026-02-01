# Developer Productivity Metrics Dashboard

A Jupyter notebook-based proof-of-concept for collecting developer productivity metrics from GitHub and Jira, calculating DORA metrics, and producing visualizations for CTO-level analysis.

## Features

- **GitHub Data Collection**: Pull requests, reviews, and code change metrics
- **Jira Data Collection**: Issues, sprints, and cycle time from changelogs
- **DORA Metrics**: Deployment frequency, lead time, change failure rate, MTTR
- **Sprint Metrics**: Velocity, completion rate, cycle time statistics
- **PR Analytics**: Size distribution, review patterns, time analysis
- **Interactive Visualizations**: Plotly-based dashboards and charts
- **Individual Analysis**: Contribution distribution, burnout risk flags (CTO-only)
- **Export**: CSV data files, JSON summaries, HTML reports

## Prerequisites

- Python 3.10+ (recommended: 3.11 or 3.12)
- GitHub Personal Access Token (fine-grained, with read permissions)
- Jira API Token and account credentials

## Installation

1. **Clone or download the repository**

2. **Create and activate a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```

   Edit `.env` with your credentials:
   ```
   # GitHub Configuration
   GITHUB_TOKEN=ghp_your_personal_access_token_here
   GITHUB_ORG=your-organization-name

   # Jira Configuration
   JIRA_URL=https://yourcompany.atlassian.net
   JIRA_EMAIL=your.email@company.com
   JIRA_API_TOKEN=your_jira_api_token_here
   JIRA_BOARD_ID=123  # Optional: for sprint data
   ```

## Getting API Credentials

### GitHub Personal Access Token

1. Go to GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens
2. Click "Generate new token"
3. Set the token name and expiration
4. Under "Repository access", select your organization's repositories
5. Under "Permissions", enable read access for:
   - Contents
   - Pull requests
   - Issues
6. Generate and copy the token

### Jira API Token

1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Give it a label and create
4. Copy the token (you won't be able to see it again)

## Running the Notebook

1. **Start JupyterLab**
   ```bash
   jupyter lab
   ```

2. **Open the notebook**

   Navigate to `productivity_metrics.ipynb` in the JupyterLab file browser.

3. **Run the notebook**

   Run all cells: `Kernel → Restart Kernel and Run All Cells`

   Or run cells individually using `Shift+Enter`.

4. **First run notes**
   - The first run will fetch data from GitHub and Jira APIs
   - Data is cached to `data/` directory for subsequent runs
   - Set `FORCE_REFRESH = True` in the notebook to fetch fresh data

## Configuration

### Analysis Period

In the notebook's Configuration section, adjust:
```python
ANALYSIS_DAYS = 90  # Number of days to look back
SPRINT_COUNT = 6    # Number of recent sprints to analyze
```

### Jira Projects

Update the project keys to match your Jira projects:
```python
JIRA_PROJECTS = ['PROJ', 'TEAM']  # Your project keys
```

## Project Structure

```
developer-metrics/
├── productivity_metrics.ipynb  # Main analysis notebook
├── requirements.txt            # Python dependencies
├── .env.example               # Environment variable template
├── .env                       # Your credentials (not committed)
├── CLAUDE.md                  # AI assistant instructions
├── src/                       # Source modules
│   ├── github_collector.py    # GitHub API client
│   ├── jira_collector.py      # Jira API client
│   ├── data_linker.py         # PR-to-issue linking
│   ├── dora_metrics.py        # DORA calculations
│   ├── sprint_metrics.py      # Sprint analytics
│   ├── pr_analytics.py        # PR metrics
│   ├── visualizations.py      # Plotly charts
│   ├── individual_metrics.py  # Individual analysis
│   ├── insights.py            # Recommendations
│   └── export.py              # Export utilities
├── tests/                     # Test suite
├── data/                      # Cached API data (gitignored)
└── reports/                   # Generated reports (gitignored)
```

## DORA Metrics Thresholds

| Metric | Elite | High | Medium | Low |
|--------|-------|------|--------|-----|
| Deployment Frequency | ≥1/day | ≥1/week | ≥1/month | <1/month |
| Lead Time | <24h | <1 week | <1 month | >1 month |
| Change Failure Rate | ≤5% | ≤10% | ≤20% | >20% |
| MTTR | <1h | <24h | <1 week | >1 week |

## Exporting Reports

### HTML Report
```bash
jupyter nbconvert --to html --output-dir=./reports productivity_metrics.ipynb
```

### PDF Report (requires LaTeX)
```bash
jupyter nbconvert --to pdf --output-dir=./reports productivity_metrics.ipynb
```

### Programmatic Export

The notebook exports data automatically:
- CSV files: `data/prs.csv`, `data/issues.csv`, `data/reviews.csv`
- JSON summary: `reports/summary.json`

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_dora_metrics.py -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html
```

## API Rate Limits

- **GitHub**: 5,000 requests/hour (authenticated)
- Each PR with reviews ≈ 3-5 API calls
- Data is cached to `data/` directory to avoid repeated API calls
- Set `FORCE_REFRESH = True` only when you need fresh data

## Troubleshooting

### "Missing environment variables" warning
Ensure your `.env` file exists and contains all required variables.

### GitHub API rate limiting
Wait for the rate limit to reset, or use caching by setting `FORCE_REFRESH = False`.

### Jira authentication errors
Verify your Jira URL includes `https://` and your API token is correct.

### Import errors
Ensure you're running from the project root directory and the virtual environment is activated.

## Security Notes

- Never commit `.env` to version control
- The `.gitignore` file excludes sensitive files by default
- Individual contribution data (Section 8) should be treated as confidential
- Review exported reports before sharing to ensure no sensitive data is included

## License

This is a proof-of-concept project. Use at your own discretion.
