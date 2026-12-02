"""
Unit Tests for RegExCleaner Utility
Validates extraction of phone numbers, ICU beds, general beds, consultation fees, and emails.
"""

import pytest
from backend.utils.regex_patterns import RegExCleaner


def test_extract_phone_numbers():
    # Indian mobile and landlines
    assert RegExCleaner.extract_phone("Call emergency at 040-23607777 now") == "04023607777"
    assert RegExCleaner.extract_phone("Contact us: +91 98765 43210 (Mobile)") == "9876543210"
    assert RegExCleaner.extract_phone("Helpline: 08645-280000") == "08645280000"
    assert RegExCleaner.extract_phone("No number listed here") is None
    assert RegExCleaner.extract_phone("") is None


def test_extract_bed_counts():
    text1 = "Current status: ICU: 15 beds available. General Ward: 80 beds."
    icu, gen = RegExCleaner.extract_bed_counts(text1)
    assert icu == 15
    assert gen == 80

    text2 = "Available ICU beds: 8. Total hospital capacity is 120."
    icu2, gen2 = RegExCleaner.extract_bed_counts(text2)
    assert icu2 == 8

    text3 = "No bed information on this page."
    icu3, gen3 = RegExCleaner.extract_bed_counts(text3)
    assert icu3 is None
    assert gen3 is None


def test_extract_fee():
    assert RegExCleaner.extract_fee("Consultation Fee: ₹ 1,000") == 1000.0
    assert RegExCleaner.extract_fee("OPD charges: Rs. 750 only") == 750.0
    assert RegExCleaner.extract_fee("Registration: 500 INR") == 500.0
    assert RegExCleaner.extract_fee("Free government checkup") is None


def test_extract_email():
    assert RegExCleaner.extract_email("Send reports to contact@apollohyderabad.com today") == "contact@apollohyderabad.com"
    assert RegExCleaner.extract_email("No email provided") is None


def test_extract_rating():
    assert RegExCleaner.extract_rating("Hospital Rating: 4.8 / 5 stars") == 4.8
    assert RegExCleaner.extract_rating("Rated 4.5 by visitors") == 4.5
    assert RegExCleaner.extract_rating("No rating yet") is None
