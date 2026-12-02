"""Local samples must never overwrite a registered hospital's census."""
import pytest

from backend.app.models.database import db
from backend.app.services.scraper import HospitalScraper, ScrapeTarget
from backend.config import config
from backend.utils.exceptions import ScrapingError


def test_default_scraper_resolves_demo_codes_instead_of_numeric_ids():
    with db.get_connection() as conn:
        conn.execute("UPDATE hospitals SET code='SYN-REGISTERED',name='Synthetic Registered Clinic' WHERE id=1")
        conn.execute("UPDATE bed_status SET data_source='staff',available_icu_beds=1,available_general_beds=2 WHERE hospital_id=1")
        demo_id = conn.execute("""INSERT INTO hospitals
            (name,code,address,district,state,latitude,longitude,phone,emergency_phone,is_verified)
            SELECT 'Synthetic Apollo Demo','APOLLO-JH',address,district,state,latitude,longitude,phone,emergency_phone,0
            FROM hospitals WHERE id=1""").lastrowid
        conn.execute("""INSERT INTO bed_status
            (hospital_id,total_icu_beds,total_general_beds,data_source)
            VALUES (?,45,350,'demo')""", (demo_id,))

    results = HospitalScraper().run_concurrent_scraping()
    assert {result['hospital_id'] for result in results} == {demo_id, 2, 6}
    assert all(result['status'] == 'SUCCESS' for result in results)
    with db.get_connection() as conn:
        staff = conn.execute('SELECT data_source,available_icu_beds,available_general_beds FROM bed_status WHERE hospital_id=1').fetchone()
        demo = conn.execute('SELECT available_icu_beds,available_general_beds FROM bed_status WHERE hospital_id=?', (demo_id,)).fetchone()
    assert tuple(staff) == ('staff', 1, 2)
    assert tuple(demo) == (15, 92)


def test_custom_sample_target_cannot_replace_staff_report():
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET data_source='staff',available_icu_beds=1,available_general_beds=2 WHERE hospital_id=1")
    target = ScrapeTarget(1, 'Synthetic Staff Clinic', str(config.DATA_DIR / 'mock_portals/apollo_hyd.html'), True)
    result = HospitalScraper().scrape_single_target(target)
    assert result['status'] == 'FAILED'
    assert 'existing demo hospital records' in result['error']
    with db.get_connection() as conn:
        row = conn.execute('SELECT data_source,available_icu_beds,available_general_beds FROM bed_status WHERE hospital_id=1').fetchone()
    assert tuple(row) == ('staff', 1, 2)


def test_default_scraper_reports_missing_sample_records():
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET data_source='staff'")
    with pytest.raises(ScrapingError, match='No matching demo hospitals'):
        HospitalScraper().run_concurrent_scraping()
