"""Run with python -m fx_screener2.auction_replay from repository root."""
from pathlib import Path
import pandas as pd
import numpy as np
from .engine.auction import auction

out = Path('FX Screener2')
d = pd.read_csv(out/'profile_replay.csv',usecols=['source','time','pair','score','k0'])
d = d[(d.source=='archive') & ~d.pair.str.startswith(('XAU','XAG'))]
d.time = pd.to_datetime(d.time,utc=True)
cut = sorted(d.time.unique())[int(.7*d.time.nunique())]
rows = []
for pair,g in d.groupby('pair'):
    f = Path('fx_research/runtime/independent/external')/(pair.replace('/','')+'.parquet')
    h = pd.read_parquet(f,columns=['Time','Open','High','Low','Close']).set_index('Time').sort_index()
    assert h.index.is_unique
    valid = (h.Low>0)&(h.Low<=h.Open)&(h.Low<=h.Close)&(h.High>=h.Open)&(h.High>=h.Close)
    for r in g.itertuples():
        i = h.index.searchsorted(r.time)
        if i<242 or i+240>len(h) or h.index[i]!=r.time or h.index[i-1]!=r.time-pd.Timedelta(hours=1):
            continue
        if not valid.iloc[i-242:i+240].all() or h.index[i+239]-r.time>pd.Timedelta(days=17):
            continue
        if r.time<cut<=h.index[i+239]:
            continue
        a = auction(h.iloc[i-242:i])
        if not a:
            continue
        entry = h.Open.iloc[i]
        # Same clock time after N weekday sessions, skipping closed weekends.
        ends = [i+n-1 for n in (4,6,12,24)]
        for n in (1,3,5,10):
            target = r.time+pd.offsets.BusinessDay(n)
            ends.append(h.index.searchsorted(target)-1)
        if any(j>=len(h) or j<i or (j>=i+240 and not valid.iloc[i:j+1].all()) for j in ends):
            continue
        returns = [(h.Close.iloc[j]/entry-1)*10000 for j in ends]
        for e,s in enumerate([int(np.sign(r.score)*r.k0)]+a['signals']):
            rows.append([pair,r.time,'test' if r.time>=cut else 'train',e,s,*[s*z for z in returns]])
cols = ['4h','6h','12h','24h','1s','3s','5s','10s']
df = pd.DataFrame(rows,columns=['pair','time','split','experiment','side',*cols])
df.to_csv(out/'auction_events.csv',index=False)
print(cut,df.time.nunique(),df.pair.nunique(),len(df)//6)
t = df[df.side!=0].melt(id_vars=['time','split','experiment','side'],value_vars=cols,var_name='horizon',value_name='gross')
t['net']=t.gross-2
t['win']=t.net>0
keys=['split','experiment','side','horizon']
s=t.groupby(keys).agg(n=('net','size'),dates=('time','nunique'),gross=('gross','mean'),net=('net','mean'),hit=('win','mean'),median=('net','median'))
blocks=t.groupby(keys+['time']).net.sum()
s['se']=(blocks-s.net.reindex(blocks.index.droplevel('time')).to_numpy()*t.groupby(keys+['time']).size()).pow(2).groupby(level=[0,1,2,3]).sum().pow(.5)/s.n
s.to_csv(out/'auction_results.csv')
for split in ['test','train']:
    print(s.loc[split].reset_index().pivot(index=['experiment','side','n','dates'],columns='horizon',values='net')[cols].round(1).to_string())
