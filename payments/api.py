"""Read-only synthetic payment reporting API. No payment initiation endpoint."""
from functools import lru_cache
from typing import Optional, Literal
from fastapi import FastAPI, Query
from .pipeline import canonical,validate

app=FastAPI(title='Payments Processing & Intelligence',version='1.0.0',description='Read-only synthetic FinTech reporting; not a payment gateway.')
@lru_cache(maxsize=1)
def snapshot():
    data=canonical();validate(data);return data
@app.get('/health')
def health():return {'status':'ok','mode':'synthetic demo'}
@app.get('/v1/summary')
def summary():
    d=snapshot();return {'meta':d['meta'],'baseline':d['baseline']}
@app.get('/v1/payments')
def payments(merchant:Optional[str]=None,month:Optional[str]=Query(None,pattern=r'^2026-0[1-3]$'),state:Optional[Literal['DECLINED','VOIDED','CAPTURED','SETTLED']]=None,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=200)):
    r=[x for x in snapshot()['payments'] if (not merchant or x['merchant']==merchant) and (not month or x['day'].startswith(month)) and (not state or x['state']==state)]
    return {'total':len(r),'items':r[offset:offset+limit]}
@app.get('/v1/reconciliation')
def reconciliation(exceptions_only:bool=True,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=200)):
    r=[x for x in snapshot()['reconciliation'] if not exceptions_only or x['control']!='MATCHED'];return {'total':len(r),'items':r[offset:offset+limit]}
@app.get('/v1/ledger')
def ledger():return {'accounts':snapshot()['ledger'],'event_counts':snapshot()['event_counts']}
