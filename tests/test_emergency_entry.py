from bs4 import BeautifulSoup
import pytest


@pytest.mark.parametrize('route', ['/login', '/register', '/admin/login'])
def test_public_sign_in_exposes_gps_emergency_before_the_form(client, route):
    response = client.get(route)
    assert response.status_code == 200
    page = BeautifulSoup(response.text, 'html.parser')
    entry = page.select_one('main .auth-emergency-bar a')
    assert entry['href'] == '/emergency?locate=1'
    assert 'No sign-in needed' in page.text
    assert response.text.index('auth-emergency-bar') < response.text.index('auth-role-switch')


def test_home_emergency_and_location_open_same_direct_gps_flow(citizen_client):
    page = BeautifulSoup(citizen_client.get('/').text, 'html.parser')
    links = page.select('.home-emergency-bar a')
    assert len(links) == 2
    assert all(link['href'] == '/emergency?locate=1' for link in links)


def test_gps_entry_works_without_login_and_does_not_show_unrelated_district_results(client):
    response = client.get('/emergency?locate=1')
    assert response.status_code == 200
    page = BeautifulSoup(response.text, 'html.parser')
    assert page.select_one('#emergency-live-search')
    assert page.select_one('#emergencyLiveResults').has_attr('hidden')
    assert not page.select('.triage-card, #emergencyFilterForm, [data-availability-region]')
    assert 'Hyderabad' not in page.text
    assert 'Straight-line radius' in page.text
    assert 'This reviewed directory is incomplete' not in page.text
    assert 'Identity review first, then distance' not in page.text
    assert page.select_one('#emergencyCity')
    assert page.select_one('#emergencyLiveSearch')['type']=='button'
    assert 'Calculate driving routes below' not in page.text
    assert not page.select('.emergency-help')
    assert page.select_one('a[href="/emergency"]')  # explicit manual fallback
    assert page.select_one('script[src*="emergency-nearby.js"]')
    assert not page.select_one('script[src*="emergency-location.js"]')


def test_manual_district_search_remains_available_without_requesting_gps(client):
    page = BeautifulSoup(client.get('/emergency').text, 'html.parser')
    assert page.select_one('#emergencyFilterForm')
    assert not page.select_one('script[src*="emergency-nearby.js"]')
