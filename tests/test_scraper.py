"""
Unit Tests for Multithreaded Hospital Scraper
Validates BeautifulSoup DOM parsing, RegEx integration, and concurrent ThreadPoolExecutor.
"""

import pytest
from backend.app.services.scraper import HospitalScraper, ScrapeTarget
from backend.config import config


def test_scraper_parse_mock_portal():
    scraper = HospitalScraper()
    mock_file = config.DATA_DIR / "mock_portals" / "apollo_hyd.html"
    assert mock_file.exists(), "apollo_hyd.html mock portal must exist"

    target = ScrapeTarget(1, "Apollo Hospitals Jubilee Hills", str(mock_file), is_local_file=True)
    result = scraper.scrape_single_target(target)

    assert result["status"] == "SUCCESS"
    assert result["data"]["available_icu_beds"] == 15
    assert result["data"]["available_general_beds"] == 92
    assert result["data"]["phone"] == "04023607777"
    assert result["data"]["email"] == "contact@apollohyderabad.com"


def test_scraper_error_handling():
    scraper = HospitalScraper()
    # Non-existent file/URL
    target = ScrapeTarget(999, "NonExistent Hospital", "http://127.0.0.1:54321/nonexistent", is_local_file=False)
    result = scraper.scrape_single_target(target)

    assert result["status"] == "FAILED"
    assert result["error"] is not None


def test_concurrent_scraping():
    scraper = HospitalScraper()
    results = scraper.run_concurrent_scraping()
    assert len(results) >= 3
    # At least one mock portal must succeed
    successes = [r for r in results if r["status"] == "SUCCESS"]
    assert len(successes) > 0
