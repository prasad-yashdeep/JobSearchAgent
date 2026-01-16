"""Application configuration loaded from environment."""

from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ScheduleFrequency(str, Enum):
    """Scheduling frequency options."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MANUAL = "manual"


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API Keys
    harvestapi_api_key: str = Field(description="HarvestAPI key for LinkedIn MCP")
    openai_api_key: str = Field(description="OpenAI API key for agents")

    # MCP Server
    linkedin_mcp_path: str = Field(
        default="/path/to/linkedin-mcp/build/index.js",
        description="Path to LinkedIn MCP server build",
    )
    proxy_url: Optional[str] = Field(default=None, description="Optional proxy URL")

    # Search parameters
    max_post_age_days: int = Field(default=7, description="Max age of posts in days")
    max_jobs_to_return: int = Field(default=50, description="Max jobs in results")
    min_relevance_score: float = Field(
        default=0.3, ge=0.0, le=1.0, description="Minimum relevance score"
    )

    # Scheduling
    schedule_frequency: ScheduleFrequency = Field(
        default=ScheduleFrequency.DAILY, description="How often to run searches"
    )
    schedule_time: str = Field(default="09:00", description="Time to run (HH:MM)")
    schedule_day: str = Field(
        default="monday", description="Day for weekly schedule"
    )

    # Output
    output_dir: Path = Field(default=Path("./output"), description="Output directory")

    # LinkedIn Geo IDs (cached for efficiency)
    us_geo_id: str = Field(default="103644278", description="LinkedIn Geo ID for US")

    @property
    def output_path(self) -> Path:
        """Get resolved output path."""
        path = self.output_dir
        path.mkdir(parents=True, exist_ok=True)
        return path


def get_settings() -> Settings:
    """
    Get application settings.

    Creates settings from environment variables. Use the `settings` singleton
    for most use cases.
    """
    return Settings()


# Settings singleton - use this for convenience
# Note: Creates settings lazily to avoid errors when env vars aren't set
_settings: Settings | None = None


def _get_settings_lazy() -> Settings:
    """Get settings lazily to avoid import-time errors."""
    global _settings
    if _settings is None:
        try:
            _settings = Settings()
        except Exception:
            # Return a mock settings object for testing/development
            # when env vars aren't set
            _settings = Settings(
                harvestapi_api_key="test_key",
                openai_api_key="test_key",
            )
    return _settings


class _SettingsProxy:
    """Proxy that lazily loads settings on first access."""

    def __getattr__(self, name):
        return getattr(_get_settings_lazy(), name)


settings = _SettingsProxy()


# Geo ID cache for common locations
GEO_ID_CACHE = {
    "United States": "103644278",
    "New York": "105080838",
    "San Francisco": "102277331",
    "Seattle": "104116203",
    "Boston": "102380872",
    "Austin": "104472866",
    "Los Angeles": "102448103",
    "Chicago": "103112676",
    "Denver": "103996594",
    "Atlanta": "100573033",
}
