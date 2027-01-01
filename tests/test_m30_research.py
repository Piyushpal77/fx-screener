import sqlite3
import pandas as pd
import numpy as np
from fx_screener2.m30_forward import setup,capture,settle,report,H,FX
from fx_screener2.m30_models import model,profiles

def test_models():
    c=sqlite3.connect(':memory:')
    c.execute('create table bars(pair,t,o,h,l,c)')
    end=pd.Timestamp('2027-01-05 12:00Z')
    idx=pd.date_range(end=end,periods=521,freq='30min')[:-1]
    data=pd.DataFrame({'Open':1.,'High':1.1,'Low':.9,'Close':1.},index=idx)
    data.iloc[-4:]=[1.3,1.4,1.2,1.3]
    data.iloc[-2:]=[1.,1.1,.9,1.]
    assert model(data,4)['signals'][2]==-1
    assert model(data,2)['signals'][2]==0
    c.executemany('insert into bars values(?,?,?,?,?,?)',[(FX[0],int(t.timestamp()),*v) for t,v in data.iterrows()])
    models=profiles(c,end)[FX[0]]
    assert models['A'] and len(models['4']['visual']['candles'])==244
    assert models['2']['visual']['counts']==model(data,2)['visual']['counts']
    assert profiles(c,end+pd.Timedelta(minutes=30))[FX[0]]['4']['stale']

def test_matched():
    c=sqlite3.connect(':memory:')
    setup(c)
    t=pd.Timestamp('2027-01-04 00:00Z')
    m={p:{k:dict(stale=False,signals=[1,-1,1,-1,0]) for k in ('A','2','4')} for p in FX}
    for i in [0,0,4,6,12,24,48,72,96,168,192,216,240,264,336]:
        now=t+pd.Timedelta(hours=i)
        capture(c,now,now,m if not i else {},dict.fromkeys(FX,1.01 if i else 1.),{})
    settle(c)
    settle(c)
    assert c.execute('select count(*) from outcomes').fetchone()[0]==len(FX)*len(H)
    s=report(c)
    assert len(s)==400
    assert set(s[s.model=='E1'].net_bp.dropna().round())=={98}
    assert set(s[s.model=='E2'].net_bp.dropna().round())=={-102}
