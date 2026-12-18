/* Offline V5 navigation, optional overview columns and chronological windows.
   Inputs are the existing, recipient-safe chart payload. */
(() => {
  'use strict';
  const payload=JSON.parse(document.getElementById('chart-data').textContent);
  const waves=payload.selected || [];
  const limits={overview:5,detail:6};
  const starts=Object.fromEntries(Object.entries(limits).map(([key,limit])=>[key,Math.max(0,waves.length-limit)]));
  const pages={overview:document.getElementById('overview-page'),detail:document.getElementById('detail-page')};
  let page='overview';
  const fmt=new Intl.NumberFormat('de-CH',{maximumFractionDigits:1});
  const byId=id=>document.getElementById(id);
  const range=key=>waves.slice(starts[key],starts[key]+limits[key]);
  window.reportWaveWindow=range;
  function switchPage(key) {
    page=key;
    Object.entries(pages).forEach(([name,el])=>el.hidden=name!==key);
    document.querySelectorAll('[data-page]').forEach(link=>{
      if(link.dataset.page===key)link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    });
    requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')));
  }
  function navigate(hash) {
    if(!hash)return;
    let id;
    try{id=decodeURIComponent(hash.slice(1));}catch(_){return;}
    const target=byId(id);
    if(!target)return;
    if(pages.detail.contains(target))switchPage('detail');
    else if(pages.overview.contains(target))switchPage('overview');
    for(let el=target;el;el=el.parentElement)if(el.tagName==='DETAILS')el.open=true;
    requestAnimationFrame(()=>target.scrollIntoView({block:'start'}));
  }
  document.addEventListener('click',ev=>{
    const link=ev.target.closest('a[href^="#"]');
    if(link)navigate(link.hash);
  });
  window.addEventListener('hashchange',()=>navigate(location.hash));
  document.querySelectorAll('[data-overview-toggle]').forEach(input=>{
    input.addEventListener('change',()=>{
      document.querySelectorAll('[data-overview-col="'+input.dataset.overviewToggle+'"]').forEach(el=>el.hidden=!input.checked);
    });
  });
  const ns='http://www.w3.org/2000/svg';
  function node(tag,attrs){
    const el=document.createElementNS(ns,tag);
    Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,v));
    return el;
  }
  function drawSparks(){
    const axis=range('overview');
    document.querySelectorAll('[data-spark]').forEach(box=>{
      const card=payload.cards[Number(box.dataset.spark)];
      const rows=axis.map(w=>card.rows.find(r=>r.wave===w));
      const description=axis.map((w,i)=>w+': '+(rows[i]?.top2!=null?fmt.format(rows[i].top2)+' %':'kein ausweisbares Ergebnis')).join('; ');
      const svg=node('svg',{viewBox:'0 0 120 44',role:'img','aria-label':description});
      const title=node('title',{});title.textContent=description;svg.append(title);
      const x=i=>axis.length===1?60:8+104*i/(axis.length-1);
      const y=v=>35-28*v/100;
      svg.append(node('line',{x1:8,x2:112,y1:35,y2:35,stroke:'#d9e2e8'}));
      for(let i=1;i<rows.length;i++){
        const a=rows[i-1],b=rows[i];
        if(a?.top2==null||b?.top2==null)continue;
        if(a.minimum!==b.minimum||a.maximum!==b.maximum||a.top_from!==b.top_from)continue;
        svg.append(node('line',{x1:x(i-1),y1:y(a.top2),x2:x(i),y2:y(b.top2),stroke:'#0070b4','stroke-width':2,'stroke-dasharray':a.wording===b.wording?'none':'3 3'}));
      }
      rows.forEach((r,i)=>{
        if(r?.top2==null)return;
        const circle=node('circle',{cx:x(i),cy:y(r.top2),r:2.7,fill:'#0070b4'});
        const title=node('title',{});title.textContent=axis[i]+': '+fmt.format(r.top2)+' %';circle.append(title);svg.append(circle);
      });
      box.replaceChildren(svg);
    });
  }
  function updateWindow(key,notify=true){
    const max=Math.max(0,waves.length-limits[key]);
    starts[key]=Math.max(0,Math.min(max,starts[key]));
    const axis=range(key),label=byId(key+'-window');
    if(label)label.textContent=(axis[0]||'')+(axis.length>1?' – '+axis.at(-1):'')+' · '+axis.length+' von '+waves.length+' Wellen';
    for(const [suffix,disabled] of [['earlier',starts[key]===0],['later',starts[key]===max],['latest',starts[key]===max]])if(byId(key+'-'+suffix))byId(key+'-'+suffix).disabled=disabled;
    if(key==='overview')drawSparks();
    else document.querySelectorAll('[data-choice-wave]').forEach(el=>el.hidden=!axis.includes(el.dataset.choiceWave));
    if(notify)document.dispatchEvent(new CustomEvent('report-wave-window',{detail:key}));
  }
  for(const key of Object.keys(limits)){
    for(const [suffix,change] of [['earlier',()=>starts[key]--],['later',()=>starts[key]++],['latest',()=>starts[key]=waves.length-limits[key]]]){
      byId(key+'-'+suffix)?.addEventListener('click',()=>{change();updateWindow(key);});
    }
    updateWindow(key,false);
  }
  window.reportLayoutState=()=>({page,starts:{...starts},columns:Object.fromEntries([...document.querySelectorAll('[data-overview-toggle]')].map(e=>[e.dataset.overviewToggle,e.checked]))});
  window.restoreReportLayout=state=>{
    for(const key of Object.keys(limits)){
      if(Number.isInteger(state.starts?.[key]))starts[key]=state.starts[key];
      updateWindow(key);
    }
    document.querySelectorAll('[data-overview-toggle]').forEach(e=>{
      if(typeof state.columns?.[e.dataset.overviewToggle]==='boolean'){
        e.checked=state.columns[e.dataset.overviewToggle];e.dispatchEvent(new Event('change'));
      }
    });
    if(state.page==='detail'||state.page==='overview')switchPage(state.page);
  };
  let participationWasOpen=false;
  window.addEventListener('beforeprint',()=>{Object.values(pages).forEach(el=>el.hidden=false);const d=document.querySelector('#participation details');if(d){participationWasOpen=d.open;d.open=true;}});
  window.addEventListener('afterprint',()=>{const d=document.querySelector('#participation details');if(d)d.open=participationWasOpen;switchPage(page);});
  switchPage('overview');
  if(location.hash)navigate(location.hash);
})();
