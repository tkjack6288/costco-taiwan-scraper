"""Tests for the repository module."""

import pytest
from decimal import Decimal
from unittest.mock import MagicMock, patch

from src.database.models import Product, ScrapeLog


class TestProductModel:
    """Tests for Product model."""

    def test_product_to_dict(self):
        """Test product to_dict method."""
        product = Product(
            id=1,
            sku="12345",
            name="Test Product",
            price=Decimal("999.00"),
            in_stock=True,
        )

        result = product.to_dict()

        assert result["sku"] == "12345"
        assert result["name"] == "Test Product"
        assert result["price"] == 999.0
        assert result["in_stock"] is True

    def test_product_repr(self):
        """Test product string representation."""
        product = Product(sku="12345", name="A very long product name that should be truncated")

        repr_str = repr(product)

        assert "12345" in repr_str
        assert "A very long product name" in repr_str


class TestScrapeLogModel:
    """Tests for ScrapeLog model."""

    def test_scrape_log_to_dict(self):
        """Test scrape log to_dict method."""
        log = ScrapeLog(
            id=1,
            total_products=100,
            new_products=50,
            updated_products=50,
            status="success",
        )

        result = log.to_dict()

        assert result["total_products"] == 100
        assert result["new_products"] == 50
        assert result["status"] == "success"

    def test_scrape_log_repr(self):
        """Test scrape log string representation."""
        log = ScrapeLog(id=1, status="running", total_products=0)

        repr_str = repr(log)

        assert "1" in repr_str
        assert "running" in repr_str
