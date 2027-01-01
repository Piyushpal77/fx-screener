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
from .fx_recovery import fetch, valid, recover_exits
OUT=Path('FX Screener2')
FX=[p for p in ALL_PAIRS if '/' in p and not p.startswith(('XAU','XAG','BRENT','COPPER'))]
H=['4h','6h','12h','24h','1s','3s','5s','10s']
def session(t):
    ny=t.tz_convert('America/New_York')
    return (ny.date()+timedelta(days=int(ny.hour>=17)))
def api(name):
    with urllib.request.urlopen('http://127.0.0.1:8060/api/'+name,timeout=12) as f:
        return json.load(f)
def snapshot(now,enter,notes=None):
    notes={} if notes is None else notes
    prices,signals,terminal_ta={},{},{}
    cfg=AppConfig.load()
    assert cfg.provider.active.lower()=='yfinance'
    try:
        a=api('screener') if enter else {}
        q=api('quotes')
        if q['feed_stale'] or 'synthetic' in str((q['source'],a.get('source'))).lower() or (enter and not a.get('auction')):
            raise ValueError('unavailable')
        prices={k:v['price'] for k,v in q['quotes'].items() if k in FX and v['recent'] and valid(v.get('price'))}
        signals={}
        for p in a.get('pairs',[]):
            k=p['pair']
            terminal_ta[k]=(1 if p['composite_score']>0 else -1) if qualifies(p['signal']) else 0
            mp=a['auction'].get(k)
            if mp and not mp['stale'] and pd.Timestamp(mp['asof'])==now:
                signals[k]=[(1 if p['composite_score']>0 else -1) if qualifies(p['signal']) else 0,*mp['signals']]
    except (OSError,ValueError,KeyError,TimeoutError,TypeError):
        prices,signals,terminal_ta={},{},{}
    for k in prices:notes[k]='terminal'
    provider=get_provider(cfg)
    if enter and len(signals)<len(FX):
        try:
            data=provider.fetch_universe()
        except Exception as exc:
            data={}
            for k in set(FX)-signals.keys():notes[k+' issue']=type(exc).__name__
        def problem(frames):
            if not frames or 'H1' not in frames:return 'missing H1'
            h=frames['H1']
            h=h[h.index<now]
            if h.empty or h.index[-1]!=now-pd.Timedelta(hours=1):return 'stale H1'
            if not h.index.is_unique or not h.index.is_monotonic_increasing:return 'invalid timestamps'
            if len(h)<242:return 'insufficient history'
            if not auction(h):return 'invalid OHLC or profile'
        retry=[k for k in FX if k not in signals and problem(data.get(k))]
        if retry:
            try:
                for k,v in provider.fetch_universe(retry).items():
                    if k in retry and not problem(v):data[k]=v
            except Exception:
                pass
        for k in set(FX)-signals.keys():
            notes.setdefault(k+' issue',problem(data.get(k)) or 'incomplete universe')
        if len(set(data)&set(FX))>=25:
            try:
                pairs=analyze_universe(data,cfg).pairs
            except Exception as exc:
                pairs=[]
                for k in set(FX)-signals.keys():notes[k+' issue']='analysis failed '+type(exc).__name__
            for p in pairs:
                k=p.spec.pair
                if k not in FX or k in signals: continue
                h=data[k]['H1']
                h=h[h.index<now]
                if h.empty or h.index[-1]!=now-pd.Timedelta(hours=1) or not h.index.is_unique or not h.index.is_monotonic_increasing:continue
                mp=auction(h)
                if mp:
                    signals[k]=[(1 if p.composite_score>0 else -1) if qualifies(p.signal) else 0,*mp['signals']]
                    if k in terminal_ta:signals[k][0]=terminal_ta[k]
                    notes[k+' profile']='provider H1 retry' if k in retry else 'provider H1'
                    notes.pop(k+' issue',None)
    missing=set(FX)-prices.keys()
    if missing:
        try:
            for k,v in provider.fetch_live_spot_quotes(sorted(missing)).items():
                if k in missing and valid(v):
                    prices[k]=v
                    notes[k]='provider'
        except Exception:
            pass
    at=pd.Timestamp.now(tz='UTC')
    for k,found,reason in fetch({k:{0:at} for k in set(FX)-prices.keys()}):
        if found:
            prices[k],ticker,stamp=found[0]
            notes[k]=f'recovered {ticker} {stamp}'
        else:notes[k]='missing '+reason
    return 'shared',prices,signals

