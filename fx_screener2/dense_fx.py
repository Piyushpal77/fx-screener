"""Weekly, rotating UTC entry. Price data only."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pandas as pd
from .config import AppConfig
from .engine.scorer import analyze_universe
from .engine.profile_forward import qualifies
from .engine.auction import auction
OUT=Path("FX Screener2")
H=['4h','6h','12h','24h','1s','3s','5s','10s']
def init():
    global frames,cfg
    cfg=AppConfig.load()
    frames={}
    agg=dict(Open='first',High='max',Low='min',Close='last')
    for f in Path('fx_research/runtime/independent/external').glob('??????.parquet'):
        if f.stem.startswith(('XAU','XAG')): continue
        h=pd.read_parquet(f,columns=['Time',*agg]).set_index('Time').sort_index()
        assert h.index.is_unique
        frames[f.stem[:3]+'/'+f.stem[3:]]={'H1':h}
        for k,rule in [('H4','4h'),('D1','1D'),('W1','W-MON')]:
            frames[f.stem[:3]+'/'+f.stem[3:]][k]=h.resample(rule,closed='left',label='left').agg(agg).dropna()
def run(t):
    data={}
    for pair,fs in frames.items():
        sub={}
        for tf,d,n in [('H1','1h',320),('H4','4h',260),('D1','1d',260),('W1','7d',220)]:
            a=fs[tf]
            i=a.index.searchsorted(t-pd.Timedelta(d),side='right')
            sub[tf]=a.iloc[max(i-n,0):i]
        if min(map(len,sub.values()))>=65 and sub['H1'].index[-1]==t-pd.Timedelta(hours=1):
            data[pair]=sub
    rows=[]
    if len(data)<25:return rows
    for p in analyze_universe(data,cfg).pairs:
        pair=p.spec.pair
        h=frames[pair]['H1']
        a=auction(data[pair]['H1'])
        i=h.index.searchsorted(t)
        if not a or i+240>len(h) or h.index[i]!=t:continue
        dates=[t+pd.offsets.BusinessDay(n) for n in (1,3,5,10)]
        ends=[i+n-1 for n in (4,6,12,24)]+[h.index.searchsorted(z)-1 for z in dates]
        if any(h.index[j]!=z-pd.Timedelta(hours=1) for j,z in zip(ends[4:],dates)):continue
        if t<pd.Timestamp('2023-02-01',tz='UTC')<=dates[-1]:continue
        entry=h.Open.iloc[i]
        ret=[(h.Close.iloc[j]/entry-1)*10000 for j in ends]
        base=(1 if p.composite_score>0 else -1) if qualifies(p.signal) else 0
        rows.append([t,pair,base,*a['signals'],*ret])
    return rows
if __name__=='__main__':
    dates=[d+pd.Timedelta(days=(i//6+i)%4,hours=4*(i%6)) for i,d in enumerate(pd.date_range('2015-07-06','2026-05-11',freq='7D',tz='UTC'))]
    with ProcessPoolExecutor(5,initializer=init) as pool, (OUT/'dense_fx.csv').open('w',newline='') as f:
        import csv
        w=csv.writer(f)
        w.writerow(['time','pair',*range(6),*H])
        for i,rows in enumerate(pool.map(run,dates)):
            w.writerows(rows)
            f.flush()
            if i%50==0:print(i,len(rows),flush=True)
