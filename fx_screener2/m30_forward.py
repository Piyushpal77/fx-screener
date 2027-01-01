"""Half-hour paper observations. Never read or write the H1 tracker database."""
import json,sqlite3,sys
from datetime import timedelta
import pandas as pd
from .forward60 import FX,OUT,session,snapshot,H
from .m30_archive import DB,archive
from .m30_models import profiles
from .auction_report import summarize

def setup(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS prices(t INTEGER,pair TEXT,rate REAL,observed TEXT,source TEXT,PRIMARY KEY(t,pair));
    CREATE TABLE IF NOT EXISTS decisions(t INTEGER,pair TEXT,day TEXT,A TEXT,B TEXT,C TEXT,PRIMARY KEY(t,pair));
    CREATE TABLE IF NOT EXISTS checks(at TEXT,status TEXT);
    CREATE TABLE IF NOT EXISTS outcomes(t INTEGER,pair TEXT,h TEXT,finish INTEGER,bp REAL,PRIMARY KEY(t,pair,h));
    """)

def capture(c,now,observed,models,prices,sources):
    if not now<=observed<=now+pd.Timedelta(minutes=12) or session(now).weekday()>4:return 'outside window'
    t=int(now.timestamp())
    day=session(now).isoformat()
    n,last=c.execute('select count(distinct day),max(day) from decisions').fetchone()
    eligible=n<60 or day==last
    ready={}
    for pair in FX:
        if pair not in prices:continue
        rate=prices[pair]
        if not 0<rate<float('inf'):continue
        added=c.execute('insert or ignore into prices values(?,?,?,?,?)',(t,pair,rate,observed.isoformat(),sources.get(pair))).rowcount
        if not added or not eligible:continue
        m=models.get(pair,{})
        if any(not m.get(k) or m[k]['stale'] for k in ('4','2')):continue
        ready[pair]=[json.dumps(m[k]['signals']) if m.get(k) else None for k in ('A','4','2')]
    if len(ready)>=25:
        c.executemany('insert or ignore into decisions values(?,?,?,?,?,?)',[(t,k,day,*v) for k,v in ready.items()])
    return f'aligned={len(ready)} missing={sorted(set(FX)-ready.keys())}'

def settle(c):
    days=sorted({session(pd.Timestamp(t,unit='s',tz='UTC')) for t, in c.execute('select distinct t from prices')})
    for t, in c.execute('select distinct t from decisions'):
        start=pd.Timestamp(t,unit='s',tz='UTC')
        for h in H:
            n=int(h[:-1])
            end=start
            if h.endswith('h'):
                while n:
                    end+=timedelta(hours=1)
                    if session(end).weekday()<5:n-=1
            else:
                i=days.index(session(start))+n
                if i>=len(days):continue
                end+=timedelta(days=(days[i]-session(start)).days)
                if session(end)!=days[i]:continue
            c.execute("""insert or ignore into outcomes select d.t,d.pair,?,b.t,(b.rate/a.rate-1)*10000
                from decisions d join prices a on a.t=d.t and a.pair=d.pair
                join prices b on b.pair=d.pair and b.t=? where d.t=?""",(h,int(end.timestamp()),t))

def report(c):
    df=pd.read_sql('select * from decisions',c)
    results=[]
    for h in H:
        df=df.merge(pd.read_sql('select t,pair,bp from outcomes where h=?',c,params=(h,)).rename(columns={'bp':h}),how='left',on=['t','pair'])
    for cohort,keys in [('matched_hour','ABC'),('all_half_hours','BC')]:
        for key in keys:
            sample=df[df.A.notna()].copy() if cohort=='matched_hour' else df.copy()
            sample['time']=sample.day
            sample['0']=0
            for i in range(5):sample[str(i+1)]=sample[key].map(lambda z:json.loads(z)[i])
            s=summarize(sample)
            results.append(s[s.model!='E0'].assign(cohort=cohort,variant=key))
    return pd.concat(results,ignore_index=True)

def main():
    now=pd.Timestamp.now(tz='UTC').floor('30min')
    with sqlite3.connect(DB) as c:
        setup(c)
        archive(c,int(now.timestamp()))
        models=profiles(c,now)
        path=OUT/'m30_profiles.json'
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(models,allow_nan=False),encoding='utf8')
        tmp.replace(path)
        status='archive only'
        if '--bootstrap' not in sys.argv and session(now).weekday()<5:
            notes={}
            _,prices,_=snapshot(now,False,notes)
            status=capture(c,now,pd.Timestamp.now(tz='UTC'),models,prices,notes)
        c.execute('insert into checks values(?,?)',(pd.Timestamp.now(tz='UTC').isoformat(),status))
        c.commit()
        settle(c)
        c.commit()
        report(c).to_csv(OUT/'m30_comparison.csv',index=False)
        print(status)
if __name__=='__main__':main()
