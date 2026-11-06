"""Search only public directory data and preserve existing filters and live regions."""
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import pytest
from bs4 import BeautifulSoup
from backend.app.models.database import db
from backend.app.services.india_discovery import DiscoveryError


@pytest.mark.parametrize('field',['name','code','address','district','state'])
def test_search_public_hospital_fields(field):
    target=db.get_hospital_by_id(1)
    query=getattr(target,field).swapcase()
    assert target.id in [h.id for h in db.get_all_hospitals(search_query=query)]


@pytest.mark.parametrize('field',['name','specialty'])
def test_search_doctor_fields(field):
    target=db.get_hospital_by_id(1)
    query=getattr(target.doctors[0],field)
    assert target.id in [h.id for h in db.get_all_hospitals(search_query=query)]


def test_words_match_across_fields_in_either_order():
    target=db.get_hospital_by_id(1)
    query=f'{target.doctors[0].specialty} {target.district}'
    forward={h.id for h in db.get_all_hospitals(search_query=query)}
    reverse={h.id for h in db.get_all_hospitals(search_query='  '+ '   '.join(reversed(query.split()))+' ')}
    assert target.id in forward and forward==reverse


def test_like_wildcards_are_literal_and_injection_cannot_expand_results(client):
    with db.get_connection() as conn:
        conn.execute("UPDATE hospitals SET name=? WHERE id=1",("Test 100%_Centre\\South O'Brien",))
    for term in ('%', '_', '\\', "O'Brien"):
        assert [h.id for h in db.get_all_hospitals(search_query=term)]==[1]
    assert db.get_all_hospitals(search_query="' OR 1=1 --")==[]
    response=client.get('/routine',params={'q':'<script>alert(1)</script>'})
    assert response.status_code==200
    soup=BeautifulSoup(response.text,'html.parser')
    assert soup.select_one('#healthscout-search')['value']=='<script>alert(1)</script>'
    assert not any('alert(1)' in script.text for script in soup.select('script'))


def test_search_respects_district_specialty_and_bed_filters(client):
    db.update_bed_counts(1,0,0)
    response=client.get('/api/v1/hospitals',params={'q':'Apollo Hyderabad','only_icu':'true'})
    assert response.status_code==200 and response.json()==[]
    assert client.get('/api/v1/hospitals',params={'q':'Apollo','district':'Guntur'}).json()==[]
    assert client.get('/api/v1/hospitals',params={'q':'Apollo','specialty':'Not a specialty'}).json()==[]
    assert [h['id'] for h in client.get('/api/v1/hospitals',params={'q':'Apollo Hyderabad'}).json()]==[1]


def test_search_bar_exists_on_public_pages(client,citizen_client):
    for session,path in [(citizen_client,'/'),(client,'/routine')]:
        response=session.get(path)
        assert response.status_code==200
        soup=BeautifulSoup(response.text,'html.parser')
        form=soup.select_one('form[role=search]')
        assert form['method']=='get' and form['action']=='/routine'
        assert form.select_one('input[name=q]')['maxlength']=='100'
        assert form.select_one('button[type=submit]').text.strip()=='Search'
        # Polling must never replace the search field or an unfinished query.
        assert not form.find_parent(attrs={'data-availability-region':True})


def test_search_normalizes_whitespace_and_preserves_query(client):
    response=client.get('/routine',params={'q':'  Apollo   Hyderabad  '})
    soup=BeautifulSoup(response.text,'html.parser')
    assert soup.select_one('#healthscout-search')['value']=='Apollo Hyderabad'
    assert len(soup.select('.hosp-card'))==1
    assert soup.select_one('[data-availability-region=directory]')
    assert client.get('/routine',params={'q':'   '}).status_code==200


def test_city_match_opens_map_with_prefilled_validated_search(client,monkeypatch):
    import backend.main as pages
    monkeypatch.setattr(pages.india_discovery,'search_places',lambda query:[{
        'name':'Chennai','state':'Tamil Nadu','district':'Chennai','id':1}])
    response=client.get('/routine',params={'q':'Chennai'})
    soup=BeautifulSoup(response.text,'html.parser')
    link=soup.select_one('.site-city-links a')
    assert parse_qs(urlsplit(link['href']).query)=={'city':['Chennai'],'state':['Tamil Nadu']}
    assert 'do not confirm bed availability' in soup.select_one('.site-city-matches').text
    map_page=BeautifulSoup(client.get(link['href']).text,'html.parser')
    assert map_page.select_one('#india-city')['value']=='Chennai'
    assert map_page.select_one('#india-state option[selected]').text=='Tamil Nadu'
    assert map_page.select_one('#india-search')['data-autosearch']=='true'


def test_broken_city_catalogue_does_not_break_directory_search(client,monkeypatch):
    import backend.main as pages
    def unavailable(*args,**kwargs):raise DiscoveryError('Unavailable',503)
    monkeypatch.setattr(pages.india_discovery,'search_places',unavailable)
    response=client.get('/routine',params={'q':'Apollo'})
    soup=BeautifulSoup(response.text,'html.parser')
    assert response.status_code==200 and len(soup.select('.hosp-card'))==1
    assert 'city suggestions are unavailable' in response.text


def test_private_account_details_do_not_match_public_search(client):
    with db.get_connection() as conn:
        conn.execute("UPDATE users SET full_name='Private Patient Search Marker' WHERE username='patient1'")
    response=client.get('/api/v1/hospitals',params={'q':'Private Patient Search Marker'})
    assert response.status_code==200 and response.json()==[]
    assert client.get('/admin/registrations',follow_redirects=False).status_code==303


@pytest.mark.parametrize('path,params',[
    ('/routine',{'q':'x'*101}),('/api/v1/hospitals',{'q':'x'*101}),
    ('/map',{'city':'x'*101}),('/map',{'city':'a'}),('/map',{'city':'Chennai','state':'invalid'})
])
def test_bounded_query_and_map_parameters(client,path,params):
    assert client.get(path,params=params).status_code==422
