"""
HealthScout Multi-Threaded Web Scraper Service
Fulfills syllabus requirements for:
- Web Scraping (BeautifulSoup4, requests)
- Multithreading (concurrent.futures.ThreadPoolExecutor)
- Regular Expressions (RegExCleaner)
- File Handling & Exception Handling (error logging, database auditing, retry fallback)
- Object-Oriented Programming (HospitalScraper and ScrapeTarget classes)
"""

import time
import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from bs4 import BeautifulSoup

from backend.config import config
from backend.utils.logger import logger
from backend.utils.exceptions import ScrapingError
from backend.utils.regex_patterns import RegExCleaner
from backend.app.models.database import db


class ScrapeTarget:
    """Represents a target hospital endpoint (either local mock or live remote URL)."""

    def __init__(self, hospital_id: int, hospital_name: str, target_source: str, is_local_file: bool = False):
        self.hospital_id = hospital_id
        self.hospital_name = hospital_name
        self.target_source = target_source
        self.is_local_file = is_local_file


class HospitalScraper:
    """
    Demonstration scraper with explicit source labels and audited extraction.
    """

    def __init__(self, max_workers: Optional[int] = None, timeout: Optional[int] = None):
        self.max_workers = max_workers or config.SCRAPER_MAX_WORKERS
        self.timeout = timeout or config.SCRAPER_TIMEOUT_SECONDS
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": config.SCRAPER_USER_AGENT})

    def fetch_source_html(self, target: ScrapeTarget) -> str:
        """
        Fetch HTML from local file path or remote HTTP URL.
        Wrapped in comprehensive exception handling.
        """
        if self._is_local_target(target):
            if not config.DEMO_MODE:
                raise ScrapingError("Local sample portals are disabled outside demo mode.")
            path = Path(target.target_source)
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
            except Exception as e:
                logger.error("Failed to read local mock portal '%s': %s", path, e)
                raise ScrapingError(f"Local file read failure for {target.hospital_name}: {e}") from e

        # Remote HTTP fetch
        try:
            response = self.session.get(target.target_source, timeout=self.timeout)
            response.raise_for_status()
            return response.text
        except requests.exceptions.Timeout as e:
            logger.warning("Scraper timeout for %s (%s)", target.hospital_name, target.target_source)
            raise ScrapingError(f"Connection timeout for {target.hospital_name}") from e
        except requests.exceptions.RequestException as e:
            logger.warning("HTTP request failure for %s: %s", target.hospital_name, e)
            raise ScrapingError(f"HTTP request failed for {target.hospital_name}: {e}") from e

    @staticmethod
    def _is_local_target(target: ScrapeTarget) -> bool:
        return target.is_local_file or not target.target_source.startswith(("http://", "https://"))

    def parse_hospital_data(self, html_content: str) -> Dict[str, Any]:
        """
        Parse raw HTML using BeautifulSoup and apply RegEx patterns.
        Extracts bed counts, contact numbers, email, and doctor fees.
        """
        soup = BeautifulSoup(html_content, "html.parser")
        clean_text = soup.get_text(separator=" ", strip=True)

        # RegEx extractions
        icu_beds, general_beds = RegExCleaner.extract_bed_counts(clean_text)
        phone = RegExCleaner.extract_phone(clean_text)
        email = RegExCleaner.extract_email(clean_text)
        fee = RegExCleaner.extract_fee(clean_text)
        rating = RegExCleaner.extract_rating(clean_text)

        return {
            "available_icu_beds": icu_beds,
            "available_general_beds": general_beds,
            "phone": phone,
            "email": email,
            "consultation_fee": fee,
            "rating": rating,
        }

    def scrape_single_target(self, target: ScrapeTarget) -> Dict[str, Any]:
        """Scrape an individual hospital target with timing and audit logging."""
        start_time = time.time()
        status = "SUCCESS"
        error_msg = None
        extracted_data = {}

        try:
            if self._is_local_target(target) and not config.DEMO_MODE:
                raise ScrapingError("Local sample portals are disabled outside demo mode.")
            html = self.fetch_source_html(target)
            extracted_data = self.parse_hospital_data(html)

            # None is unknown; zero is a valid observation of a full ward.
            icu = extracted_data.get("available_icu_beds")
            gen = extracted_data.get("available_general_beds")
            if icu is None and gen is None:
                raise ScrapingError("No recognizable bed availability fields were found.")
            updated = db.update_bed_counts(
                hospital_id=target.hospital_id,
                available_icu=icu,
                available_general=gen,
                data_source="demo" if self._is_local_target(target) else "scrape",
            )
            if not updated:
                raise ScrapingError("The target hospital has no bed record to update.")
            if icu is None or gen is None:
                status = "PARTIAL"

        except Exception as e:
            status = "FAILED"
            error_msg = str(e)
            logger.error("Scraping task failed for '%s': %s", target.hospital_name, e)

        duration_ms = int((time.time() - start_time) * 1000)

        # Persist audit log into database (demonstrating ACID SQL auditing)
        db.log_scrape_action(
            hospital_name=target.hospital_name,
            url=str(target.target_source),
            status=status,
            beds_extracted=extracted_data.get("available_icu_beds") or 0,
            duration_ms=duration_ms,
            error_message=error_msg,
        )

        return {
            "hospital_id": target.hospital_id,
            "hospital_name": target.hospital_name,
            "status": status,
            "duration_ms": duration_ms,
            "data": extracted_data,
            "error": error_msg,
        }

    def run_concurrent_scraping(self, targets: Optional[List[ScrapeTarget]] = None) -> List[Dict[str, Any]]:
        """
        Multithreaded orchestrator using ThreadPoolExecutor.
        Executes concurrent requests simultaneously across worker threads.
        """
        if targets is None:
            if not config.DEMO_MODE:
                raise ScrapingError("No production scraping targets are configured. Sample portals are disabled.")
            # Default target registry using local mock portals for offline/viva guarantees
            mock_dir = config.DATA_DIR / "mock_portals"
            portals = {"APOLLO-JH": "apollo_hyd.html", "CARE-BH": "care_vijayawada.html",
                       "AIIMS-MG": "aiims_guntur.html"}
            with db.get_connection() as conn:
                rows = conn.execute("""SELECT h.id,h.name,h.code FROM hospitals h
                    JOIN bed_status b ON b.hospital_id=h.id
                    WHERE b.data_source='demo' AND h.code IN (?,?,?)""", tuple(portals)).fetchall()
            targets = [ScrapeTarget(row["id"], row["name"], str(mock_dir / portals[row["code"]]),
                                   is_local_file=True) for row in rows]
            if not targets:
                raise ScrapingError("No matching demo hospitals are available for the sample portals.")

        logger.info("Initiating concurrent scraping across %d targets with %d worker threads...", len(targets), self.max_workers)
        results: List[Dict[str, Any]] = []

        with ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="HealthScoutScraper") as executor:
            future_to_target = {executor.submit(self.scrape_single_target, target): target for target in targets}
            for future in as_completed(future_to_target):
                target = future_to_target[future]
                try:
                    res = future.result()
                    results.append(res)
                except Exception as exc:
                    logger.error("Worker thread raised unhandled exception for target '%s': %s", target.hospital_name, exc)
                    results.append({
                        "hospital_id": target.hospital_id,
                        "hospital_name": target.hospital_name,
                        "status": "EXCEPTION",
                        "duration_ms": 0,
                        "data": {},
                        "error": str(exc),
                    })

        logger.info("Concurrent scraping completed: %d/%d successful.", sum(1 for r in results if r["status"] == "SUCCESS"), len(results))
        return results


# Global singleton scraper instance
scraper_service = HospitalScraper()
