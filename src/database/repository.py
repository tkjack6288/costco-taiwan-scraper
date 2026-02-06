"""Data access layer for Costco scraper."""

from contextlib import contextmanager
from datetime import datetime
from typing import Generator, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .models import Base, Product, ScrapeLog
from ..utils.config import get_config
from ..utils.logger import get_logger

logger = get_logger(__name__)

_engine = None
_SessionLocal = None


def get_engine():
    """Get or create SQLAlchemy engine."""
    global _engine
    if _engine is None:
        config = get_config()
        _engine = create_engine(config.database_url, echo=False, pool_pre_ping=True)
    return _engine


def get_session_factory():
    """Get or create session factory."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    return _SessionLocal


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get a database session context manager."""
    SessionLocal = get_session_factory()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_database():
    """Initialize database tables."""
    engine = get_engine()
    Base.metadata.create_all(engine)
    logger.info("Database tables created successfully")


class ProductRepository:
    """Repository for Product CRUD operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_sku(self, sku: str) -> Optional[Product]:
        """Get product by SKU."""
        return self.session.query(Product).filter(Product.sku == sku).first()

    def get_all(self) -> list[Product]:
        """Get all products."""
        return self.session.query(Product).all()

    def get_by_category(self, category: str) -> list[Product]:
        """Get products by category."""
        return self.session.query(Product).filter(Product.category == category).all()

    def create(self, product_data: dict) -> Product:
        """Create a new product."""
        product = Product(**product_data)
        self.session.add(product)
        self.session.flush()
        logger.debug(f"Created product: {product.sku}")
        return product

    def update(self, sku: str, product_data: dict) -> Optional[Product]:
        """Update an existing product."""
        product = self.get_by_sku(sku)
        if product:
            for key, value in product_data.items():
                if hasattr(product, key) and key not in ("id", "sku", "created_at"):
                    setattr(product, key, value)
            product.updated_at = datetime.utcnow()
            self.session.flush()
            logger.debug(f"Updated product: {sku}")
        return product

    def upsert(self, product_data: dict) -> tuple[Product, bool]:
        """Insert or update a product.

        Returns:
            Tuple of (product, is_new) where is_new indicates if it was created
        """
        sku = product_data.get("sku")
        if not sku:
            raise ValueError("Product data must contain 'sku'")

        existing = self.get_by_sku(sku)
        if existing:
            product = self.update(sku, product_data)
            return product, False
        else:
            product = self.create(product_data)
            return product, True

    def delete(self, sku: str) -> bool:
        """Delete a product by SKU."""
        product = self.get_by_sku(sku)
        if product:
            self.session.delete(product)
            self.session.flush()
            logger.debug(f"Deleted product: {sku}")
            return True
        return False

    def count(self) -> int:
        """Get total product count."""
        return self.session.query(Product).count()


class ScrapeLogRepository:
    """Repository for ScrapeLog CRUD operations."""

    def __init__(self, session: Session):
        self.session = session

    def create(self) -> ScrapeLog:
        """Create a new scrape log entry."""
        log = ScrapeLog(started_at=datetime.utcnow(), status="running")
        self.session.add(log)
        self.session.flush()
        logger.info(f"Started scrape session: {log.id}")
        return log

    def update(
        self,
        log_id: int,
        total_products: int = 0,
        new_products: int = 0,
        updated_products: int = 0,
        status: str = "success",
        error_message: Optional[str] = None,
    ) -> Optional[ScrapeLog]:
        """Update a scrape log entry."""
        log = self.session.query(ScrapeLog).filter(ScrapeLog.id == log_id).first()
        if log:
            log.finished_at = datetime.utcnow()
            log.total_products = total_products
            log.new_products = new_products
            log.updated_products = updated_products
            log.status = status
            log.error_message = error_message
            self.session.flush()
            logger.info(
                f"Scrape session {log_id} finished: {status}, "
                f"total={total_products}, new={new_products}, updated={updated_products}"
            )
        return log

    def get_latest(self) -> Optional[ScrapeLog]:
        """Get the most recent scrape log."""
        return (
            self.session.query(ScrapeLog)
            .order_by(ScrapeLog.started_at.desc())
            .first()
        )

    def get_all(self, limit: int = 100) -> list[ScrapeLog]:
        """Get recent scrape logs."""
        return (
            self.session.query(ScrapeLog)
            .order_by(ScrapeLog.started_at.desc())
            .limit(limit)
            .all()
        )
