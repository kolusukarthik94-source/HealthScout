"""Exercise combined directory navigation against the real filtering routes."""
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup


def test_specialty_navigation_preserves_other_filters_and_sort(client):
    page = BeautifulSoup(client.get('/routine', params={
        'q': 'Hospital', 'district': 'Hyderabad', 'sort_by': 'name',
        'only_icu': 'true',
    }).text, 'html.parser')
    heart = next(a for a in page.select('.specialty-icon-btn') if 'Cardiology' in a['href'])
    url = urlsplit(heart['href'])
    query = parse_qs(url.query)
    assert query == {'q': ['Hospital'], 'district': ['Hyderabad'],
                     'sort_by': ['name'], 'only_icu': ['true'], 'specialty': ['Cardiology']}
    filtered = BeautifulSoup(client.get(url.path + '?' + url.query).text, 'html.parser')
    cards = filtered.select('.hosp-card')
    assert cards
    for card in cards:
        assert 'Hyderabad' in card.get_text()
        assert 'Cardiology' in card.get_text()
    names = [card.select_one('h2').get_text(strip=True) for card in cards]
    assert names == sorted(names, key=str.lower)
    assert filtered.select_one('.search-refinements[open]')
    reset = filtered.select_one('#routineFilters a[href="/routine"]')
    reset_page = BeautifulSoup(client.get(reset['href']).text, 'html.parser')
    assert len(reset_page.select('.hosp-card')) > len(cards)
    assert reset_page.select_one('.search-refinements[open]') is None


def test_filter_links_encode_search_text_as_data(client):
    query = 'Heart & child <clinic> "quoted"'
    page = BeautifulSoup(client.get('/routine', params={'q': query}).text, 'html.parser')
    for link in page.select('.specialty-icon-btn'):
        assert parse_qs(urlsplit(link['href']).query)['q'] == [query]
        assert client.get(link['href']).status_code == 200
    assert page.select_one('#routineFilters input[name="q"]')['value'] == query


def test_doctor_filter_keeps_real_booking_data_and_native_fallback(client):
    page = BeautifulSoup(client.get('/hospitals/1').text, 'html.parser')
    rows = page.select('.doctor-row')
    assert len(rows) == 3
    for row in rows:
        assert row.select_one('[data-book-appointment]')['data-doctor-id']
        assert row['data-specialty']
        assert 'hidden' not in row.attrs
    assert page.select_one('#doctorSearch') is None
    assert page.select_one('.search-refinements') is None
    assert len(page.select('input[type=search]')) == 1
    assert all(row['id'].startswith('doctor-') for row in rows)


def test_one_search_surface_and_filters_share_the_same_form(citizen_client):
    for route in ['/', '/routine', '/hospitals/1', '/map']:
        page = BeautifulSoup(citizen_client.get(route).text, 'html.parser')
        assert len(page.select('form[role=search]')) == 1, route
        assert page.select_one('#doctorSearch') is None
    page = BeautifulSoup(citizen_client.get('/routine').text, 'html.parser')
    main = page.select_one('#healthscout-search').find_parent('form')
    assert main['id'] == 'routineFilters'
    assert {control['name'] for control in main.select('select')} == {'district', 'specialty', 'sort_by'}
    assert main.select_one('input[name=only_icu]')
    assert len(page.select('input[name=q]')) == 1


def test_private_booking_search_cannot_enter_public_suggestions(admin_client):
    page = BeautifulSoup(admin_client.get('/admin?hospital_id=1&tab=appointments').text, 'html.parser')
    assert len(page.select('form[role=search]')) == 1
    assert len(page.select('#appointmentSearch')) == 1
    assert not page.select('form[data-main-search]')
    assert page.select_one('#healthscout-search') is None
    assert page.select_one('#appointmentSearch').get('name') is None
