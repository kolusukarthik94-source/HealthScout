from backend.main import booking_requested_date

def test_booking_request_date_uses_india_timezone():
    assert booking_requested_date('2026-10-28 19:32:00') == '29 Oct 2026'
    assert booking_requested_date('2026-10-29T01:02:00+05:30') == '29 Oct 2026'
    assert booking_requested_date('2026-10-28 10:00:00') == '28 Oct 2026'
    assert booking_requested_date(None) == 'Date unavailable'
