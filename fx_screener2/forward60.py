"""Independent hourly quote ledger. Entry cohorts every four UTC hours."""
import json, sqlite3, urllib.request, math
from datetime import timedelta
from pathlib import Path
import pandas as pd
from .config import AppConfig
from .data import get_provider
from .engine.auction import auction
from .engine.profile_forward import qualifies
from .engine.scorer import analyze_universe
from .auction_report import forward
from .universe import ALL_PAIRS
OUT=Path('FX Screener2')
FX=[p for p in ALL_PAIRS if '/' in p and not p.startswith(('XAU','XAG','BRENT','COPPER'))]
H=['4h','6h','12h','24h','1s','3s','5s','10s']
def session(t):
    ny=t.tz_convert('America/New_York')
    return (ny.date()+timedelta(days=int(ny.hour>=17)))
def api(name):
    with urllib.request.urlopen('http://127.0.0.1:8060/api/'+name,timeout=12) as f:
        return json.load(f)
def snapshot(now,enter):
    cfg=AppConfig.load()
    assert cfg.provider.active.lower()=='yfinance'
    try:
        a=api('screener') if enter else {}
        q=api('quotes')
        if q['feed_stale'] or 'synthetic' in str((q['source'],a.get('source'))).lower() or (enter and not a.get('auction')):
            raise ValueError('unavailable')
        prices={k:v['price'] for k,v in q['quotes'].items() if k in FX and v['recent']}
        signals={}
        for p in a.get('pairs',[]):
            k=p['pair']
            mp=a['auction'].get(k)
            if mp and not mp['stale'] and pd.Timestamp(mp['asof'])==now:
                signals[k]=[(1 if p['composite_score']>0 else -1) if qualifies(p['signal']) else 0,*mp['signals']]
        if len(prices)>=25 and (not enter or len(signals.keys() & prices.keys())>=25):
            return 'terminal',prices,signals
    except (OSError,ValueError,KeyError,TimeoutError):
        pass
    provider=get_provider(cfg)
    signals={}
    if enter:
        data=provider.fetch_universe()
        if len(set(data)&set(FX))>=25:
            for p in analyze_universe(data,cfg).pairs:
                k=p.spec.pair
                if k not in FX: continue
                h=data[k]['H1']
                h=h[h.index<now]
                if h.empty or h.index[-1]!=now-pd.Timedelta(hours=1) or not h.index.is_unique or not h.index.is_monotonic_increasing:continue
                mp=auction(h)
                if mp:
                    signals[k]=[(1 if p.composite_score>0 else -1) if qualifies(p.signal) else 0,*mp['signals']]
    return 'provider',provider.fetch_live_spot_quotes(FX),signals

def setup(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS checks(at TEXT, status TEXT);
    CREATE TABLE IF NOT EXISTS ticks(t INTEGER,pair TEXT,price REAL,source TEXT,observed TEXT,PRIMARY KEY(t,pair));
    CREATE TABLE IF NOT EXISTS entries(t INTEGER,day TEXT,pair TEXT,sides TEXT,PRIMARY KEY(t,pair));
    CREATE TABLE IF NOT EXISTS exits(t INTEGER,pair TEXT,h TEXT,end INTEGER,gross REAL,PRIMARY KEY(t,pair,h));
    """)
def settle(c):
    ticks=dict()
    for t,k,p in c.execute('select t,pair,price from ticks'):
        ticks[t,k]=p
    days=sorted({session(pd.Timestamp(t,unit='h',tz='UTC')) for t in {i for i,k in ticks}})
    for t,d in c.execute('select distinct t,day from entries'):
        start=pd.Timestamp(t,unit='h',tz='UTC')
        for label in H:
            n=int(label[:-1])
            if label.endswith('h'):
                end=start
                while n:
                    end+=pd.Timedelta(hours=1)
                    if session(end).weekday()<5:n-=1
            else:
                idx=days.index(session(start))+n
                if idx>=len(days):continue
                end=start+pd.Timedelta(days=(days[idx]-session(start)).days)
                if session(end)!=days[idx]:continue
            j=int(end.timestamp()//3600)
            if j<=t:continue
            c.execute("""insert or ignore into exits
                select e.t,e.pair,?,b.t,(b.price/a.price-1)*10000
                from entries e join ticks a on e.t=a.t and e.pair=a.pair
                join ticks b on b.t=? and b.pair=e.pair where e.t=?""",(label,j,t))
def record(c,now,src,prices,signals,observed):
    t=int(now.timestamp()//3600)
    prices={k:p for k,p in prices.items() if k in FX and math.isfinite(p) and p>0}
    if len(prices)<25:return 'Insufficient fresh rates '+str(len(prices))
    day=session(now).isoformat()
    n=c.execute('select count(distinct day) from entries').fetchone()[0]
    eligible=n<60 or c.execute('select 1 from entries where day=?',(day,)).fetchone()
    keys=prices.keys() & signals.keys()
    for k,p in prices.items():
        added=c.execute('insert or ignore into ticks values(?,?,?,?,?)',(t,k,p,src,observed)).rowcount
        if added and eligible and len(keys)>=25 and k in keys and now.hour%4==0:
            c.execute('insert or ignore into entries values(?,?,?,?)',(t,day,k,json.dumps(signals[k])))
    settle(c)
    return f'{src} quotes={len(prices)} aligned={len(keys)} missing={sorted(set(FX)-(keys if now.hour%4==0 and eligible else prices.keys()))}'
def main():
    now=pd.Timestamp.now(tz='UTC').floor('h')
    with sqlite3.connect(OUT/'forward60.sqlite3') as c:
        setup(c)
        n=c.execute('select count(distinct day) from entries').fetchone()[0]
        last=c.execute('select max(day) from entries').fetchone()[0]
        if n>=60 and (session(now)-pd.Timestamp(last).date()).days>20:return
        if session(now).weekday()>=5: return
        enter=now.hour%4==0 and (n<60 or last==session(now).isoformat())
        try:
            src,prices,signals=snapshot(now,enter)
            observed=pd.Timestamp.now(tz='UTC')
            if observed-now>pd.Timedelta(minutes=12):
                status='Outside hourly entry window; no backfill'
            else:
                status=record(c,now,src,prices,signals,observed.isoformat())
        except Exception as exc:
            c.rollback()
            status='ERROR '+repr(exc)
        c.execute('insert into checks values(?,?)',(pd.Timestamp.now(tz='UTC').isoformat(),status))
        print(status)
        c.commit()
        forward(c)
    if status.startswith('ERROR'): raise RuntimeError(status)
if __name__=='__main__':main()
