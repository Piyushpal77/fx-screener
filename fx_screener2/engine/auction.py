"""Hourly time-at-price. Caller supplies completed bars only."""
import numpy as np

def profile(bars, edges):
    lo, hi = bars[:,0], bars[:,1]
    counts = ((lo[:,None] < edges[1:]) & (hi[:,None] >= edges[:-1])).sum(axis=0)
    p = int(counts.argmax())
    a = b = p
    total = counts[p]
    while total < .7 * counts.sum():
        if b == len(counts)-1 or (a and counts[a-1] >= counts[b+1]):
            a -= 1
            total += counts[a]
        else:
            b += 1
            total += counts[b]
    return edges[a], (edges[p]+edges[p+1])/2, edges[b+1]

def auction(frame):
    x = frame[['Low','High','Close']].tail(242).to_numpy(float)
    if len(x)<242 or not np.isfinite(x).all() or (x[:,0]<=0).any() or (x[:,0]>x[:,2]).any() or (x[:,1]<x[:,2]).any():
        return None
    ref = x[:-2]
    edges = np.linspace(ref[:,0].min(),ref[:,1].max(),41)
    if edges[0]==edges[-1]:
        return None
    l,p,h = profile(ref[120:],edges)
    a,q,b = profile(ref[:120],edges)
    m = int(p>q and l>=a and h>=b)-int(p<q and l<=a and h<=b)
    u,v = x[-2:,2]
    accept = int(min(u,v)>h)-int(max(u,v)<l)
    fail = (int(u<l)-int(u>h)) if l<v<h else 0
    balanced = min(h,b)-max(l,a) >= .5*min(h-l,b-a)
    breakout = (int(min(u,v)>max(b,h))-int(max(u,v)<min(a,l))) if balanced else 0
    rotation = (int(l<=u<v<p)-int(p<v<u<=h)) if balanced and min(abs(u-l),abs(u-h)) <= .15*(h-l) else 0
    cont = m if accept==m else 0
    regime = (breakout or fail or rotation) if balanced else cont
    return dict(levels=[float(l),float(p),float(h)], signals=[m,cont,fail,breakout,regime])
