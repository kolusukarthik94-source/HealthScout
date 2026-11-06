"""
HealthScout Regular Expressions Utility Module
Fulfills syllabus requirement for advanced pattern matching & data cleaning.
Parses unstructured web scrape strings into normalized numerical and contact data.
"""

import re
from typing import Optional, Tuple, List


class RegExCleaner:
    """Specialized RegEx extractor and normalizer for healthcare listings."""

    # 1. Phone number patterns (Mobile & Landline)
    MOBILE_PATTERN = re.compile(
        r"(?<!\d)(?:(?:\+?91[\s.-]?)|0)?([6-9]\d{4}[\s.-]?\d{5})(?!\d)"
    )
    LANDLINE_PATTERN = re.compile(
        r"(?<!\d)(\(?0\d{2,4}\)?[\s.-]*\d{3,4}[\s.-]?\d{3,4})(?!\d)"
    )

    # 2. Bed count extraction patterns
    ICU_BED_PATTERN = re.compile(
        r"\b(?:ICU|Critical\s*Care)\b(?:\s+(?:beds?|units?|open|available|remaining))*\s*[:=]?\s*(\d+)(?!\d|[.,]\d)",
        re.IGNORECASE,
    )
    GENERAL_BED_PATTERN = re.compile(
        r"\b(?:General|Ward|Regular|In-patient)\b(?:\s+(?:wards?|department|beds?|open|available|remaining))*\s*[:=]?\s*(\d+)(?!\d|[.,]\d)",
        re.IGNORECASE,
    )

    # 3. Currency / Fee extraction pattern (e.g. "₹ 800", "Rs. 1,200", "500 INR", "Fee: 1000")
    FEE_PATTERN = re.compile(
        r"(?:(?:₹|Rs\.?|INR|Fee:)\s*)([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?![\d,.])"
        r"|(?<![\d,.])([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\s*(?:INR|Rs\.?|₹)(?!\w)",
        re.IGNORECASE,
    )

    # 4. Email extraction pattern
    EMAIL_PATTERN = re.compile(
        r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    )

    # 5. Rating extraction pattern (e.g. "4.7 / 5" or "Rating: 4.8")
    RATING_PATTERN = re.compile(
        r"(?:\b(?:Rating|Rated)\s*:?\s*([1-5](?:\.[0-9])?)(?![\d.])"
        r"|(?<![\d.])([1-5](?:\.[0-9])?)\s*(?:/\s*5\b|stars?\b))",
        re.IGNORECASE,
    )

    @classmethod
    def extract_phone(cls, text: str) -> Optional[str]:
        """Extract and standardize a contact phone number from raw text."""
        if not text:
            return None
        # Try mobile first (10-digit)
        mob = cls.MOBILE_PATTERN.search(text)
        if mob:
            return re.sub(r"\D", "", mob.group(1))
        # Fall back to landline
        land = cls.LANDLINE_PATTERN.search(text)
        if land:
            digits = re.sub(r"\D", "", land.group(1))
            if 10 <= len(digits) <= 11:
                return digits
        return None

    @classmethod
    def extract_bed_counts(cls, text: str) -> Tuple[Optional[int], Optional[int]]:
        """
        Extract (icu_beds, general_beds) from unstructured HTML string.
        Missing/unrecognized fields remain None; an explicit zero remains zero.
        These conservative patterns support the sample portals. Production
        portals need a source-specific parser and an observation-time contract.
        """
        if not text:
            return None, None

        def extract(pattern):
            for match in pattern.finditer(text):
                prefix = text[max(0, match.start() - 30):match.start()]
                if re.search(r"\b(?:total|occupied|capacity)\s*$", prefix, re.I):
                    continue
                suffix = text[match.end():match.end() + 40]
                if re.match(r"\s*(?:beds?\s+)?(?:total|occupied|capacity)\b", suffix, re.I):
                    continue
                return int(match.group(1))
            return None

        return extract(cls.ICU_BED_PATTERN), extract(cls.GENERAL_BED_PATTERN)

    @classmethod
    def extract_fee(cls, text: str) -> Optional[float]:
        """Extract consultation fee as a clean float from text."""
        if not text:
            return None
        match = cls.FEE_PATTERN.search(text)
        if match:
            val_str = match.group(1) or match.group(2)
            clean_str = val_str.replace(",", "")
            try:
                return float(clean_str)
            except ValueError:
                return None
        return None

    @classmethod
    def extract_email(cls, text: str) -> Optional[str]:
        """Extract email address from hospital text block."""
        if not text:
            return None
        match = cls.EMAIL_PATTERN.search(text)
        return match.group(0).lower() if match else None

    @classmethod
    def extract_rating(cls, text: str) -> Optional[float]:
        """Extract hospital star rating (between 1.0 and 5.0)."""
        if not text:
            return None
        match = cls.RATING_PATTERN.search(text)
        if match:
            try:
                val = float(match.group(1) or match.group(2))
                if 1.0 <= val <= 5.0:
                    return val
            except ValueError:
                return None
        return None
