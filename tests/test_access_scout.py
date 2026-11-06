"""Onboarding error recovery and assistant privacy/route integration."""
from bs4 import BeautifulSoup


def test_staff_application_error_preserves_correct_form(citizen_client):
    response=citizen_client.post('/hospital-registration',data={
        'kind':'staff','hospital_id':'2','contact_role':'Test Reception','contact_phone':'invalid'})
    assert response.status_code==400
    page=BeautifulSoup(response.text,'html.parser')
    assert page.select_one('a[href="/staff-verification"]')
    assert 'invalid' in response.text or 'phone' in response.text.lower()
    assert citizen_client.get('/admin').status_code==403


def test_scout_does_not_embed_patient_context(citizen_client):
    page=BeautifulSoup(citizen_client.get('/my-bookings').text,'html.parser')
    guide=page.select_one('#scout-dialog')
    assert guide and guide.select_one('#scout-conversation').get_text(strip=True)==''
    assert guide.select_one('#scout-question').get('value') is None
    assert not guide.select('[data-user],[data-patient],[data-email],[data-phone]')
    assert page.select_one('#scout-launcher').has_attr('hidden')  # Shown only after JS initializes.
    assert 'speech provider' in guide.get_text()
    assert guide.select_one('#scout-voice-consent').has_attr('hidden')
    assert guide.select_one('#scout-question')['spellcheck']=='false'
    assert not guide.select('form[role="search"]')


def test_scout_present_on_public_and_staff_entry_pages(client):
    for path in ['/login','/admin/login','/hospital-registration','/map','/emergency','/analytics']:
        response=client.get(path)
        assert response.status_code==200
        page=BeautifulSoup(response.text,'html.parser')
        assert len(page.select('#scout-dialog'))==1
        if path=='/hospital-registration':
            assert not page.select('form[role=search]')
        assert page.select_one('script[src^="/static/js/scout-speech.js"]')
