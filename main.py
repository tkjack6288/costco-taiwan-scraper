"""Main entry point for Costco Taiwan scraper."""

import argparse
import asyncio
import signal
import sys
import time

from src.database.repository import init_database
from src.scheduler.jobs import ScraperScheduler
from src.scraper.crawler import run_crawler, test_crawler
from src.utils.config import get_config
from src.utils.logger import setup_logger


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Costco Taiwan Web Scraper",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py              # Start scheduler (runs daily)
  python main.py --run-once   # Run scraper once and exit
  python main.py --test       # Test with a sample product
  python main.py --test-url <url>  # Test with specific product URL
        """,
    )
    parser.add_argument(
        "--run-once",
        action="store_true",
        help="Run the scraper once and exit",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Test scraping with a sample product",
    )
    parser.add_argument(
        "--test-url",
        type=str,
        help="Test scraping with a specific product URL",
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize database tables and exit",
    )

    return parser.parse_args()


def run_once():
    """Run the scraper once."""
    print("Running scraper once...")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        stats = loop.run_until_complete(run_crawler())
        print(f"\nScraping completed!")
        print(f"  Total products: {stats['total_products']}")
        print(f"  New products: {stats['new_products']}")
        print(f"  Updated products: {stats['updated_products']}")
    finally:
        loop.close()


def run_test(product_url: str = None):
    """Test scraping with a sample product."""
    # Use a sample Costco Taiwan product URL for testing
    test_url = product_url or "https://www.costco.com.tw"

    print(f"Testing scraper with: {test_url}")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        data = loop.run_until_complete(test_crawler(test_url))
        print("\nScraped product data:")
        for key, value in data.items():
            if isinstance(value, list) and len(value) > 3:
                print(f"  {key}: {value[:3]} ... ({len(value)} items)")
            elif isinstance(value, str) and len(value) > 100:
                print(f"  {key}: {value[:100]}...")
            else:
                print(f"  {key}: {value}")
    finally:
        loop.close()


def run_scheduler():
    """Run the scheduler for daily scraping."""
    config = get_config()
    scheduler = ScraperScheduler()

    # Handle graceful shutdown
    def signal_handler(signum, frame):
        print("\nShutting down...")
        scheduler.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    print("Starting Costco Taiwan Scraper Scheduler")
    print(f"Scheduled to run daily at {config.schedule_hour:02d}:{config.schedule_minute:02d}")
    print("Press Ctrl+C to stop\n")

    scheduler.start()

    # Keep the main thread alive
    try:
        while True:
            next_run = scheduler.get_next_run_time()
            if next_run:
                print(f"Next scheduled run: {next_run}")
            time.sleep(3600)  # Check every hour
    except KeyboardInterrupt:
        pass
    finally:
        scheduler.stop()


def main():
    """Main entry point."""
    args = parse_args()
    config = get_config()

    # Setup logging
    logger = setup_logger(level=config.log_level)

    print("=" * 50)
    print("  Costco Taiwan Web Scraper")
    print("=" * 50)
    print()

    if args.init_db:
        print("Initializing database...")
        init_database()
        print("Database initialized successfully!")
        return

    if args.test:
        run_test()
        return

    if args.test_url:
        run_test(args.test_url)
        return

    if args.run_once:
        run_once()
        return

    # Default: run scheduler
    run_scheduler()


if __name__ == "__main__":
    main()
