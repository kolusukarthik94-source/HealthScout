"""Public aggregate reports; never include patient records or staff identities."""
from typing import Literal, Optional
from fastapi import APIRouter, HTTPException, Query, Response
from backend.app.services.live_reports import snapshot

report_router=APIRouter(prefix='/api/v1/reports',tags=['Live reports'])

@report_router.get('/snapshot')
def report_snapshot(district:str=Query('all',max_length=100),hospital_id:Optional[int]=Query(None,gt=0),ward:Literal['icu','general']='icu',include_demo:bool=False):
    try:return snapshot(district,hospital_id,ward,include_demo)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc

@report_router.get('/chart.png')
def report_chart(kind:Literal['beds','fees']='beds',district:str=Query('all',max_length=100),hospital_id:Optional[int]=Query(None,gt=0),ward:Literal['icu','general']='icu',include_demo:bool=False):
    from backend.app.services.visualizer import visualizer_engine
    try:
        data=snapshot(district,hospital_id,ward,include_demo)
        if data['selection_required']:raise HTTPException(422,'Select a hospital before downloading a chart.')
        chart=visualizer_engine.generate_current_report(data,kind)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    if chart is None:raise HTTPException(409,'No current data is available for this chart.')
    return Response(chart,media_type='image/png',headers={'Content-Disposition':f'attachment; filename=healthscout-{kind}.png'})
