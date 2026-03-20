"""Configuration management for Lab Result Guardian."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class TimeoutConfig:
    """Timeout thresholds per urgency level (in minutes)."""
    CRITICAL: int = 15
    HIGH: int = 30
    MEDIUM: int = 60
    LOW: int = 120


@dataclass
class EscalationConfig:
    """Escalation chain configuration."""
    chain: list[str] = field(default_factory=lambda: [
        "nurse",
        "resident",
        "attending",
        "department_head"
    ])
    department_overrides: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class LLMConfig:
    """LLM configuration."""
    api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 1024
    temperature: float = 0.7


@dataclass
class MonitorConfig:
    """Monitoring loop configuration."""
    check_interval: int = 60  # seconds
    default_data_path: Path = field(default_factory=lambda: Path("data/sample_lab_results.csv"))
    escalation_config_path: Path = field(default_factory=lambda: Path("data/escalation_config.json"))


@dataclass
class Config:
    """Main configuration container."""
    timeout: TimeoutConfig = field(default_factory=TimeoutConfig)
    escalation: EscalationConfig = field(default_factory=EscalationConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    monitor: MonitorConfig = field(default_factory=MonitorConfig)

    @classmethod
    def from_env(cls) -> "Config":
        """Create config from environment variables."""
        return cls(
            llm=LLMConfig(
                api_key=os.getenv("ANTHROPIC_API_KEY", ""),
                model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"),
            ),
            monitor=MonitorConfig(
                check_interval=int(os.getenv("CHECK_INTERVAL", "60")),
            )
        )


# Global config instance
_config: Config | None = None


def get_config() -> Config:
    """Get the global config instance."""
    global _config
    if _config is None:
        _config = Config.from_env()
    return _config


def set_config(config: Config) -> None:
    """Set the global config instance."""
    global _config
    _config = config