def setup(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS checks(at TEXT, status TEXT);
    CREATE TABLE IF NOT EXISTS fx_diagnostics(at TEXT,t INTEGER,pair TEXT,event TEXT,detail TEXT);
    CREATE TABLE IF NOT EXISTS ticks(t INTEGER,pair TEXT,price REAL,source TEXT,observed TEXT,PRIMARY KEY(t,pair));
    CREATE TABLE IF NOT EXISTS entries(t INTEGER,day TEXT,pair TEXT,sides TEXT,PRIMARY KEY(t,pair));
    CREATE TABLE IF NOT EXISTS exits(t INTEGER,pair TEXT,h TEXT,end INTEGER,gross REAL,PRIMARY KEY(t,pair,h));
    """)
def settle(c,recover_at=None):
    due={}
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
            if recover_at is not None and j<=int(recover_at.timestamp()//3600):
                for pair,price in c.execute("""select e.pair,a.price from entries e
                    join ticks a on a.t=e.t and a.pair=e.pair
                    left join exits x on x.t=e.t and x.pair=e.pair and x.h=?
                    where e.t=? and x.t is null""",(label,t)):
                    due.setdefault((pair,j),[]).append((t,label,price))
    return recover_exits(c,recover_at,due) if due else 0
def record(c,now,src,prices,signals,observed,notes=None):
    t=int(now.timestamp()//3600)
    prices={k:p for k,p in prices.items() if k in FX and math.isfinite(p) and p>0}
    if len(prices)<25:return 'Insufficient fresh rates '+str(len(prices))
    day=session(now).isoformat()
    n=c.execute('select count(distinct day) from entries').fetchone()[0]
    eligible=n<60 or c.execute('select 1 from entries where day=?',(day,)).fetchone()
    keys=prices.keys() & signals.keys()
    for k,p in prices.items():
        added=c.execute('insert or ignore into ticks values(?,?,?,?,?)',(t,k,p,(notes or {}).get(k,src),observed)).rowcount
        if added and eligible and len(keys)>=25 and k in keys and now.hour%4==0:
            c.execute('insert or ignore into entries values(?,?,?,?)',(t,day,k,json.dumps(signals[k])))
    if notes is None:settle(c)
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
            notes={}
            src,prices,signals=snapshot(now,enter,notes)
            observed=pd.Timestamp.now(tz='UTC')
            if observed-now>pd.Timedelta(minutes=12):
                status='Outside hourly entry window; no backfill'
            else:
                status=record(c,now,src,prices,signals,observed.isoformat(),notes)
            for k in FX:
                event='missing_rate' if k not in prices else 'missing_signal' if enter and k not in signals else 'recovered' if notes.get(k,'').startswith('recovered') else 'available'
                c.execute('insert into fx_diagnostics values(?,?,?,?,?)',
                          (observed.isoformat(),int(now.timestamp()//3600),k,event,
                           ' '.join([notes.get(k,''),notes.get(k+' profile',''),notes.get(k+' issue','')]).strip()))
        except Exception as exc:
            c.rollback()
            status='ERROR '+repr(exc)
        c.commit()
        try:
            status+=f' recovered_exits={settle(c,pd.Timestamp.now(tz="UTC"))}'
        except Exception as exc:
            c.rollback()
            status='ERROR settlement '+repr(exc)+' '+status
        c.execute('insert into checks values(?,?)',(pd.Timestamp.now(tz='UTC').isoformat(),status))
        print(status)
        c.commit()
        forward(c)
        pd.read_sql('select * from fx_diagnostics order by rowid desc limit 5000',c).to_csv(
            OUT/'forward60_diagnostics.csv',index=False)
    if status.startswith('ERROR'): raise RuntimeError(status)
if __name__=='__main__':main()
