"""Append-only completed half-hour OHLC archive. No writes to the terminal cache."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import json,math,sqlite3,urllib.request
from pathlib import Path
from .universe import UNIVERSE_MAP
from .forward60 import FX,OUT,session
import pandas as pd

DB=OUT/'m30_research.sqlite3'

def download(pair):
    spec=UNIVERSE_MAP[pair]
    for symbol in dict.fromkeys([spec.yf_ticker,spec.yf_fallback]):
        try:
            url='https://query1.finance.yahoo.com/v8/finance/chart/'+symbol+'?interval=30m&range=1mo'
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=12) as response:
                item=json.load(response)['chart']['result'][0]
            if item['meta']['dataGranularity']!='30m':raise ValueError('interval')
            q=item['indicators']['quote'][0]
            rows=list(zip(item['timestamp'],*(q[x] for x in ('open','high','low','close'))))
            if rows:return pair,symbol,rows
        except Exception as exc:
            symbol=type(exc).__name__
    return pair,str(symbol),[]

def archive(c,cutoff):
    c.executescript("""
    create table if not exists bars(pair text,t integer,o real,h real,l real,c real,symbol text,primary key(pair,t));
    create table if not exists runs(at text,pair text,source text,accepted integer,latest integer);
    """)
    with ThreadPoolExecutor(6) as pool:
        for pair,symbol,rows in pool.map(download,FX):
            valid=[(pair,t,o,h,l,v,symbol) for t,o,h,l,v in rows if t%1800==0 and t+1800<=cutoff
                   and all(x and math.isfinite(x) and x>0 for x in (o,h,l,v))
                   and l<=min(o,v)<=max(o,v)<=h]
            c.executemany('insert or ignore into bars values(?,?,?,?,?,?,?)',valid)
            c.execute('insert into runs values(?,?,?,?,?)',(dt.datetime.now(dt.timezone.utc).isoformat(),pair,symbol,len(valid),max((x[1] for x in valid),default=None)))
    c.commit()
    print(c.execute('select count(*),min(n),max(n),sum(n) from (select count(*) n from bars group by pair)').fetchone())

if __name__=='__main__':
    with sqlite3.connect(DB) as c:archive(c,int(pd.Timestamp.now(tz='UTC').floor('30min').timestamp()))
