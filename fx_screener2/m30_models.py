"""Experimental TPO resolutions, separate from the production H1 scorer."""
import numpy as np
import pandas as pd
from .engine.auction import profile,auction

def model(frame,n):
    bars=frame.tail(480+n)
    if len(bars)<480+n:return None
    x=bars[['Low','High','Close']].to_numpy(float)
    ref=x[:-n]
    edges=np.linspace(ref[:,0].min(),ref[:,1].max(),41)
    if edges[0]>=edges[-1]:return None
    l,p,h=profile(ref[240:],edges)
    a,q,b=profile(ref[:240],edges)
    closes=x[-n:,2]
    first,last=np.split(closes,2)
    u,v=first[-1],last[-1]
    migration=int(p>q and l>=a and h>=b)-int(p<q and l<=a and h<=b)
    accept=int(min(closes)>h)-int(max(closes)<l)
    cont=migration if accept==migration else 0
    fail=(int(max(first)<l)-int(min(first)>h)) if min(last)>l and max(last)<h else 0
    balanced=min(h,b)-max(l,a)>=.5*min(h-l,b-a)
    breakout=(int(min(closes)>max(b,h))-int(max(closes)<min(a,l))) if balanced else 0
    rotation=(int(l<=u<v<p)-int(p<v<u<=h)) if balanced and min(abs(u-l),abs(u-h))<=.15*(h-l) else 0
    regime=(breakout or fail or rotation) if balanced else cont
    counts=((ref[240:,0,None]<edges[1:]) & (ref[240:,1,None]>=edges[:-1])).sum(axis=0)
    chart=bars.tail(240+n)
    return dict(levels=[l,p,h],signals=[migration,cont,fail,breakout,regime],
                asof=(bars.index[-1]+pd.Timedelta(minutes=30)).isoformat(),
                visual=dict(prior=[a,q,b],edges=edges.tolist(),counts=counts.tolist(),
                            candles=chart[['Open','High','Low','Close']].values.tolist(),
                            times=chart.index.strftime('%d %b %H:%M').tolist()))

def profiles(c,now):
    df=pd.read_sql('select pair,t,o as Open,h as High,l as Low,c as Close from bars where t<? order by t',c,params=(int(now.timestamp()),))
    df.index=pd.to_datetime(df.t,unit='s',utc=True)
    result={}
    for pair,g in df.groupby('pair'):
        models={str(n):model(g,n) for n in (2,4)}
        for obj in models.values():
            if obj:obj['stale']=pd.Timestamp(obj['asof'])!=now
        if now.minute==0:
            hourly=g.resample('1h').agg(dict(Open='first',High='max',Low='min',Close='last'))
            hourly=hourly[g.resample('1h').size()==2]
            if len(hourly) and hourly.index[-1]+pd.Timedelta(hours=1)==now:
                models['A']=auction(hourly)
        result[pair]=models
    return result
