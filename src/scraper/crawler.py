"""Main crawler logic for Costco Taiwan website."""

import asyncio
from typing import Optional

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from .browser import BrowserManager
from .parser import ProductParser
from ..database.repository import (
    get_session,
    init_database,
    ProductRepository,
    ScrapeLogRepository,
)
from ..utils.config import get_config
from ..utils.logger import get_logger

logger = get_logger(__name__)


class CostcoCrawler:
    """Main crawler for Costco Taiwan website."""

    # Known category URLs for Costco Taiwan
    CATEGORY_URLS = [
        "/c/grocery",  # 食品雜貨
        "/c/health-beauty",  # 保健美容
        "/c/home-improvement",  # 居家生活
        "/c/electronics",  # 3C電子
        "/c/appliances",  # 家電
        "/c/baby-kids",  # 母嬰兒童
        "/c/sports-outdoor",  # 運動戶外
        "/c/clothing",  # 服飾
        "/c/office",  # 辦公用品
    ]

    def __init__(self):
        self.config = get_config()
        self.browser_manager = BrowserManager()
        self.parser = ProductParser()
        self.base_url = self.config.base_url

    async def run(self) -> dict:
        """Run the full scraping process.

        Returns:
            Dict with scraping statistics
        """
        logger.info("Starting Costco Taiwan scraper...")

        # Initialize database
        init_database()

        stats = {
            "total_products": 0,
            "new_products": 0,
            "updated_products": 0,
            "errors": 0,
        }

        # Create scrape log entry
        with get_session() as session:
            log_repo = ScrapeLogRepository(session)
            scrape_log = log_repo.create()
            log_id = scrape_log.id

        try:
            async with self.browser_manager as browser:
                page = await browser.new_page()

                # Navigate to homepage first
                await self._navigate_with_retry(page, self.base_url)
                await browser.random_delay()

                # Get all category URLs
                category_urls = await self._get_all_categories(page)

                # Scrape each category
                for category in category_urls:
                    try:
                        category_stats = await self._scrape_category(
                            page, category["url"], category["name"]
                        )
                        stats["total_products"] += category_stats["total"]
                        stats["new_products"] += category_stats["new"]
                        stats["updated_products"] += category_stats["updated"]
                    except Exception as e:
                        logger.error(f"Error scraping category {category['name']}: {e}")
                        stats["errors"] += 1

                await page.close()

            # Update scrape log with success
            with get_session() as session:
                log_repo = ScrapeLogRepository(session)
                log_repo.update(
                    log_id,
                    total_products=stats["total_products"],
                    new_products=stats["new_products"],
                    updated_products=stats["updated_products"],
                    status="success",
                )

        except Exception as e:
            logger.error(f"Scraper failed: {e}")
            with get_session() as session:
                log_repo = ScrapeLogRepository(session)
                log_repo.update(log_id, status="failed", error_message=str(e))
            raise

        logger.info(
            f"Scraping completed: {stats['total_products']} total, "
            f"{stats['new_products']} new, {stats['updated_products']} updated"
        )

        return stats

    async def _get_all_categories(self, page: Page) -> list[dict]:
        """Get all category URLs to scrape.

        Args:
            page: Playwright page

        Returns:
            List of category dicts with name and url
        """
        # Try to get categories from navigation
        categories = await self.parser.get_category_urls(page)

        # If no categories found, use predefined list
        if not categories:
            logger.info("Using predefined category list")
            categories = [
                {"name": url.split("/")[-1].replace("-", " ").title(), "url": f"{self.base_url}{url}"}
                for url in self.CATEGORY_URLS
            ]

        return categories

    async def _scrape_category(
        self, page: Page, category_url: str, category_name: str
    ) -> dict:
        """Scrape all products in a category.

        Args:
            page: Playwright page
            category_url: URL of the category page
            category_name: Name of the category

        Returns:
            Dict with scraping statistics for this category
        """
        logger.info(f"Scraping category: {category_name}")

        stats = {"total": 0, "new": 0, "updated": 0}
        page_num = 1
        max_pages = 50  # Safety limit

        while page_num <= max_pages:
            # Construct page URL
            page_url = f"{category_url}?page={page_num}" if page_num > 1 else category_url

            try:
                await self._navigate_with_retry(page, page_url)
                await self.browser_manager.scroll_page(page)
                await self.browser_manager.random_delay()

                # Parse products on this page
                products = await self.parser.parse_category_page(page)

                if not products:
                    logger.info(f"No more products found on page {page_num}")
                    break

                # Scrape each product detail
                for product_preview in products:
                    try:
                        product_data = await self._scrape_product(
                            page, product_preview, category_name
                        )
                        if product_data:
                            is_new = await self._save_product(product_data)
                            stats["total"] += 1
                            if is_new:
                                stats["new"] += 1
                            else:
                                stats["updated"] += 1
                    except Exception as e:
                        logger.warning(f"Error scraping product: {e}")
                        continue

                # Check for next page
                has_next = await self._has_next_page(page)
                if not has_next:
                    break

                page_num += 1

            except Exception as e:
                logger.error(f"Error on category page {page_num}: {e}")
                break

        logger.info(f"Category {category_name} complete: {stats['total']} products")
        return stats

    async def _scrape_product(
        self, page: Page, product_preview: dict, category_name: str
    ) -> Optional[dict]:
        """Scrape individual product detail page.

        Args:
            page: Playwright page
            product_preview: Preview data from category page
            category_name: Name of the current category

        Returns:
            Complete product data or None
        """
        product_url = product_preview.get("product_url")
        if not product_url:
            return None

        try:
            await self._navigate_with_retry(page, product_url)
            await self.browser_manager.random_delay(1, 2)

            # Parse product details
            product_data = await self.parser.parse_product_detail(page)

            # Merge with preview data and add category
            product_data["category"] = category_name
            if not product_data.get("name") and product_preview.get("name"):
                product_data["name"] = product_preview["name"]
            if not product_data.get("price") and product_preview.get("price"):
                product_data["price"] = product_preview["price"]
            if not product_data.get("image_url") and product_preview.get("image_url"):
                product_data["image_url"] = product_preview["image_url"]

            # Ensure we have required fields
            if not product_data.get("sku"):
                product_data["sku"] = product_preview.get("sku")
            if not product_data.get("name"):
                logger.warning(f"Product without name: {product_url}")
                return None

            return product_data

        except PlaywrightTimeout:
            logger.warning(f"Timeout loading product: {product_url}")
            return None
        except Exception as e:
            logger.warning(f"Error scraping product {product_url}: {e}")
            return None

    async def _save_product(self, product_data: dict) -> bool:
        """Save product to database.

        Args:
            product_data: Product data dictionary

        Returns:
            True if new product, False if updated
        """
        with get_session() as session:
            repo = ProductRepository(session)
            _, is_new = repo.upsert(product_data)
            return is_new

    async def _navigate_with_retry(
        self, page: Page, url: str, max_retries: int = 3
    ) -> None:
        """Navigate to URL with retry logic.

        Args:
            page: Playwright page
            url: URL to navigate to
            max_retries: Maximum number of retry attempts
        """
        for attempt in range(max_retries):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                return
            except PlaywrightTimeout:
                if attempt < max_retries - 1:
                    logger.warning(f"Timeout on {url}, retrying ({attempt + 1}/{max_retries})")
                    await asyncio.sleep(2)
                else:
                    raise

    async def _has_next_page(self, page: Page) -> bool:
        """Check if there is a next page link.

        Args:
            page: Playwright page

        Returns:
            True if next page exists
        """
        next_selectors = [
            "a.next-page:not([disabled])",
            "[data-testid='next-page']",
            ".pagination .next:not(.disabled)",
            "a[rel='next']",
        ]

        for selector in next_selectors:
            element = await page.query_selector(selector)
            if element:
                return True

        return False

    async def test_single_product(self, product_url: str) -> dict:
        """Test scraping a single product.

        Args:
            product_url: URL of product to test

        Returns:
            Scraped product data
        """
        logger.info(f"Testing single product: {product_url}")

        async with self.browser_manager as browser:
            page = await browser.new_page()
            await self._navigate_with_retry(page, product_url)
            await self.browser_manager.random_delay(1, 2)

            product_data = await self.parser.parse_product_detail(page)
            await page.close()

        return product_data


async def run_crawler() -> dict:
    """Convenience function to run the crawler."""
    crawler = CostcoCrawler()
    return await crawler.run()


async def test_crawler(product_url: str) -> dict:
    """Convenience function to test scraping a single product."""
    crawler = CostcoCrawler()
    return await crawler.test_single_product(product_url)
