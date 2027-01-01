import sqlite3
import pandas as pd
from fx_screener2 import forward60 as f, fx_recovery as r

def test_retry(monkeypatch):
    now=pd.Timestamp('2027-01-04 12:05Z')
    def history(symbol):
        age=1 if symbol=='JPY=X' else 6
        return pd.Series([141.,999.], index=[now-pd.Timedelta(minutes=age),now])
    monkeypatch.setattr(r,'history',history)
    assert r.lookup(('USD/JPY',{0:now}))[1][0][:2]==(141.,'JPY=X')
    assert not r.lookup(('EUR/USD',{0:now}))[1]

def test_partial_terminal(monkeypatch):
    pair=f.FX[0]
    monkeypatch.setattr(f,'api',lambda _:dict(feed_stale=False,source='real',quotes={k:dict(price=2.,recent=k!=pair) for k in f.FX}))
    class Provider:
        def fetch_live_spot_quotes(self,keys):
            assert keys==[pair]
            return {}
    monkeypatch.setattr(f,'get_provider',lambda cfg:Provider())
    monkeypatch.setattr(r,'history',lambda symbol:pd.Series([1.1],index=[pd.Timestamp.now(tz='UTC').floor('min')-pd.Timedelta(minutes=1)]))
    notes={}
    _,prices,_=f.snapshot(pd.Timestamp.now(tz='UTC'),False,notes)
    assert len(prices)==len(f.FX) and prices[pair]==1.1
    assert notes[pair].startswith('recovered') and notes[f.FX[1]]=='terminal'

def test_settle_exact_window(monkeypatch):
    c=sqlite3.connect(':memory:')
    f.setup(c)
    t=pd.Timestamp('2027-01-04 12:00Z')
    f.record(c,t,'test',dict.fromkeys(f.FX,1.),dict.fromkeys(f.FX,[1]*6),t.isoformat())
    before=[c.execute('select * from '+table).fetchall() for table in ('ticks','entries')]
    target=t+pd.Timedelta(hours=4,minutes=5)
    monkeypatch.setattr(r,'history',lambda symbol:pd.Series([1.01,2.],index=[target-pd.Timedelta(minutes=1),target]))
    assert f.settle(c,target)==len(f.FX)
    assert f.settle(c,target)==0
    assert c.execute('select distinct h,round(gross) from exits').fetchall()==[('4h',100.)]
    assert before==[c.execute('select * from '+table).fetchall() for table in ('ticks','entries')]
    assert f.settle(c,target+pd.Timedelta(hours=2))==0
    assert c.execute("select count(*) from fx_diagnostics where event='exit_missing'").fetchone()[0]==len(f.FX)
