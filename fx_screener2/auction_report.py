"""Aligned historic and forward outcomes. Positive is favorable after 2bp."""
from pathlib import Path
import json
import pandas as pd
OUT=Path("FX Screener2")
H=['4h','6h','12h','24h','1s','3s','5s','10s']
def summarize(df):
    rows=[]
    for e in range(6):
        for side in (1,-1):
            subset=df[df[str(e)]==side]
            for h in H:
                net=subset[h]*side-2
                by=net.groupby(subset.time).agg(['sum','count'])
                resid=by['sum']-by['count']*net.mean()
                n=net.count()
                dates=(by['count']>0).sum()
                se=(resid.pow(2).sum()*dates/(dates-1))**.5/n if dates>1 else None
                rows.append(dict(model='E'+str(e),side='long' if side==1 else 'short',horizon=h,signals=len(net),settled=n,
                    pending=len(net)-n,dates=dates,hit=(net.dropna()>0).mean(),gross_bp=net.mean()+2,net_bp=net.mean(),
                    median_bp=net.median(),date_cluster_se=se,net_at_5bp=net.mean()-3))
    return pd.DataFrame(rows)
def forward(c):
    entries=pd.read_sql('select t as time,pair,sides from entries',c)
    exits=pd.read_sql('select t as time,pair,h,gross from exits',c)
    for i in range(6):
        entries[str(i)]=entries.sides.map(lambda x:json.loads(x)[i])
    for h in H:
        entries=entries.merge(exits.loc[exits.h==h,['time','pair','gross']].rename(columns={'gross':h}),on=['time','pair'],how='left')
    summarize(entries).to_csv(OUT/'forward60_results.csv',index=False)
def historical():
    df=pd.read_csv(OUT/'dense_fx.csv')
    assert not df.duplicated(['time','pair']).any()
    assert df[H].notna().all().all()
    results=[]
    for name,d in [('development',df[df.time<'2023-02']),('holdout',df[df.time>='2023-02']),('full',df)]:
        print(name,len(d),d.time.nunique(),d.pair.nunique(),d.time.min(),d.time.max())
        s=summarize(d)
        s['sample']=name
        results.append(s)
        if name!='full':
            print(s.pivot(index=['side','model','signals'],columns='horizon',values='net_bp')[H].round(1).to_string())
    all_results=pd.concat(results)
    all_results.to_csv(OUT/'dense_results.csv',index=False)
    lines=['# FX Screener2 | TA and Market Profile',
        f'{len(df):,} matched pair observations across {df.time.nunique()} weekly timestamps and {df.pair.nunique()} pairs. {df.time.min()} to {df.time.max()}.',
        'E0 = original strong and early TA. E1 = migration. E2 = migration plus acceptance. E3 = failed auction. E4 = balance breakout. E5 = adaptive regime.',
        'Each weekly decision uses completed bars. Entries use the next hourly open. Hours count observed bars. Sessions use the same UTC time after N weekdays. Weekdays and UTC hours rotate. The February 2023 split excludes overlapping labels. The later period overlaps earlier research and is not an untouched validation sample.',
        'Cells show mean signed returns in basis points after the stated round-trip cost. No financing, stops or targets. Counts represent signals, not independent trades. See dense_results.csv for medians, hit rates and uncertainty clustered by decision date.']
    for name in ['holdout','development','full']:
        for cost,col in [(2,'net_bp'),(5,'net_at_5bp')]:
            lines.append(f'## {name.title()} at {cost} bp')
            for side in ['long','short']:
                lines.extend([f'### {side.title()}','|Strategy|Signals|Dates|'+'|'.join(H)+'|','|---|'+'---:|'*10])
                subset=all_results[(all_results['sample']==name)&(all_results.side==side)]
                for e,g in subset.groupby('model'):
                    lines.append(f'|{e}|{g.signals.iloc[0]}|{g.dates.iloc[0]}|'+'|'.join(f'{x:+.2f}' for x in g.set_index('horizon').loc[H,col])+'|')
                lines.append('')
    (OUT/'dense_comparison.md').write_text('\n'.join(lines),encoding='utf-8')
if __name__=='__main__': historical()
