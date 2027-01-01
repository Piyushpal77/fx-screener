(() => {
const $=id=>document.getElementById('mp-'+id);
const names=['Migration','Acceptance','Failed auction','Breakout','Adaptive'];
const color=s=>s>0?'up':s<0?'down':'muted';
const side=s=>s>0?'▲ Long':s<0?'▼ Short':'—';
const fmt=(p,x)=>Number(x).toFixed(p.decimals);
let data,chosen,zoom=48;
function describe(p){
 const a=data.auction[p.pair], stale=!a||a.stale||p.quoteStale||!Number.isFinite(p.price);
 const signals=stale?[]:a.signals;
 const active=signals.filter(Boolean), mixed=new Set(active).size>1;
 const flag=stale?'Data':mixed?'Mixed':!active.length?'Neutral':active[0]>0?'Long':'Short';
 const setup=[2,3,1,4,0].find(i=>signals[i]);
 const stars=stale||mixed||!active.length?0:signals[1]||signals[3]?3:signals[2]||signals[4]?2:1;
 return {p,a,flag,stale,signals,setup,stars,style:stale||mixed?'wait':color(active[0])};
}
function plot(r){
 const {p,a}=r,{edges,counts,candles,times}=a.visual;
 const bars=candles.slice(-zoom),labels=times.slice(-zoom);
 const [l,m,h]=a.levels;
 const top=Math.max(edges.at(-1),p.price,...bars.map(b=>b[1]));
 const bottom=Math.min(edges[0],p.price,...bars.map(b=>b[2]));
 const y=v=>38+270*(top-v)/(top-bottom), step=530/bars.length;
 const price=x=>fmt(p,x);
 let out=`<svg viewBox="0 0 940 354" role="group" aria-label="${p.pair} hourly candles and hours visiting each price band" font-size="13" fill="#b9cde3">
 <text x="12" y="18">Hourly price · last ${zoom} bars</text><text x="565" y="18">Hours visiting each band →</text>
 <rect x="8" y="${y(h)}" width="792" height="${y(l)-y(h)}" fill="#134160" opacity=".55"/>
 <rect x="${540-2*step}" y="30" width="${2*step}" height="286" fill="#fec65b19"/>`;
 for(let i=0;i<5;i++){
  const j=Math.round((bars.length-1)*i/4);
  out+=`<text x="${10+j*step}" y="337" text-anchor="${i===0?'start':i===4?'end':'middle'}">${labels[j]}</text>`;
 }
 bars.forEach(([o,hi,lo,c],i)=>{
  const x=10+step*(i+.5),paint=c>=o?'#49dab1':'#ff818e';
  out+=`<path stroke="${paint}" d="M${x} ${y(hi)}V${y(lo)}"/><rect fill="${paint}" x="${x-step*.34}" width="${step*.68}" y="${Math.min(y(o),y(c))}" height="${Math.max(1,Math.abs(y(o)-y(c)))}"/>
  <rect tabindex="0" fill="transparent" x="${x-step/2}" y="30" width="${step}" height="285"><title>${labels[i]} UTC · Open ${price(o)} · High ${price(hi)} · Low ${price(lo)} · Close ${price(c)}</title></rect>`;
 });
 counts.forEach((n,i)=>{
  const lo=edges[i],hi=edges[i+1],height=y(lo)-y(hi),w=n*215/Math.max(...counts);
  const paint=m>=lo&&m<hi?'#ffd072':lo>=l&&hi<=h?'#50bfea':'#506985';
  out+=`<rect x="565" y="${y(hi)}" width="${w}" height="${Math.max(.5,height-.8)}" fill="${paint}"/>
  <rect tabindex="0" fill="transparent" x="565" y="${y(hi)}" width="230" height="${height}"><title>${price(lo)} – ${price(hi)} · visited in ${n} of 120 hours</title></rect>`;
 });
 let last=12;
 const levels=[[h,'VAH','#8edcff'],[m,'POC','#ffd072'],[l,'VAL','#8edcff'],[p.price,r.stale?'Rate':'Now','#fff']].sort((a,b)=>b[0]-a[0]);
 levels.forEach(([v,label,paint],i)=>{
  const yy=y(v),ly=Math.min(312-(3-i)*23,Math.max(last+23,yy));last=ly;
  out+=`<path d="M8 ${yy}H795" stroke="${paint}" stroke-dasharray="${label==='POC'?'0':'5 5'}" opacity=".8"/><path stroke="${paint}" fill="none" d="M795 ${yy}L812 ${ly}h6"/><text x="822" y="${ly+4}" fill="${paint}" font-weight="bold">${label} ${price(v)}</text>`;
 });
 return out+'<text x="565" y="337">Longest bar = most visited price band</text></svg>';
}
function focus(r){
 const {p,a,flag,style,setup,stars,stale,signals:s}=r;
 const f=x=>fmt(p,x);
 const title=`<div class="mp-line"><h2>${p.pair} · ${f(p.price)} <span class="${style}">⚑ ${flag}</span> <strong>${'★'.repeat(stars)}</strong></h2>
 <button data-guide="1">How to read this ↓</button></div>`;
 if(!a?.visual)return title+'<p>Hourly profile unavailable. Check the feed and the 242 completed bars required. No chart can be verified.</p>';
 const [l,m,h]=a.levels,[pl,pm,ph]=a.visual.prior;
 const [u,v]=a.visual.candles.slice(-2).map(b=>b[3]);
 const balanced=Math.min(h,ph)-Math.max(l,pl)>=.5*Math.min(h-l,ph-pl);
 const where=x=>x>h?'above value':x<l?'below value':x===m?'at the busiest price':x===l||x===h?'on the value boundary':'inside value';
 const reasons=[
 s[0]?'The busiest price moved '+(s[0]>0?'up':'down')+' and neither boundary moved against it.':'Value has no clear direction.',
 s[1]?'Both closes held '+(s[1]>0?'above VAH':'below VAL')+' in the direction of migration.':'Two outside closes and value direction did not align.',
 s[2]?'The first close was '+where(u)+'. The next returned inside value, suggesting a possible reversal.':'No outside close followed by a close strictly inside value.',
 s[3]?'Both closes cleared the '+(s[3]>0?'upper':'lower')+' edges of both overlapping profiles.':'No confirmed two-close break from overlapping value.',
 balanced?(s[3]?'Follows the breakout.':s[2]?'Follows the failed auction.':s[4]?'Price turned from a value edge toward the busiest price.':'Overlapping value. No breakout, reversal or rotation.'):(s[1]?'Follows acceptance.':'Low overlap. Waiting for acceptance.')];
 const dir=flag==='Long'?1:flag==='Short'?-1:0;
 const text=stale?'Data is stale. Signals are hidden until the rate and hourly profile are fresh.':flag==='Mixed'?'Strategies point in opposite directions. Review the individual rows below before interpreting this pair.':!dir?'No strategy is active on the last completed hour.':names[setup]+'. '+reasons[setup];
 const edge=dir>0?l:h,outer=dir>0?h:l;
 let watch='';
 if(dir){
  if(setup===2||setup===4)watch=`Watch ${f(m)} (POC), then ${f(outer)}. A close back beyond ${f(edge)} would challenge the return to value.`;
  else if(setup===0)watch='Direction only. Watch for two closes beyond '+f(outer)+' before calling this acceptance.';
  else watch='Watch the broken edge at '+f(setup===3?(dir>0?Math.max(h,ph):Math.min(l,pl)):outer)+'. A return inside would weaken the move.';
 }
 return title+`<small>${stale?'Last available':'Shared rate'} · profile through ${a.asof.slice(0,16).replace('T',' ')} UTC · ${balanced?'Overlapping value':'Low overlap'}</small>
 <p class="${style}">${text}</p>
 <div class="mp-levels">${['VAL · lower edge','POC · busiest price','VAH · upper edge'].map((n,i)=>`<div>${n}<br><b>${f(a.levels[i])}</b><small>Previous ${f(a.visual.prior[i])}</small></div>`).join('')}</div>
 <div class="mp-box"><div class="mp-line"><b>Rate is ${where(p.price)}</b><div>${[24,48,122].map(n=>`<button data-zoom="${n}" style="color:${zoom===n?'#79ddff':'#a8bad0'}">${n}h</button>`).join(' ')}</div></div>
 <div style="overflow:auto">${plot(r)}</div>
 <small>UTC · Green candles rose, pink fell. Blue shading marks accepted value. Gold marks the busiest band. Hover a candle or bar for details.</small>
 <p>Last two hourly closes (highlighted) · ${f(u)} ${where(u)} → ${f(v)} ${where(v)}</p>${watch}</div>
 <b>What each strategy sees</b> · <small style="display:inline">Research signals, not trade instructions</small>
 ${stale?'':s.map((x,i)=>`<div class="mp-strategy"><b>E${i+1} · ${names[i]}</b><b class="${color(x)}">${side(x)}</b><span>${reasons[i]}</span></div>`).join('')}`;
}
function draw(next=data){
 data=next;
 if(!data?.pairs)return;
 const rows=data.pairs.filter(p=>Object.hasOwn(data.auction||{},p.pair)).map(describe).sort((a,b)=>b.stars-a.stars||a.p.pair.localeCompare(b.p.pair));
 const filter=$('filter').value;
 const visible=rows.filter(r=>r.p.pair.replace('/','').includes($('find').value.toUpperCase().replace('/','').trim())&&(filter==='All'||filter===r.flag||filter==='E3'&&r.signals[2]));
 const r=visible.find(x=>x.p.pair===chosen)||visible[0];
 chosen=r?.p.pair;
 $('list').innerHTML=visible.map(({p,flag,stars,style,setup})=>`<button class="mp-row" data-pair="${p.pair}" aria-pressed="${chosen===p.pair}"><span><b>${p.pair}</b><small>${fmt(p,p.price)}</small></span><span class="${style}">⚑ ${flag} <strong>${'★'.repeat(stars)}</strong><small>${flag==='Mixed'?'Conflicting setups':setup!=null?names[setup]:flag==='Data'?'Check feed':'No setup'}</small></span></button>`).join('');
 $('focus').innerHTML=r?focus(r):'<p>No matching pairs. Clear the search or choose All.</p>';
 $('grid').innerHTML=rows.map(({p,a,signals,stale})=>`<tr data-pair="${p.pair}"><td>${p.pair}</td><td>${fmt(p,p.price)}</td>${a?a.levels.map(x=>'<td>'+fmt(p,x)+'</td>').join(''):'<td colspan="3">Unavailable</td>'}${stale?'<td colspan="5">Check data</td>':signals.map(x=>`<td class="${color(x)}">${side(x)}</td>`).join('')}</tr>`).join('');
}
$('guide').insertAdjacentHTML('beforeend',`
<p><b>1 · Read the rate.</b> EUR/USD at 1.1000 means one euro costs 1.10 US dollars. Long means the pair may rise. Short means it may fall. The rate follows the TA feed. Signals wait for a completed hour.</p>
<p><b>2 · Read across the chart.</b> Each candle shows an hour. The body connects open and close, the thin line spans low to high. The bars on the right count how many of 120 reference hours visited each price band (TPO, time price opportunity). An hour can touch several bands. No trading volume is used. Zoom changes only the candles.</p>
<p><b>3 · Find value.</b> Gold is the point of control (POC), the most frequently visited band. Blue extends from value area low (VAL) to value area high (VAH) around roughly 70% of visits. These are reference levels, not guaranteed support or resistance. Previous means the preceding 120 hours. The last two candles test the levels and are excluded from both windows.</p>
<p><b>4 · Compare closes.</b> Suppose VAL is 1.0900 and VAH is 1.1000. A close at 1.0880 then 1.0920 suggests a failed move down (E3 Long). A close at 1.1020 then 1.0990 suggests a failed move up (E3 Short). Two closes above 1.1000 with rising value instead suggest continuation (E2 Long). A wick alone does not qualify.</p>
<p><b>5 · Interpret the flag.</b> Long or Short means active signals agree on direction. Mixed means disagreement. Neutral means all strategies are quiet. A dash means no signal. Data means a stale or missing input prevents interpretation. Never count the rows as votes.</p>
<p><b>Stars describe the displayed setup, not odds or expected profit.</b> ★ E1 direction alone. ★★ E3 return to value or E5 rotation. ★★★ E2 accepted move or E4 breakout. No stars for conflict, missing data or no setup. The headline shows E3 first, then E4, E2, E5 and E1. This display order does not change any model.</p>
<p><b>How E5 chooses.</b> If the two value areas overlap by at least half the narrower area, E5 looks for an E4 break of both areas, then E3, then a turn from the outer 15% toward POC. With less overlap it follows E2. The dashed live rate can move away from the original setup. Review the latest price before relying on any historical signal.</p>`);
$('find').oninput=$('filter').onchange=()=>draw();
document.getElementById('auction-view').addEventListener('click',e=>{
 const el=e.target.closest('[data-pair],[data-guide],[data-zoom]');
 if(!el)return;
 if(el.dataset.guide){$('guide').open=true;$('guide').scrollIntoView({block:'start'});return}
 if(el.dataset.zoom)zoom=Number(el.dataset.zoom);
 if(el.dataset.pair){chosen=el.dataset.pair;$('filter').value=el.closest('#mp-grid')?'All':$('filter').value;if(el.closest('#mp-grid'))$('find').value='';$('reader').scrollTop=0}
 draw();
 if(el.dataset.pair&&innerWidth<=900)$('focus').scrollIntoView();
});
window.fxProfile={draw};
})();
