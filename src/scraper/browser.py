"""Playwright browser management with stealth mode."""

import asyncio
import random
from typing import Optional

from playwright.async_api import Browser, BrowserContext, Page, async_playwright
from playwright_stealth import stealth_async

from ..utils.config import get_config
from ..utils.logger import get_logger

logger = get_logger(__name__)

# User-Agent pool for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


class BrowserManager:
    """Manages Playwright browser instance with anti-detection features."""

    def __init__(self):
        self.config = get_config()
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None

    async def start(self) -> None:
        """Start the browser with stealth settings."""
        logger.info("Starting browser...")

        self.playwright = await async_playwright().start()

        # Launch browser with anti-detection arguments
        self.browser = await self.playwright.chromium.launch(
            headless=self.config.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-infobars",
                "--window-size=1920,1080",
                "--start-maximized",
            ],
        )

        # Create browser context with random user agent
        user_agent = random.choice(USER_AGENTS)
        self.context = await self.browser.new_context(
            user_agent=user_agent,
            viewport={"width": 1920, "height": 1080},
            locale="zh-TW",
            timezone_id="Asia/Taipei",
        )

        logger.info(f"Browser started with user agent: {user_agent[:50]}...")

    async def new_page(self) -> Page:
        """Create a new page with stealth mode enabled."""
        if not self.context:
            raise RuntimeError("Browser not started. Call start() first.")

        page = await self.context.new_page()

        # Apply stealth mode to hide automation
        await stealth_async(page)

        # Set extra headers
        await page.set_extra_http_headers({
            "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        })

        return page

    async def close(self) -> None:
        """Close the browser and cleanup resources."""
        logger.info("Closing browser...")

        if self.context:
            await self.context.close()
            self.context = None

        if self.browser:
            await self.browser.close()
            self.browser = None

        if self.playwright:
            await self.playwright.stop()
            self.playwright = None

        logger.info("Browser closed")

    async def random_delay(self, min_delay: Optional[float] = None, max_delay: Optional[float] = None) -> None:
        """Add random delay to simulate human behavior.

        Args:
            min_delay: Minimum delay in seconds (default from config)
            max_delay: Maximum delay in seconds (default from config)
        """
        min_d = min_delay if min_delay is not None else self.config.scrape_delay_min
        max_d = max_delay if max_delay is not None else self.config.scrape_delay_max
        delay = random.uniform(min_d, max_d)
        logger.debug(f"Waiting {delay:.2f} seconds...")
        await asyncio.sleep(delay)

    async def scroll_page(self, page: Page, scroll_count: int = 3) -> None:
        """Scroll page to load lazy-loaded content.

        Args:
            page: Playwright page instance
            scroll_count: Number of scroll iterations
        """
        for i in range(scroll_count):
            await page.evaluate("window.scrollBy(0, window.innerHeight)")
            await asyncio.sleep(random.uniform(0.5, 1.5))
            logger.debug(f"Scroll {i + 1}/{scroll_count}")

        # Scroll back to top
        await page.evaluate("window.scrollTo(0, 0)")

    async def __aenter__(self) -> "BrowserManager":
        """Async context manager entry."""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.close()
