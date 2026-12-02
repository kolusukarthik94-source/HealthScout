import pytest
import requests
from fastapi import HTTPException
from backend.app.services import road_routing as routing

@pytest.fixture(autouse=True)
def reset_limit(monkeypatch):
    monkeypatch.setattr(routing, '_last_request', float('-inf'))


def test_route_units_privacy_and_rate_limit(monkeypatch):
    calls=[]
    class Reply:
        status_code=200
        def json(self):
            return {'code':'Ok','routes':[{'distance':8800,'duration':721}], 'waypoints':[{'distance':1},{'distance':200}]}
    monkeypatch.setattr(routing.requests,'get',lambda url,**kwargs: calls.append((url,kwargs)) or Reply())
    result=routing.driving_route(16.5,80.6,16.44,80.58)
    assert result['distance_km']==8.8 and result['duration_minutes']==13
    assert result['live_traffic'] is False and result['snap_distance_m']==200
    assert '80.600000,16.500000;80.580000,16.440000' in calls[0][0]
    assert calls[0][1]['allow_redirects'] is False
    with pytest.raises(HTTPException) as error: routing.driving_route(16.5,80.6,16.44,80.58)
    assert error.value.status_code==429 and len(calls)==1

@pytest.mark.parametrize('body',[
    {'code':'NoRoute'}, {'code':'Ok','routes':[]},
    {'code':'Ok','routes':[{'distance':float('nan'),'duration':30}], 'waypoints':[{'distance':0},{'distance':0}]},
    {'code':'Ok','routes':[{'distance':100,'duration':-30}], 'waypoints':[{'distance':0},{'distance':0}]},
    {'code':'Ok','routes':[{'distance':100,'duration':30}], 'waypoints':[]}])
def test_bad_provider_has_no_fabricated_estimate(monkeypatch,body):
    class Reply:
        status_code=200
        def json(self): return body
    monkeypatch.setattr(routing.requests,'get',lambda *args,**kwargs:Reply())
    with pytest.raises(HTTPException) as error: routing.driving_route(16.5,80.6,16.44,80.58)
    assert error.value.status_code==503

def test_timeout_does_not_leak_provider_url(monkeypatch):
    def fail(*args,**kwargs): raise requests.Timeout('private-coordinate-url')
    monkeypatch.setattr(routing.requests,'get',fail)
    with pytest.raises(HTTPException) as error: routing.driving_route(16.5,80.6,16.44,80.58)
    assert 'private-coordinate-url' not in error.value.detail

def test_post_validation_and_no_cache(client,monkeypatch):
    calls=[]
    monkeypatch.setattr(routing,'driving_route',lambda **kwargs:calls.append(kwargs) or {'distance_km':8.8,'duration_minutes':13})
    payload=dict(latitude=16.5,longitude=80.6,destination_latitude=16.44,destination_longitude=80.58)
    response=client.post('/api/v1/india/driving-route',json=payload)
    assert response.status_code==200 and response.headers['cache-control']=='no-store'
    assert calls==[payload]
    payload['latitude']=91
    assert client.post('/api/v1/india/driving-route',json=payload).status_code==422
    assert len(calls)==1
