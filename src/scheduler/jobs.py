"""Scheduler jobs for Costco scraper."""

import asyncio
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from ..scraper.crawler import run_crawler
from ..utils.config import get_config
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ScraperScheduler:
    """Scheduler for running the Costco scraper periodically."""

    def __init__(self):
        self.config = get_config()
        self.scheduler = BackgroundScheduler()
        self._is_running = False

    def _run_scraper_job(self) -> None:
        """Execute the scraper job."""
        if self._is_running:
            logger.warning("Previous scrape job still running, skipping...")
            return

        self._is_running = True
        logger.info(f"Starting scheduled scrape job at {datetime.now()}")

        try:
            # Run async crawler in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                stats = loop.run_until_complete(run_crawler())
                logger.info(f"Scheduled scrape completed: {stats}")
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"Scheduled scrape failed: {e}")
        finally:
            self._is_running = False

    def start(self) -> None:
        """Start the scheduler."""
        logger.info(
            f"Starting scheduler - will run daily at "
            f"{self.config.schedule_hour:02d}:{self.config.schedule_minute:02d}"
        )

        # Add the daily scrape job
        self.scheduler.add_job(
            self._run_scraper_job,
            trigger=CronTrigger(
                hour=self.config.schedule_hour,
                minute=self.config.schedule_minute,
            ),
            id="daily_scrape",
            name="Daily Costco Scrape",
            replace_existing=True,
        )

        self.scheduler.start()
        logger.info("Scheduler started successfully")

    def stop(self) -> None:
        """Stop the scheduler."""
        logger.info("Stopping scheduler...")
        self.scheduler.shutdown(wait=True)
        logger.info("Scheduler stopped")

    def run_now(self) -> None:
        """Trigger an immediate scrape run."""
        logger.info("Triggering immediate scrape...")
        self._run_scraper_job()

    def get_next_run_time(self) -> datetime | None:
        """Get the next scheduled run time."""
        job = self.scheduler.get_job("daily_scrape")
        if job:
            return job.next_run_time
        return None

    def is_running(self) -> bool:
        """Check if a scrape job is currently running."""
        return self._is_running
