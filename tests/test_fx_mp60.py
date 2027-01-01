import sqlite3
import pandas as pd
from fx_screener2 import forward60 as f
from fx_screener2 import auction_report as report

def ledger():
    c=sqlite3.connect(':memory:')
    f.setup(c)
    return c

def test_stop_and_settlement(tmp_path,monkeypatch):
    c=ledger()
    monkeypatch.setattr(report,'OUT',tmp_path)
    report.forward(c)
    prices=dict.fromkeys(f.FX,1.)
    signals=dict.fromkeys(f.FX,[1,-1,1,-1,1,-1])
    dates=pd.bdate_range('2027-01-08',periods=71,tz='UTC')+pd.Timedelta(hours=12)
    first=dates[0]
    def put(t,p=prices,s=signals):
        f.record(c,t,'fixture',p,s,t.isoformat())
    put(first,{},signals)
    assert not c.execute('select count(*) from entries').fetchone()[0]
    put(first)
    put(first,dict.fromkeys(f.FX,2.))
    for hrs in [4,6,12,24]:
        t=first+pd.Timedelta(hours=hrs)
        while f.session(t).weekday()>=5:t+=pd.Timedelta(hours=1)
        if hrs==12:t=first+pd.Timedelta(hours=60)
        put(t,dict.fromkeys(f.FX,1.01),{})
    for d in dates[1:]:put(d,dict.fromkeys(f.FX,1.01))
    assert c.execute('select count(distinct day) from entries').fetchone()[0]==60
    assert c.execute('select count(*) from entries').fetchone()[0]==60*len(prices)
    assert c.execute('select count(*) from exits where t=?',(int(first.timestamp()/3600),)).fetchone()[0]==8*len(prices)
    report.forward(c)
    df=pd.read_csv(tmp_path/'forward60_results.csv')
    assert len(df)==96
    assert df.loc[(df.model=='E0')&(df.side=='long')&(df.horizon=='4h'),'net_bp'].round().item()==98
    assert df.loc[(df.model=='E1')&(df.side=='short')&(df.horizon=='4h'),'net_bp'].round().item()==-102
