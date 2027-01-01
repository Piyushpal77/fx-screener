"""Price-only recovery for the independent forward ledger."""
import math
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from .universe import UNIVERSE_MAP

def valid(p):
    return isinstance(p,(int,float)) and math.isfinite(p) and p>0

def history(symbol):
    import yfinance as yf
    return yf.Ticker(symbol).history(period="5d",interval="1m",auto_adjust=False,
                                      actions=False,timeout=5)["Close"]

def lookup(task):
    pair,targets=task
    spec=UNIVERSE_MAP[pair]
    symbols=[spec.yf_ticker,spec.yf_fallback]
    if spec.base=='USD':
        symbols.append(spec.quote+'=X')
    found={}
    issues=[]
    for ticker in dict.fromkeys(symbols):
        if not ticker or len(found)==len(targets):continue
        try:
            series=history(ticker).dropna().sort_index()
            if series.empty:
                issues.append(ticker+' empty')
                continue
            if series.index.tz is None or not series.index.is_unique:
                issues.append(ticker+' ambiguous timestamps')
                continue
            series.index=series.index.tz_convert('UTC')
            for key,target in targets.items():
                if key in found:continue
                # Minute bars are labelled by open. Never use a later close.
                pos=series.index.searchsorted(target.floor('min'))-1
                if pos<0:continue
                ts=series.index[pos]
                value=float(series.iloc[pos])
                if target-ts<=pd.Timedelta(minutes=5) and valid(value):
                    found[key]=(value,ticker,ts.isoformat())
                else:
                    issues.append(f'{ticker} stale/invalid {ts.isoformat()}')
        except Exception as exc:
            issues.append(f'{ticker} {type(exc).__name__}')
    return pair,found,'; '.join(dict.fromkeys(issues))[:300] or 'missing minute history'

def fetch(requests):
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lookup,requests.items()))

def recover_exits(c,now,due):
    requests={}
    for pair,j in due:
        target=pd.Timestamp(j,unit='h',tz='UTC')+pd.Timedelta(minutes=5)
        if target<=now and now-target<=pd.Timedelta(days=7):
            requests.setdefault(pair,{})[j]=target
    total=0
    for pair,found,reason in fetch(requests):
        for j in requests[pair]:
            if j not in found:
                c.execute('insert into fx_diagnostics values(?,?,?,?,?)',
                          (now.isoformat(),j,pair,'exit_missing',reason))
                continue
            price,ticker,stamp=found[j]
            for t,h,entry in due[pair,j]:
                if not valid(entry):continue
                added=c.execute('insert or ignore into exits values(?,?,?,?,?)',
                                (t,pair,h,j,(price/entry-1)*10000)).rowcount
                if added:
                    total+=1
                    c.execute('insert into fx_diagnostics values(?,?,?,?,?)',
                              (now.isoformat(),j,pair,'exit_recovered',f'{t} {h} {ticker} {stamp} {price}'))
    return total
