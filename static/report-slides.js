/* V5 offline composer. The exported deck is generated from an explicit,
   selected-only projection, never by cloning report HTML or embedding its data. */
(() => {
  'use strict';
  const esc=v=>String(v??'').replace(/[&<>"']/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]));
  const jsonSafe=v=>JSON.stringify(v).replace(/[<>&\u2028\u2029]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
  const fmt=(v,d=1)=>Number.isFinite(v)?new Intl.NumberFormat('de-CH',{minimumFractionDigits:d,maximumFractionDigits:d}).format(v):'–';
  const waveWindow=(waves,end,count=6)=>waves.slice(Math.max(0,Math.min(waves.length-1,end)-Math.max(1,Math.min(6,count))+1),Math.min(waves.length,end+1));
  const idFor=(fall,item)=>'statement:'+fall.id+':'+item.id;
  function catalog(data,ft,tables){
    const items=new Map(),add=(key,item)=>items.set(key,item);
    for(const [id,table] of Object.entries(tables))add(id,{type:'table',label:table.title,table});
    data.cards.forEach((card,i)=>{
      const scale=card.rows[0]?.type==='scale',label=card.label;
      add('q:'+i,{type:scale?'history':'choice',label:label+' · '+(scale?'Zeitverlauf':'Antwortoptionen'),card});
      if(scale&&(card.children?.length||card.comparisons?.length))add('oe:'+i,{type:'oe',label:label+' · OE-Vergleich',card});
    });
    for(const [i,theme] of (data.overviews||[]).entries()){
      const cards=theme.indices.map(j=>data.cards[j]);
      const label=theme.title||theme.theme;
      add('theme:'+i,{type:'theme',label:label+' · Themenüberblick',cards});
      add('theme-history:'+i,{type:'theme-history',label:label+' · Themenverlauf',cards});
      if(cards.some(c=>c.children?.length||c.comparisons?.length))add('theme-oe:'+i,{type:'theme-oe',label:label+' · Themenvergleich',cards});
    }
    for(const fall of ft?.faelle||[]){
      for(const [i,thought] of (fall.gedanken||[]).entries())add('thought:'+fall.id+':'+i,
        {type:'thought',label:fall.titel+' · Zusammenfassung '+(i+1),fall,thought});
      for(const item of fall.aussagen)add(idFor(fall,item),{type:'statement',label:fall.titel+' · '+item.text,fall,item});
    }
    return items;
  }
  const at=(card,w)=>card.rows.find(r=>r.wave===w);
  const value=(row,opt)=>row?.[opt.metric]??null;
  function point(row,label,opt){
    const v=value(row,opt);
    if(!Number.isFinite(v))return {label,v:null};
    const p={label,v,n:row.n,complete:!!row.complete_population};
    const ci=row[opt.metric==='top2'?'top2_ci95':'mean_ci95'];
    if(opt.ci&&Array.isArray(ci)&&ci.length===2&&ci.every(Number.isFinite))p.ci=[...ci];
    return p;
  }
  function limits(row,opt){
    return opt.metric==='top2'?{min:0,max:100,unit:'%',metric:'Zustimmung'+(row?.top_from!=null?' (ab '+row.top_from+')':'')}:
      {min:row?.minimum??1,max:row?.maximum??5,unit:'',metric:'Mittelwert'};
  }
  function comparables(card,w,opt){
    return (card.comparisons||[]).filter(c=>opt.comparisons).map(c=>({label:c.label,row:c.rows.find(r=>r.wave===w)}));
  }
  function seriesFor(card,waves,opt,data){
    const series=[{label:data.unit,points:waves.map(w=>point(at(card,w),w,opt))}];
    if(opt.comparisons)for(const c of card.comparisons||[])series.push({label:c.label,points:waves.map(w=>point(c.rows.find(r=>r.wave===w),w,{...opt,ci:false}))});
    return series;
  }
  function projectBlock(source,block,opt,data){
    if(block.type==='text')return {type:'text',title:block.title||'Eigener Text',text:block.text||''};
    if(!source)return null;
    const {type,card,fall,item,thought}=source, waves=waveWindow(data.selected,opt.end,opt.count),current=data.reference_wave||data.selected.at(-1);
    if(type==='table')return {type,title:source.table.title,rows:source.table.rows.map(row=>row.map(String))};
    if(type==='statement'){
      const meta=[];
      if(item.personen!=null)meta.push(item.personen+' '+(item.personen===1?'Person':'Personen'));
      if(item.herkunft?.length)meta.push('Herkunft: '+item.herkunft.join(', '));
      if(item.unterthema)meta.push('Unterthema: '+item.unterthema);
      if(item.fuehrung)meta.push('Angesprochene Führungsebene: '+item.fuehrung);
      return {type:'text',title:fall.titel,text:item.text,meta,kind:['Wunsch','Vorschlag'].includes(item.art)?item.art+' aus der Befragung':''};
    }
    if(type==='thought')return {type:'text',title:fall.titel,text:thought.text,kind:'Aus der Zusammenfassung'};
    if(type==='choice'){
      const w=waves.at(-1)||current,r=at(card,w);
      return {type:'bars',title:r?.wording||card.wording||card.label,subtitle:w+(r?' · n = '+r.n+(r.type==='choice_multiple'?' · Mehrfachnennungen möglich':''):''),min:0,max:100,unit:'%',metric:'Anteil',points:r?Object.entries(r.counts||{}).sort((a,b)=>b[1]-a[1]).map(([label,n])=>({label,v:100*n/r.n,count:n})):[]};
    }
    if(type==='history'){
      const metadata=waves.map(w=>at(card,w)).filter(Boolean);
      const r=metadata.at(-1),axis=limits(r,opt);
      // A changed scale cannot be plotted on the same axis; leave it as a gap.
      const same=row=>row&&r&&row.minimum===r.minimum&&row.maximum===r.maximum&&(opt.metric!=='top2'||(row.top_from??4)===(r.top_from??4));
      const series=seriesFor(card,waves,opt,data);
      for(const s of series)s.points.forEach((p,i)=>{
        const row=at(card,waves[i]),prev=i?at(card,waves[i-1]):null;
        if(!same(row))s.points[i]={label:waves[i],v:null};
        else if(prev&&prev.wording!==row.wording)p.changed=true;
      });
      return {type:'line',title:r?.wording||card.wording||card.label,subtitle:axis.metric,...axis,series,
        changed:metadata.some(row=>row.wording!==r?.wording),incompatible:metadata.some(row=>!same(row))};
    }
    if(type==='oe'){
      const r=at(card,current),axis=limits(r,opt);
      return {type:'bars',title:r?.wording||card.wording||card.label,subtitle:'OE-Vergleich · '+current+' · '+axis.metric,...axis,
        points:[point(r,data.unit,opt),...(card.children||[]).filter(row=>row.wave===current).map(row=>point(row,row.unit,opt)),...comparables(card,current,opt).map(c=>point(c.row,c.label,{...opt,ci:false}))]};
    }
    const cards=source.cards;
    if(type==='theme'){
      const rows=cards.map(c=>at(c,current)),axis=limits(rows.find(Boolean),opt);
      return {type:'bars',title:source.label,subtitle:current+' · '+axis.metric,...axis,points:cards.map((c,i)=>point(rows[i],rows[i]?.label||c.label,opt))};
    }
    const cols=type==='theme-history'?waves.map(w=>({kind:'wave',label:w})):
      [{kind:'self',label:data.unit},...[...new Set(cards.flatMap(c=>(c.children||[]).filter(r=>r.wave===current).map(r=>r.unit)))].map(label=>({kind:'child',label})),
        ...[...new Map((opt.comparisons?cards.flatMap(c=>c.comparisons||[]):[]).map(x=>[x.kind||x.label,x])).values()].map(x=>({kind:'comparison',key:x.kind||x.label,label:x.label}))];
    const rows=[['Frage',...cols.map(c=>c.label)]];
    for(const c of cards)rows.push([c.label,...cols.map(col=>{
      const r=col.kind==='wave'?at(c,col.label):col.kind==='self'?at(c,current):col.kind==='child'?(c.children||[]).find(r=>r.unit===col.label&&r.wave===current):(c.comparisons||[]).find(x=>(x.kind||x.label)===col.key)?.rows.find(r=>r.wave===current);
      const ref=type==='theme-history'?waves.map(w=>at(c,w)).filter(Boolean).at(-1):at(c,current);
      if(!r||!ref||r.minimum!==ref.minimum||r.maximum!==ref.maximum||(opt.metric==='top2'&&(r.top_from??4)!==(ref.top_from??4)))return '–';
      return Number.isFinite(value(r,opt))?fmt(value(r,opt),opt.metric==='top2'?1:2)+(opt.metric==='top2'?' %':'')+(r.complete_population?'*':'')+' · n='+r.n:'–';
    })]);
    return {type:'table',title:source.label,rows};
  }
  function projectSlide(slide,items,data){
    const end=Number.isInteger(slide.end)?Math.max(0,Math.min(data.selected.length-1,slide.end)):data.selected.length-1;
    const opt={metric:slide.metric==='mean'?'mean':'top2',ci:slide.ci===true,comparisons:slide.comparisons===true,end,count:Number.isInteger(slide.count)?Math.max(1,Math.min(6,slide.count)):6};
    return {title:slide.title||'Ergebnisse',blocks:slide.blocks.map(b=>projectBlock(items.get(b.id),b,opt,data)).filter(Boolean)};
  }
  const valText=(p,b)=>fmt(p.v,b.unit==='%'?1:2)+(b.unit?' '+b.unit:'')+(p.complete?'*':'');
  const pointMeta=p=>[p.n!=null?'n = '+p.n:'',p.count!=null?'Anzahl: '+p.count:''].filter(Boolean).join(' · ');
  const hasCI=b=>(b.points||b.series?.[0]?.points||[]).some(p=>p.ci);
  function bars(b){
    const percentage=v=>Math.max(0,Math.min(100,100*(v-b.min)/(b.max-b.min||1)));
    return b.points.length?'<div class="slide-bars">'+b.points.map(p=>'<div class="slide-bar-row"><div>'+esc(p.label)+'<small>'+esc(pointMeta(p))+'</small></div><div class="slide-track">'+(p.v==null?'':'<span class="slide-bar" style="width:'+percentage(p.v)+'%"></span>'+(p.ci?'<span class="slide-ci" style="left:'+percentage(p.ci[0])+'%;width:'+Math.max(0,percentage(p.ci[1])-percentage(p.ci[0]))+'%"></span>':''))+'</div><strong>'+esc(p.v==null?'–':valText(p,b))+'</strong></div>').join('')+'</div>':'<p>Kein ausweisbares Ergebnis.</p>';
  }
  function line(b){
    const n=b.series[0]?.points.length||0;if(!n)return '<p>Kein ausweisbares Ergebnis.</p>';
    const W=680,H=255,x=i=>n===1?W/2:65+i*(W-130)/(n-1),y=v=>205-165*(v-b.min)/(b.max-b.min||1);
    const colors=['#0070b4','#984e17','#6a568b','#536d7b'];
    let svg='<svg class="slide-line" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(b.subtitle)+'">';
    for(let t=0;t<=4;t++){const v=b.min+t*(b.max-b.min)/4;svg+='<line x1="45" x2="635" y1="'+y(v)+'" y2="'+y(v)+'" stroke="#dce4eb"/><text x="40" y="'+(y(v)+4)+'" text-anchor="end">'+esc(fmt(v,b.unit==='%'?0:1))+'</text>';}
    b.series.forEach((s,k)=>{const color=colors[k%colors.length];s.points.forEach((p,i)=>{
      if(p.v==null)return;const cx=x(i),cy=y(p.v),prev=s.points[i-1];
      if(prev?.v!=null)svg+='<line x1="'+x(i-1)+'" y1="'+y(prev.v)+'" x2="'+cx+'" y2="'+cy+'" stroke="'+color+'" stroke-width="2"'+(k||p.changed?' stroke-dasharray="5 4"':'')+'/>';
      if(p.ci){const lo=y(p.ci[0]),hi=y(p.ci[1]);svg+='<path d="M '+(cx-5)+' '+lo+' h 10 M '+cx+' '+lo+' V '+hi+' M '+(cx-5)+' '+hi+' h 10" fill="none" stroke="#243746"/>';}
      svg+='<circle cx="'+cx+'" cy="'+cy+'" r="4" fill="'+color+'"><title>'+esc(s.label+' · '+p.label+' · '+valText(p,b)+' · '+pointMeta(p))+'</title></circle>';
      if(!k)svg+='<text x="'+cx+'" y="'+Math.max(15,(p.ci?y(p.ci[1]):cy)-12)+'" text-anchor="middle" font-weight="bold">'+esc(valText(p,b))+'</text>';
    });});
    b.series[0].points.forEach((p,i)=>{svg+='<text x="'+x(i)+'" y="226" text-anchor="middle">'+esc(p.label)+'</text><text x="'+x(i)+'" y="243" text-anchor="middle">'+esc(pointMeta(p))+'</text>';});
    svg+='</svg>';
    if(b.series.length>1)svg+='<div class="slide-legend">'+b.series.map((s,k)=>'<span style="color:'+colors[k%colors.length]+'">'+esc(s.label)+'</span>').join('')+'</div>';
    if(b.changed)svg+='<small>Fragewortlaut hat sich im Zeitfenster geändert.</small>';
    if(b.incompatible)svg+='<small>Nicht vergleichbare Skalenwerte ausgelassen.</small>';
    return svg;
  }
  function blockHTML(b){
    const title='<h2>'+esc(b.title)+'</h2>',sub=b.subtitle?'<p class="slide-caption">'+esc(b.subtitle)+'</p>':'';
    let body='';
    if(b.type==='text')body=(b.kind?'<strong class="slide-kind">'+esc(b.kind)+'</strong>':'')+'<p class="slide-text">'+esc(b.text)+'</p>'+(b.meta?.length?'<p class="slide-caption">'+b.meta.map(esc).join(' · ')+'</p>':'');
    else if(b.type==='bars')body=bars(b);
    else if(b.type==='line')body=line(b);
    else if(b.type==='table')body='<div class="slide-table"><table>'+b.rows.map((row,i)=>'<tr>'+row.map(c=>i===0?'<th>'+esc(c)+'</th>':'<td>'+esc(c)+'</td>').join('')+'</tr>').join('')+'</table></div>';
    if(hasCI(b))body+='<small class="slide-caption">95%-Konfidenzintervalle, modellbasiert; Nichtteilnahme nicht abgebildet.</small>';
    if((b.points||b.series?.[0]?.points||[]).some(p=>p.complete))body+='<small class="slide-caption">* Vollerhebung</small>';
    return '<article class="slide-block">'+title+sub+body+'</article>';
  }
  function slideHTML(slide){return '<h1>'+esc(slide.title)+'</h1><div class="slide-blocks">'+slide.blocks.map(blockHTML).join('')+'</div>';}
  const deckCSS='*{box-sizing:border-box}body{margin:0;font:18px/1.4 Arial,sans-serif;background:#182530;color:#141414} .deck-nav{display:flex;gap:12px;align-items:center;justify-content:center;padding:12px;flex-wrap:wrap;color:white} .deck-nav button,.deck-nav select{background:white;border:1px solid #b8c6d0;border-radius:5px;padding:9px;font:inherit;color:#172c3b} .deck-stage{width:min(96vw,calc(86vh * 16 / 9));height:min(86vh,calc(96vw * 9 / 16));margin:auto;background:white;overflow:auto;padding:3%;border-top:8px solid #0070b4;border-radius:0} .deck-stage[hidden]{display:none} .deck-stage>h1{font:900 clamp(20px,3vw,40px)/1.15 Arial Black,Arial,sans-serif;margin:0 0 18px;border-bottom:3px solid #0070b4;padding-bottom:12px} .slide-blocks{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:14px;align-items:start} .slide-block{min-width:0;margin:0;padding:8px;overflow-wrap:anywhere} .slide-block h2{font:900 1.15em/1.2 Arial Black,Arial,sans-serif;margin:0 0 8px;color:#111} .slide-caption,.slide-block small{font-size:.76em;color:#465763;display:block;margin:3px 0} .slide-kind{color:#005b92;font-size:.85em} .slide-text{white-space:pre-wrap;margin:8px 0;line-height:1.45} .slide-bars{display:grid;gap:7px} .slide-bar-row{display:grid;grid-template-columns:minmax(80px,1.2fr) minmax(45px,1fr) auto;gap:8px;align-items:center;font-size:.85em} .slide-track{height:12px;background:#e5edf2;position:relative} .slide-bar{height:100%;background:#0070b4;display:block;border-radius:2px} .slide-ci{position:absolute;height:2px;background:#243746;top:5px;border-left:1px solid;border-right:1px solid} .slide-ci:before,.slide-ci:after{content:"";position:absolute;width:1px;height:10px;top:-4px;background:#243746}.slide-ci:after{right:0} .slide-line{width:100%;font:12px Arial,sans-serif;color:#243746} .slide-legend{display:flex;gap:10px;font-size:.78em;flex-wrap:wrap} .slide-table{overflow:auto} .slide-block table{border-collapse:collapse;width:100%;font-size:.8em;margin:0} .slide-block th,.slide-block td{padding:7px;text-align:left;border-bottom:1px solid #dce4eb} .slide-block th{background:#eef3f6} @media print{body{background:white}.deck-nav{display:none}.deck-stage,.deck-stage[hidden]{display:block;width:100%;height:auto;min-height:90vh;break-after:page;overflow:visible;border-radius:0}}';
  function deckDocument(slides,meta){
    const title=meta.project+' · '+meta.unit+' · '+meta.wave;
    const nav='<nav class="deck-nav"><button id="prev">‹ Zurück</button><select id="jump" aria-label="Folie">'+slides.map((s,i)=>'<option value="'+i+'">'+(i+1)+' · '+esc(s.title)+'</option>').join('')+'</select><button id="next">Weiter ›</button><button id="full">Vollbild</button><span id="count" aria-live="polite"></span></nav>';
    const contents=slides.map((s,i)=>'<section class="deck-stage"'+(i?' hidden':'')+'><p class="slide-caption">'+esc(title)+'</p>'+slideHTML(s)+'</section>').join('');
    const navJS="(()=>{const slides=[...document.querySelectorAll('.deck-stage')],jump=document.getElementById('jump'),prev=document.getElementById('prev'),next=document.getElementById('next');let n=0;function show(i){n=Math.min(slides.length-1,Math.max(0,i));slides.forEach((s,j)=>s.hidden=j!==n);slides[n].scrollTop=0;jump.value=n;prev.disabled=n===0;next.disabled=n===slides.length-1;document.getElementById('count').textContent=(n+1)+' / '+slides.length;}prev.onclick=()=>show(n-1);next.onclick=()=>show(n+1);jump.onchange=()=>show(Number(jump.value));document.getElementById('full').onclick=()=>{if(document.fullscreenElement)document.exitFullscreen?.();else document.documentElement.requestFullscreen?.();};document.addEventListener('keydown',e=>{if(e.target.tagName==='SELECT'||(e.target.tagName==='BUTTON'&&e.key===' '))return;if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();show(n+1);}if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();show(n-1);}});show(0);})();";
    return '<!doctype html><html lang="de-CH"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(title)+'</title><style>'+deckCSS+'</style><body>'+nav+contents+'<script>'+navJS+'</scr'+'ipt></body></html>';
  }
  if(typeof module!=='undefined'&&module.exports){module.exports={catalog,projectSlide,slideHTML,deckDocument,waveWindow,jsonSafe,esc};return;}
  // Report-only editor is defined below.
  const byId=id=>document.getElementById(id);
  const data=JSON.parse(byId('chart-data').textContent);
  const ft=byId('ft-report-data')?JSON.parse(byId('ft-report-data').textContent):null;
  const tables={};
  const text=el=>el?.innerText?.trim()||el?.textContent?.trim()||'';
  // Participation uses the already suppressed rendered table cells, not underlying counts.
  [...document.querySelectorAll('#participation table')].forEach((table,i)=>{
    tables['participation:'+i]={title:i?'Direktunterstellte Einheiten · '+data.reference_wave:'Teilnahme und Rücklauf',rows:[...table.rows].map(r=>[...r.cells].map(text))};
  });
  const items=catalog(data,ft,tables);
  for(const id of ['key-findings','next-steps']){
    const el=byId(id);if(el)items.set('note:'+id,{type:'note',label:text(el.querySelector('h2')),text:text(el.querySelector('p'))});
  }
  // Editorial text is only added if explicitly selected; convert it to a text block.
  function makeBlock(id){
    const source=items.get(id);
    return source?.type==='note'?{type:'text',title:source.label,text:source.text}:{type:'source',id};
  }
  const meta={project:data.project,unit:data.unit,wave:data.reference_wave};
  const stateEl=byId('report-workcopy-state');
  let saved={};
  try{saved=JSON.parse(stateEl.textContent)||{};}catch(_){}
  const newSlide=()=>({title:'Ergebnisse',metric:byId('report-metric')?.value||'top2',ci:byId('show-ci')?.checked===true,comparisons:false,end:data.selected.length-1,count:6,blocks:[]});
  function cleanSlide(s){
    const a=newSlide();if(!s||typeof s!=='object')return a;
    a.title=typeof s.title==='string'?s.title:'Ergebnisse';
    a.metric=s.metric==='mean'?'mean':'top2';a.ci=s.ci===true;a.comparisons=s.comparisons===true;
    a.end=Number.isInteger(s.end)?Math.max(0,Math.min(data.selected.length-1,s.end)):a.end;
    a.count=Number.isInteger(s.count)?Math.max(1,Math.min(6,s.count)):6;
    a.blocks=Array.isArray(s.blocks)?s.blocks.filter(b=>b&&(b.type==='text'||items.has(b.id))).map(b=>b.type==='text'?{type:'text',title:String(b.title??''),text:String(b.text??'')}:{type:'source',id:b.id}):[];
    return a;
  }
  let slides=Array.isArray(saved.slides)&&saved.slides.length?saved.slides.map(cleanSlide):[newSlide()];
  let active=Math.max(0,Math.min(slides.length-1,Number(saved.active)||0));
  const select=byId('slides-catalog'),list=byId('slides-list'),blocks=byId('slides-blocks'),preview=byId('slides-preview');
  const controlIds=['slides-title','slides-metric','slides-ci','slides-comparisons','slides-end','slides-count'];
  function button(label,action,disabled=false){
    const el=document.createElement('button');el.type='button';el.textContent=label;el.disabled=disabled;el.addEventListener('click',action);return el;
  }
  function option(value,label){const e=document.createElement('option');e.value=value;e.textContent=label;return e;}
  function updateCatalog(){
    const needle=byId('slides-search').value.toLocaleLowerCase('de-CH').trim(),previous=select.value;
    select.replaceChildren(...[...items.entries()].filter(([id,s])=>!needle||s.label.toLocaleLowerCase('de-CH').includes(needle)).map(([id,s])=>option(id,s.label.length>220?s.label.slice(0,217)+'…':s.label)));
    if([...select.options].some(o=>o.value===previous))select.value=previous;
    byId('slides-add').disabled=!select.value;
  }
  byId('slides-end').replaceChildren(...data.selected.map((w,i)=>option(i,w)));
  function swap(arr,i,j){if(j<0||j>=arr.length)return;[arr[i],arr[j]]=[arr[j],arr[i]];}
  const current=()=>slides[active];
  const status=message=>{byId('slides-status').textContent=message;};
  function syncPickButtons(){
    const ids=new Set(slides.flatMap(s=>s.blocks.map(b=>b.id).filter(Boolean)));
    document.querySelectorAll('[data-slide-add]').forEach(el=>{
      if(!el.dataset.originalLabel)el.dataset.originalLabel=el.textContent;
      const selected=ids.has(el.dataset.slideAdd);
      el.textContent=selected?'✓ Ausgewählt':el.dataset.originalLabel;
      el.classList.toggle('chosen',selected);el.setAttribute('aria-pressed',String(selected));
    });
  }
  window.reportSyncSlideButtons=syncPickButtons;
  function renderPreview(){
    syncPickButtons();
    const s=projectSlide(current(),items,data);
    preview.srcdoc=deckDocument([s],meta);
    byId('slides-export').disabled=!slides.some(s=>s.blocks.length);
    if(byId('slides-present'))byId('slides-present').disabled=!slides.some(s=>s.blocks.length);
    const count=byId('deck-count');if(count)count.textContent=' · '+slides.filter(s=>s.blocks.length).length;
    byId('slides-window').textContent=waveWindow(data.selected,current().end,current().count).join(' · ');
  }
  let previewTimer;
  function schedulePreview(){clearTimeout(previewTimer);previewTimer=setTimeout(renderPreview,120);}
  function render(){
    const slide=current();
    list.replaceChildren(...slides.map((s,i)=>{
      const row=document.createElement('div');row.className='slides-list-row';
      const choose=button((i+1)+' · '+s.title,()=>{active=i;render();});
      if(i===active)choose.setAttribute('aria-current','true');
      row.append(choose,button('↑',()=>{swap(slides,i,i-1);active=i-1;render();},i===0),button('↓',()=>{swap(slides,i,i+1);active=i+1;render();},i===slides.length-1),
        button('Entfernen',()=>{slides.splice(i,1);if(!slides.length)slides=[newSlide()];if(i<active)active--;active=Math.min(active,slides.length-1);render();},slides.length===1&&s.blocks.length===0));
      return row;
    }));
    byId('slides-title').value=slide.title;byId('slides-metric').value=slide.metric;byId('slides-ci').checked=slide.ci;byId('slides-comparisons').checked=slide.comparisons;byId('slides-end').value=slide.end;byId('slides-count').value=slide.count;
    blocks.replaceChildren(...slide.blocks.map((b,i)=>{
      const row=document.createElement('div');row.className='slides-block-row';
      const label=document.createElement('strong');label.textContent=b.type==='text'?'Eigener Text':items.get(b.id)?.label||'Inhalt';
      const actions=document.createElement('div');actions.append(button('↑',()=>{swap(slide.blocks,i,i-1);render();},i===0),button('↓',()=>{swap(slide.blocks,i,i+1);render();},i===slide.blocks.length-1),button('Entfernen',()=>{slide.blocks.splice(i,1);render();}));
      row.append(label,actions);
      if(b.type==='text'){
        const title=document.createElement('input');title.type='text';title.value=b.title;title.placeholder='Zwischentitel';title.setAttribute('aria-label','Zwischentitel');
        const body=document.createElement('textarea');body.value=b.text;body.rows=4;body.placeholder='Eigener Text';body.setAttribute('aria-label','Eigener Text');
        title.addEventListener('input',()=>{b.title=title.value;schedulePreview();});body.addEventListener('input',()=>{b.text=body.value;schedulePreview();});
        row.append(title,body);
      }
      return row;
    }));
    if(!slide.blocks.length){const p=document.createElement('p');p.textContent='Wähle einen Inhalt oder ergänze einen eigenen Text.';blocks.append(p);}
    renderPreview();
  }
  function add(id){
    if(!items.has(id))return;
    if(!current().blocks.length&&current().title==='Ergebnisse'){
      const source=items.get(id);current().title=source.fall?.titel||source.card?.label||source.label;
    }
    current().blocks.push(makeBlock(id));render();
    status('Inhalt zur aktuellen Folie hinzugefügt.');
  }
  byId('slides-add').addEventListener('click',()=>add(select.value));
  byId('slides-search').addEventListener('input',updateCatalog);
  byId('slides-new').addEventListener('click',()=>{slides.push(newSlide());active=slides.length-1;render();});
  byId('slides-text').addEventListener('click',()=>{current().blocks.push({type:'text',title:'',text:''});render();});
  const marked=byId('slides-marked');
  if(marked)marked.addEventListener('click',()=>{
    const ids=(window.reportFreetextSelection?.()||[]).map(id=>'statement:'+id).filter(id=>items.has(id));
    for(const id of ids)if(!current().blocks.some(b=>b.id===id))current().blocks.push(makeBlock(id));
    render();status(ids.length?'Vorgemerkte Aussagen übernommen.':'Keine Aussagen vorgemerkt.');
  });
  byId('slides-title').addEventListener('input',()=>{current().title=byId('slides-title').value;schedulePreview();});
  for(const id of controlIds)byId(id).addEventListener('change',()=>{
    const s=current();s.title=byId('slides-title').value;s.metric=byId('slides-metric').value;s.ci=byId('slides-ci').checked;s.comparisons=byId('slides-comparisons').checked;s.end=Number(byId('slides-end').value);s.count=Number(byId('slides-count').value);render();
  });
  const picker=byId('slide-pick');
  byId('slide-pick-close')?.addEventListener('click',()=>picker.close());
  let messageTimer;
  function notify(message){
    const el=byId('msg');if(!el)return;
    el.textContent=message;clearTimeout(messageTimer);messageTimer=setTimeout(()=>el.textContent='',3200);
  }
  function pick(id){
    if(!items.has(id))return;
    const previous=slides.findIndex(s=>s.blocks.some(b=>b.id===id));
    if(previous>=0){active=previous;render();window.reportShowPage?.('slides');return;}
    const occupied=slides.some(s=>s.blocks.length);
    if(!occupied){add(id);notify('Auf Folie 1 übernommen');return;}
    if(!picker){add(id);return;}
    byId('slide-pick-label').textContent=items.get(id).label;
    const choice=(label,action,primary=false)=>{const b=button(label,()=>{picker.close();action();notify('Auf Folie '+(active+1)+' übernommen');});b.className='dest'+(primary?' primary':'');return b;};
    const destinations=[choice('Neue Folie',()=>{slides.push(newSlide());active=slides.length-1;add(id);},true)];
    for(const [i,s] of slides.entries())destinations.push(choice((i+1)+' · '+s.title,()=>{active=i;add(id);}));
    byId('slide-pick-choices').replaceChildren(...destinations);
    picker.showModal();
  }
  document.addEventListener('click',event=>{
    const el=event.target.closest('[data-slide-add]');if(!el)return;
    pick(el.dataset.slideAdd);
  });
  function download(content,suffix){
    const name=(data.filename||'Puls_Bericht.html').replace(/\.html$/i,'')+'_'+suffix+'.html';
    const url=URL.createObjectURL(new Blob([content],{type:'text/html;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1500);
  }
  byId('slides-present')?.addEventListener('click',()=>{
    const selected=slides.filter(s=>s.blocks.length).map(s=>projectSlide(s,items,data));
    if(!selected.length)return;
    const url=URL.createObjectURL(new Blob([deckDocument(selected,meta)],{type:'text/html;charset=utf-8'}));
    const win=window.open(url,'_blank');if(!win)notify('Vorschau konnte nicht geöffnet werden. Bitte Präsentation exportieren.');
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  });
  byId('slides-export').addEventListener('click',()=>{
    const selected=slides.filter(s=>s.blocks.length).map(s=>projectSlide(s,items,data));
    if(!selected.length)return;
    download(deckDocument(selected,meta),'Praesentation');status('Präsentation mit '+selected.length+' Folien erstellt.');
  });
  function capture(){
    const viewControls=['report-metric','show-ci','show-parent','show-total','show-comparisons','show-oe'].flatMap(id=>{
      const e=byId(id);return e?[[id,e.type==='checkbox'?e.checked:e.value]]:[];
    });
    return {version:1,slides,active,view:Object.fromEntries(viewControls),layout:window.reportLayoutState?.(),freetext:window.reportFreetextState?.(),
      chartVisibility:window.reportChartVisibility?.(),details:[...document.querySelectorAll('details[id]')].map(d=>[d.id,d.open]),catalogSearch:byId('slides-search').value};
  }
  function workcopy(){
    const state=capture(),clone=document.documentElement.cloneNode(true),get=id=>clone.querySelector('#'+id);
    get('report-workcopy-state').textContent=jsonSafe(state);
    clone.querySelector('body').dataset.autoZip='false';
    get('report-app-back')?.remove();
    for(const dialog of clone.querySelectorAll('dialog'))dialog.removeAttribute('open');
    get('slide-pick-choices')?.replaceChildren();
    if(get('msg'))get('msg').textContent='';
    for(const id of ['slides-list','slides-blocks','slides-catalog','slides-end','ft-directory-results'])get(id)?.replaceChildren();
    get('slides-preview')?.removeAttribute('srcdoc');
    for(const id of ['ft-result-count','ft-selected-count','ft-page','slides-status','export-status'])if(get(id))get(id).textContent='';
    clone.querySelectorAll('[data-ft-filter]').forEach(el=>{
      if(['art','frage','thema','unterthema','herkunft','fuehrung'].includes(el.dataset.ftFilter))while(el.options.length>1)el.remove(1);
    });
    clone.querySelectorAll('[data-spark]').forEach(el=>el.replaceChildren());
    clone.querySelectorAll('canvas').forEach(el=>{el.removeAttribute('style');el.removeAttribute('width');el.removeAttribute('height');});
    clone.querySelectorAll('.print-chart-image').forEach(el=>el.remove());
    clone.querySelectorAll('.print-chart-ready,.print-hide').forEach(el=>el.classList.remove('print-chart-ready','print-hide'));
    return '<!doctype html>\n'+clone.outerHTML;
  }
  byId('report-save').addEventListener('click',()=>{download(workcopy(),'Arbeitskopie');status('Arbeitskopie gespeichert. Sie enthält den vollständigen freigegebenen Bericht.');byId('report-drawer')?.close();notify('Arbeitskopie gespeichert');});
  // Restore the settings only in this document, never by looking up another report.
  for(const [id,v] of Object.entries(saved.view||{})){
    if(!['report-metric','show-ci','show-parent','show-total','show-comparisons','show-oe'].includes(id))continue;
    const el=byId(id);if(!el)continue;
    if(el.type==='checkbox')el.checked=v===true;else if(['mean','top2'].includes(v))el.value=v;
    el.dispatchEvent(new Event('change',{bubbles:true}));
  }
  if(saved.layout)window.restoreReportLayout?.(saved.layout);
  if(saved.freetext)window.restoreReportFreetext?.(saved.freetext);
  if(saved.chartVisibility)window.restoreReportChartVisibility?.(saved.chartVisibility);
  for(const [id,open] of saved.details||[]){const el=byId(id);if(el?.tagName==='DETAILS')el.open=open===true;}
  byId('slides-search').value=typeof saved.catalogSearch==='string'?saved.catalogSearch:'';
  updateCatalog();render();
})();
