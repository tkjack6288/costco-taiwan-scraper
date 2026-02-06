"""Tests for the config module."""

import os
import pytest
from unittest.mock import patch

from src.utils.config import Config


class TestConfig:
    """Tests for Config class."""

    def test_config_load_defaults(self):
        """Test loading config with default values."""
        with patch.dict(os.environ, {}, clear=True):
            config = Config.load()

            assert config.scrape_delay_min == 2
            assert config.scrape_delay_max == 5
            assert config.headless is True
            assert config.schedule_hour == 3
            assert config.schedule_minute == 0
            assert config.log_level == "INFO"
            assert config.base_url == "https://www.costco.com.tw"

    def test_config_load_from_env(self):
        """Test loading config from environment variables."""
        env_vars = {
            "DATABASE_URL": "postgresql://test:test@localhost/test",
            "SCRAPE_DELAY_MIN": "5",
            "SCRAPE_DELAY_MAX": "10",
            "HEADLESS": "false",
            "SCHEDULE_HOUR": "6",
            "SCHEDULE_MINUTE": "30",
            "LOG_LEVEL": "DEBUG",
        }

        with patch.dict(os.environ, env_vars, clear=True):
            config = Config.load()

            assert config.database_url == "postgresql://test:test@localhost/test"
            assert config.scrape_delay_min == 5
            assert config.scrape_delay_max == 10
            assert config.headless is False
            assert config.schedule_hour == 6
            assert config.schedule_minute == 30
            assert config.log_level == "DEBUG"

    def test_config_headless_case_insensitive(self):
        """Test headless setting is case insensitive."""
        with patch.dict(os.environ, {"HEADLESS": "TRUE"}, clear=True):
            config = Config.load()
            assert config.headless is True

        with patch.dict(os.environ, {"HEADLESS": "False"}, clear=True):
            config = Config.load()
            assert config.headless is False
