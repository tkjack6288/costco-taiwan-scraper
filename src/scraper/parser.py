"""Page parsing utilities for Costco Taiwan website."""

import re
from decimal import Decimal
from typing import Optional
from urllib.parse import urljoin

from playwright.async_api import Page

from ..utils.config import get_config
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ProductParser:
    """Parser for extracting product data from Costco pages."""

    def __init__(self):
        self.config = get_config()
        self.base_url = self.config.base_url

    def _clean_price(self, price_text: str) -> Optional[Decimal]:
        """Extract numeric price from price text.

        Args:
            price_text: Price string like "NT$1,234" or "$1,234"

        Returns:
            Decimal price value or None
        """
        if not price_text:
            return None

        # Remove currency symbols, spaces, and commas
        cleaned = re.sub(r"[NT$,\s]", "", price_text)

        try:
            return Decimal(cleaned)
        except (ValueError, TypeError):
            logger.warning(f"Could not parse price: {price_text}")
            return None

    def _extract_sku(self, url: str) -> Optional[str]:
        """Extract SKU from product URL.

        Args:
            url: Product page URL

        Returns:
            SKU string or None
        """
        # Costco URLs typically contain product ID
        # Example: /p/12345 or .product.12345.html
        patterns = [
            r"/p/(\d+)",
            r"\.product\.(\d+)\.",
            r"product[_-]?id[=:](\d+)",
            r"-(\d{5,})(?:\.html)?$",
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        return None

    async def parse_category_page(self, page: Page) -> list[dict]:
        """Parse category/listing page to extract product links.

        Args:
            page: Playwright page on a category listing

        Returns:
            List of product info dicts with url, name, price, image_url
        """
        products = []

        # Wait for product grid to load
        try:
            await page.wait_for_selector(
                "[data-testid='product-tile'], .product-tile, .product-card, .product-list-item",
                timeout=10000,
            )
        except Exception:
            logger.warning("No product tiles found on page")
            return products

        # Try multiple selectors for product items
        product_selectors = [
            "[data-testid='product-tile']",
            ".product-tile",
            ".product-card",
            ".product-list-item",
            ".product",
        ]

        product_elements = []
        for selector in product_selectors:
            elements = await page.query_selector_all(selector)
            if elements:
                product_elements = elements
                logger.debug(f"Found {len(elements)} products with selector: {selector}")
                break

        for element in product_elements:
            try:
                product_data = await self._parse_product_tile(element)
                if product_data and product_data.get("product_url"):
                    products.append(product_data)
            except Exception as e:
                logger.warning(f"Error parsing product tile: {e}")
                continue

        logger.info(f"Parsed {len(products)} products from category page")
        return products

    async def _parse_product_tile(self, element) -> Optional[dict]:
        """Parse a single product tile element.

        Args:
            element: Playwright element handle for product tile

        Returns:
            Product data dict or None
        """
        data = {}

        # Extract product link
        link_selectors = ["a[href*='/p/']", "a.product-link", "a[href*='product']", "a"]
        for selector in link_selectors:
            link = await element.query_selector(selector)
            if link:
                href = await link.get_attribute("href")
                if href:
                    data["product_url"] = urljoin(self.base_url, href)
                    data["sku"] = self._extract_sku(href)
                    break

        # Extract product name
        name_selectors = [
            "[data-testid='product-name']",
            ".product-name",
            ".product-title",
            "h2",
            "h3",
            ".title",
        ]
        for selector in name_selectors:
            name_el = await element.query_selector(selector)
            if name_el:
                name = await name_el.text_content()
                if name:
                    data["name"] = name.strip()
                    break

        # Extract price
        price_selectors = [
            "[data-testid='product-price']",
            ".product-price",
            ".price",
            ".price-value",
        ]
        for selector in price_selectors:
            price_el = await element.query_selector(selector)
            if price_el:
                price_text = await price_el.text_content()
                data["price"] = self._clean_price(price_text)
                break

        # Extract image
        img_selectors = ["img[src*='product']", "img.product-image", "img"]
        for selector in img_selectors:
            img = await element.query_selector(selector)
            if img:
                src = await img.get_attribute("src") or await img.get_attribute("data-src")
                if src:
                    data["image_url"] = urljoin(self.base_url, src)
                    break

        return data if data.get("product_url") else None

    async def parse_product_detail(self, page: Page) -> dict:
        """Parse product detail page for full product information.

        Args:
            page: Playwright page on a product detail page

        Returns:
            Complete product data dictionary
        """
        data = {
            "product_url": page.url,
            "sku": self._extract_sku(page.url),
        }

        # Wait for main content
        try:
            await page.wait_for_selector(
                "[data-testid='product-detail'], .product-detail, .pdp-main, #product-page",
                timeout=10000,
            )
        except Exception:
            logger.warning("Product detail container not found")

        # Extract product name
        name = await self._get_text(page, [
            "[data-testid='product-name']",
            ".product-name",
            ".product-title",
            "h1.title",
            "h1",
        ])
        if name:
            data["name"] = name

        # Extract prices
        price_text = await self._get_text(page, [
            "[data-testid='product-price']",
            ".product-price .current-price",
            ".product-price",
            ".price-current",
            ".sale-price",
        ])
        data["price"] = self._clean_price(price_text) if price_text else None

        original_price_text = await self._get_text(page, [
            ".original-price",
            ".price-original",
            ".was-price",
            ".list-price",
        ])
        data["original_price"] = self._clean_price(original_price_text) if original_price_text else None

        # Extract description
        description = await self._get_text(page, [
            "[data-testid='product-description']",
            ".product-description",
            ".description",
            "#product-description",
        ])
        if description:
            data["description"] = description.strip()

        # Extract specifications
        data["specifications"] = await self._parse_specifications(page)

        # Extract category breadcrumbs
        categories = await self._parse_breadcrumbs(page)
        if categories:
            data["category"] = categories[0] if len(categories) > 0 else None
            data["subcategory"] = categories[1] if len(categories) > 1 else None

        # Extract images
        data["image_urls"] = await self._parse_images(page)
        if data["image_urls"]:
            data["image_url"] = data["image_urls"][0]

        # Check stock status
        data["in_stock"] = await self._check_stock_status(page)

        return data

    async def _get_text(self, page: Page, selectors: list[str]) -> Optional[str]:
        """Get text content from first matching selector.

        Args:
            page: Playwright page
            selectors: List of CSS selectors to try

        Returns:
            Text content or None
        """
        for selector in selectors:
            try:
                element = await page.query_selector(selector)
                if element:
                    text = await element.text_content()
                    if text and text.strip():
                        return text.strip()
            except Exception:
                continue
        return None

    async def _parse_specifications(self, page: Page) -> dict:
        """Parse product specifications table.

        Args:
            page: Playwright page

        Returns:
            Dictionary of specifications
        """
        specs = {}

        spec_selectors = [
            ".product-specifications tr",
            ".specifications tr",
            ".spec-table tr",
            "[data-testid='specifications'] tr",
        ]

        for selector in spec_selectors:
            rows = await page.query_selector_all(selector)
            if rows:
                for row in rows:
                    try:
                        th = await row.query_selector("th, td:first-child")
                        td = await row.query_selector("td:last-child, td:nth-child(2)")
                        if th and td:
                            key = await th.text_content()
                            value = await td.text_content()
                            if key and value:
                                specs[key.strip()] = value.strip()
                    except Exception:
                        continue
                break

        return specs

    async def _parse_breadcrumbs(self, page: Page) -> list[str]:
        """Parse category breadcrumbs.

        Args:
            page: Playwright page

        Returns:
            List of category names
        """
        categories = []

        breadcrumb_selectors = [
            ".breadcrumb a",
            ".breadcrumbs a",
            "[data-testid='breadcrumb'] a",
            "nav.breadcrumb a",
        ]

        for selector in breadcrumb_selectors:
            crumbs = await page.query_selector_all(selector)
            if crumbs:
                for crumb in crumbs[1:]:  # Skip home
                    text = await crumb.text_content()
                    if text and text.strip():
                        categories.append(text.strip())
                break

        return categories

    async def _parse_images(self, page: Page) -> list[str]:
        """Parse all product images.

        Args:
            page: Playwright page

        Returns:
            List of image URLs
        """
        images = []

        img_selectors = [
            ".product-gallery img",
            ".product-images img",
            "[data-testid='product-image'] img",
            ".pdp-gallery img",
        ]

        for selector in img_selectors:
            img_elements = await page.query_selector_all(selector)
            if img_elements:
                for img in img_elements:
                    src = await img.get_attribute("src") or await img.get_attribute("data-src")
                    if src and not src.startswith("data:"):
                        full_url = urljoin(self.base_url, src)
                        if full_url not in images:
                            images.append(full_url)
                break

        # Fallback: get main product image
        if not images:
            main_img = await page.query_selector(
                ".product-image img, #product-image img, [data-testid='main-image'] img"
            )
            if main_img:
                src = await main_img.get_attribute("src")
                if src:
                    images.append(urljoin(self.base_url, src))

        return images

    async def _check_stock_status(self, page: Page) -> bool:
        """Check if product is in stock.

        Args:
            page: Playwright page

        Returns:
            True if in stock, False otherwise
        """
        # Check for out of stock indicators
        out_of_stock_selectors = [
            ".out-of-stock",
            "[data-testid='out-of-stock']",
            ".sold-out",
            ".unavailable",
        ]

        for selector in out_of_stock_selectors:
            element = await page.query_selector(selector)
            if element:
                return False

        # Check for add to cart button
        add_to_cart = await page.query_selector(
            "button[data-testid='add-to-cart'], .add-to-cart:not([disabled]), #add-to-cart-button"
        )

        return add_to_cart is not None

    async def get_category_urls(self, page: Page) -> list[dict]:
        """Get all category URLs from navigation.

        Args:
            page: Playwright page on homepage or navigation

        Returns:
            List of dicts with category name and url
        """
        categories = []

        nav_selectors = [
            "nav a[href*='/c/']",
            ".category-nav a",
            ".main-nav a[href*='category']",
            "[data-testid='category-link']",
        ]

        for selector in nav_selectors:
            links = await page.query_selector_all(selector)
            if links:
                for link in links:
                    href = await link.get_attribute("href")
                    text = await link.text_content()
                    if href and text:
                        categories.append({
                            "name": text.strip(),
                            "url": urljoin(self.base_url, href),
                        })
                break

        logger.info(f"Found {len(categories)} category URLs")
        return categories
