# Lab Result Guardian

## Project Overview

**Lab Result Guardian** is a state machine system for monitoring laboratory result status. Its main features include:

- **State Machine Management**: Tracks the complete lifecycle of lab results from publication to resolution
- **Abandonment Detection**: Automatically detects unacknowledged lab results that exceed timeout thresholds
- **Escalation Chain**: Automatically triggers escalation procedures based on urgency level (Nurse → Resident → Attending Physician → Department Head)
- **LLM Rescue Reports**: Uses large language models to generate readable rescue reports for quickly handling abandoned lab results

## Core Concepts

### Lab Result States

| State | Description |
|-------|-------------|
| PUBLISHED | Result has been published, awaiting acknowledgment |
| ACKNOWLEDGED | Result has been acknowledged |
| ACTIONED | Action has been taken |
| RESOLVED | Issue has been resolved |
| ESCALATED | Result has been escalated |

### Urgency Levels and Timeout Thresholds

| Urgency Level | Timeout Threshold |
|---------------|-------------------|
| CRITICAL | 15 minutes |
| HIGH | 30 minutes |
| MEDIUM | 60 minutes |
| LOW | 120 minutes |

## Tech Stack

- **Python 3.10+**
- **pandas**: Data processing
- **click**: CLI framework
- **rich**: Terminal output formatting
- **anthropic**: LLM API integration
- **python-dotenv**: Environment variable management

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and fill in your API key:

```bash
cp .env.example .env
```

In `.env`, set:

```
ANTHROPIC_API_KEY=your_api_key_here
```

## Usage

### View Current Status

```bash
python -m src.cli status
```

### Generate Rescue Report

```bash
python -m src.cli report --output rescue_report.txt
```

### Continuous Monitoring

```bash
python -m src.cli monitor --interval 60
```

### Filter by Urgency Level

```bash
python -m src.cli status --urgency-filter CRITICAL
```

### JSON Output

```bash
python -m src.cli status --json
```

## Project Structure

```
lab-result-guardian/
├── data/                      # Data directory
│   ├── sample_lab_results.csv # Sample lab result data
│   └── escalation_config.json  # Escalation configuration
├── templates/                 # Templates directory
├── src/                       # Source code
│   ├── __init__.py
│   ├── cli.py                 # CLI interface
│   ├── config.py              # Configuration management
│   ├── models.py              # Data models
│   ├── state_machine.py       # State machine
│   ├── escalation.py           # Escalation chain
│   └── llm_reports.py         # LLM report generation
├── templates/                 # Templates directory
├── buymeacoffee.png           # Donation image
├── .gitignore
├── requirements.txt
└── README.md
```

## Data Format

### Lab Results CSV

| Field | Description |
|-------|-------------|
| id | Unique identifier for the lab result |
| patient_id | Patient ID |
| test_name | Test name |
| value | Test value |
| unit | Unit |
| ref_low | Reference low |
| ref_high | Reference high |
| urgency_level | Urgency level |
| ordering_provider | Ordering provider |
| responsible_provider | Responsible provider |
| status | Current status |
| published_at | Published timestamp |
| acknowledged_at | Acknowledged timestamp |
| actioned_at | Actioned timestamp |

### Escalation Configuration JSON

```json
{
  "default_chain": ["nurse", "resident", "attending", "department_head"],
  "departments": {
    "internal_medicine": { ... },
    "surgery": { ... },
    "emergency": { ... },
    "icu": { ... }
  }
}
```

## License

MIT License
