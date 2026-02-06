"""Tests for the parser module."""

import pytest
from decimal import Decimal

from src.scraper.parser import ProductParser


class TestProductParser:
    """Tests for ProductParser class."""

    @pytest.fixture
    def parser(self):
        """Create a parser instance for testing."""
        return ProductParser()

    def test_clean_price_basic(self, parser):
        """Test basic price cleaning."""
        assert parser._clean_price("NT$1,234") == Decimal("1234")
        assert parser._clean_price("$999") == Decimal("999")
        assert parser._clean_price("NT$ 2,500") == Decimal("2500")

    def test_clean_price_decimal(self, parser):
        """Test price cleaning with decimals."""
        assert parser._clean_price("NT$1,234.56") == Decimal("1234.56")
        assert parser._clean_price("$99.99") == Decimal("99.99")

    def test_clean_price_invalid(self, parser):
        """Test price cleaning with invalid input."""
        assert parser._clean_price("") is None
        assert parser._clean_price(None) is None
        assert parser._clean_price("free") is None

    def test_extract_sku_from_url(self, parser):
        """Test SKU extraction from various URL formats."""
        assert parser._extract_sku("/p/12345") == "12345"
        assert parser._extract_sku("https://www.costco.com.tw/p/67890") == "67890"
        assert parser._extract_sku("/product-name-12345.html") == "12345"

    def test_extract_sku_no_match(self, parser):
        """Test SKU extraction when no SKU found."""
        assert parser._extract_sku("/category/food") is None
        assert parser._extract_sku("https://www.costco.com.tw") is None


class TestParserIntegration:
    """Integration tests for parser (require async)."""

    @pytest.fixture
    def parser(self):
        """Create a parser instance for testing."""
        return ProductParser()

    @pytest.mark.asyncio
    async def test_parser_initialization(self, parser):
        """Test parser initializes correctly."""
        assert parser.base_url == "https://www.costco.com.tw"
