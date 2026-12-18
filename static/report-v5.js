/* Offline V5 navigation, optional overview columns and chronological windows.
   Inputs are the existing, recipient-safe chart payload. */
(() => {
  'use strict';
  const payload=JSON.parse(document.getElementById('chart-data').textContent);
  const waves=payload.selected || [];
  const limits={overview:5,detail:6};
  const starts=Object.fromEntries(Object.entries(limits).map(([key,limit])=>[key,Math.max(0,waves.length-limit)]));
  const pages={overview:document.getElementById('overview-page'),detail:document.getElementById('detail-page')};
  if(document.getElementById('slides-page'))pages.slides=document.getElementById('slides-page');
  let page='overview',mode='numbers',question='q1',theme='theme-1',textCase='';
  const fmt=new Intl.NumberFormat('de-CH',{maximumFractionDigits:1});
  const byId=id=>document.getElementById(id);
  const range=key=>waves.slice(starts[key],starts[key]+limits[key]);
  window.reportWaveWindow=range;
  const all=selector=>[...document.querySelectorAll(selector)];
  const display=(id,visible)=>{const el=byId(id);if(el)el.hidden=!visible;};
  function setTextView(section,view){
    if(!section)return;
    const full=section.querySelector('details.ft-full-list'),examples=section.querySelector('.ft-examples');
    if(!full||!examples)return;
    full.hidden=view!=='all';full.open=view==='all';examples.hidden=view==='all';
    section.querySelectorAll('[data-ft-view]').forEach(btn=>btn.classList.toggle('on',btn.dataset.ftView===view));
  }
  function showDetail(){
    const numbers=mode==='numbers'||mode==='themes';
    display('numbers-detail',numbers);display('freitext-details',mode==='text');display('aussagenverzeichnis',mode==='directory');
    display('detail-question',mode==='numbers');display('detail-theme',mode==='themes');
    const questionEl=byId(question),parent=questionEl?.closest?.('[data-detail-theme]');
    const num=byId('numbers-detail');if(num)num.dataset.mode=mode;
    for(const el of all('[data-detail-theme]'))el.hidden=mode==='themes'?el.id!==theme:el!==parent;
    for(const el of all('[data-theme-overview]'))el.hidden=mode!=='themes';
    for(const el of all('[data-detail-question]'))el.hidden=mode!=='numbers'||el.id!==question;
    for(const el of all('.question-details'))el.hidden=mode!=='numbers';
    if(mode==='numbers'){
      const d=questionEl?.closest?.('details');if(d)d.open=true;
    }
    const q=byId('detail-question');if(q)q.value=question;
    const t=byId('detail-theme');if(t)t.value=theme;
    const cases=all('[data-ft-case]');if(!cases.some(el=>el.dataset.ftCase===textCase))textCase=cases[0]?.dataset.ftCase||'';
    for(const el of cases)el.hidden=el.dataset.ftCase!==textCase;
    for(const link of all('[data-case-link]'))link.setAttribute('aria-current',String(link.dataset.caseLink===textCase));
    const select=byId('detail-text-question');if(select)select.value=textCase;
    for(const btn of all('[data-detail-mode]')){const on=btn.dataset.detailMode===mode;btn.classList.toggle('on',on);btn.setAttribute('aria-pressed',String(on));}
    requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')));
  }
  function switchPage(key) {
    if(!pages[key])return;
    page=key;
    Object.entries(pages).forEach(([name,el])=>el.hidden=name!==key);
    document.querySelectorAll('[data-page]').forEach(link=>{
      if(link.dataset.page===key)link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    });
    if(key==='detail')showDetail();
    if(key==='slides'){const el=byId('slides');if(el)el.open=true;}
    requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')));
  }
  window.reportShowPage=key=>{switchPage(key);window.scrollTo?.(0,0);};
  function navigate(hash) {
    if(!hash)return;
    let id;
    try{id=decodeURIComponent(hash.slice(1));}catch(_){return;}
    const target=byId(id);
    if(!target)return;
    if(pages.detail.contains(target)){
      const q=target.closest?.('[data-detail-question]'),t=target.closest?.('[data-detail-theme]'),f=target.closest?.('[data-ft-case]');
      if(q){mode='numbers';question=q.id;}
      else if(f){mode='text';textCase=f.dataset.ftCase;if(id.startsWith('freitext-list-')||target.hasAttribute('data-ft-record'))setTextView(f,'all');}
      else if(id==='aussagenverzeichnis'||target.closest?.('#aussagenverzeichnis'))mode='directory';
      else if(t){mode='themes';theme=t.id;}
      else if(id==='freitext-details')mode='text';
      switchPage('detail');
    }
    else if(pages.overview.contains(target))switchPage('overview');
    else if(pages.slides?.contains(target))switchPage('slides');
    for(let el=target;el;el=el.parentElement)if(el.tagName==='DETAILS')el.open=true;
    requestAnimationFrame(()=>target.scrollIntoView({block:'start'}));
  }
  document.addEventListener('click',ev=>{
    const link=ev.target.closest('a[href^="#"]');
    if(link){const d=byId('report-drawer');if(d?.open)d.close();navigate(link.hash);}
    const tab=ev.target.closest('[data-detail-mode]');if(tab){mode=tab.dataset.detailMode;switchPage('detail');}
    const view=ev.target.closest('[data-ft-view]');if(view)setTextView(view.closest('[data-ft-case]'),view.dataset.ftView);
    const drawer=ev.target.closest('[data-drawer]');
    if(drawer){
      const id=drawer.dataset.drawer,dialog=byId('report-drawer');
      for(const panel of all('.drawer-panel'))panel.hidden=panel.id!==id;
      byId('drawer-title').textContent=drawer.textContent.trim();if(!dialog.open)dialog.showModal();
    }
    if(ev.target.closest('[data-drawer-close]'))byId('report-drawer')?.close();
  });
  byId('detail-question')?.addEventListener('change',e=>{question=e.target.value;mode='numbers';showDetail();});
  byId('detail-theme')?.addEventListener('change',e=>{theme=e.target.value;mode='themes';showDetail();});
  byId('detail-text-question')?.addEventListener('change',e=>{textCase=e.target.value;mode='text';showDetail();});
  for(const section of all('[data-ft-case]'))setTextView(section,section.querySelector('details.ft-full-list')?.open?'all':'examples');
  const ftMeta=byId('show-ft-meta');
  function syncMeta(){if(ftMeta)document.body.classList.toggle('hide-ft-meta',!ftMeta.checked);}
  ftMeta?.addEventListener('change',syncMeta);
  const oe=byId('show-oe');
  function syncNumbers(){
    if(oe)document.body.classList.toggle('hide-oe',!oe.checked);
    for(const el of all('.screen-ci'))el.hidden=byId('show-ci')?.checked!==true;
    for(const el of all('[data-comparison-kind]'))el.hidden=byId('show-'+el.dataset.comparisonKind)?.checked===false;
  }
  for(const id of ['show-oe','show-ci','show-parent','show-total'])byId(id)?.addEventListener('change',syncNumbers);
  syncNumbers();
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
  window.reportLayoutState=()=>({page,mode,question,theme,textCase,ftMeta:ftMeta?.checked,
    textViews:Object.fromEntries(all('[data-ft-case]').map(el=>[el.dataset.ftCase,el.querySelector('details.ft-full-list')?.open?'all':'examples'])),
    starts:{...starts},columns:Object.fromEntries([...document.querySelectorAll('[data-overview-toggle]')].map(e=>[e.dataset.overviewToggle,e.checked]))});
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
    if(['numbers','text','directory','themes'].includes(state.mode))mode=state.mode;
    if(byId(state.question))question=state.question;
    if(byId(state.theme))theme=state.theme;
    if(typeof state.textCase==='string')textCase=state.textCase;
    if(ftMeta&&typeof state.ftMeta==='boolean'){ftMeta.checked=state.ftMeta;syncMeta();}
    for(const section of all('[data-ft-case]'))setTextView(section,state.textViews?.[section.dataset.ftCase]||'examples');
    if(pages[state.page])switchPage(state.page);
  };
  let participationWasOpen=false;
  window.addEventListener('beforeprint',()=>{Object.values(pages).forEach(el=>el.hidden=false);const d=document.querySelector('#participation details');if(d){participationWasOpen=d.open;d.open=true;}});
  window.addEventListener('afterprint',()=>{const d=document.querySelector('#participation details');if(d)d.open=participationWasOpen;switchPage(page);});
  switchPage('overview');
  if(location.hash)navigate(location.hash);
})();
