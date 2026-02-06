"""Configuration management for Costco scraper."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv


@dataclass
class Config:
    """Application configuration loaded from environment variables."""

    # Database
    database_url: str

    # Scraper settings
    scrape_delay_min: int
    scrape_delay_max: int
    headless: bool

    # Schedule settings
    schedule_hour: int
    schedule_minute: int

    # Logging
    log_level: str

    # Costco base URL
    base_url: str = "https://www.costco.com.tw"

    @classmethod
    def load(cls) -> "Config":
        """Load configuration from environment variables."""
        load_dotenv()

        return cls(
            database_url=os.getenv(
                "DATABASE_URL",
                "postgresql+psycopg://postgres:postgres@localhost:5432/costco_scraper",
            ),
            scrape_delay_min=int(os.getenv("SCRAPE_DELAY_MIN", "2")),
            scrape_delay_max=int(os.getenv("SCRAPE_DELAY_MAX", "5")),
            headless=os.getenv("HEADLESS", "true").lower() == "true",
            schedule_hour=int(os.getenv("SCHEDULE_HOUR", "3")),
            schedule_minute=int(os.getenv("SCHEDULE_MINUTE", "0")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )


# Global config instance
_config: Config | None = None


def get_config() -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = Config.load()
    return _config
