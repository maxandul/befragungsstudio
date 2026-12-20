'use strict';
const source=JSON.parse(document.getElementById('chart-data').textContent),all=[model(source)],root=document.getElementById('app'),$=s=>document.querySelector(s);
function model(p){
 const date=p.reference_wave, waves=p.selected, groups=p.groups;
 const data=p.cards.map(c=>{
  const ref=c.rows.find(r=>r.wave===date);
  const missing=wave=>({wave,label:c.label,wording:c.wording,theme:c.theme,type:c.rows[0].type,n:null,mean:null,top2:null,counts:{}});
  const compatible=r=>!ref||r.type!=='scale'||['minimum','maximum','top_from'].every(k=>r[k]===ref[k]);
  const history=waves.map(w=>{const r=c.rows.find(r=>r.wave===w);return r&&compatible(r)?{...r,counts:r.counts||{}}:missing(w)});
  const o=[...c.children,...c.comparisons.flatMap(x=>x.rows.filter(r=>r.wave===date).map(r=>({...r,unit:x.label})))].filter(r=>r.type==='scale'&&r.top2!=null&&compatible(r));
  return {h:history,o};
 });
 const sections=(p.freitext?.faelle||[]).map(c=>({
  kind:c.typ==='Frage'?'Frage':'Eigenständiges Thema',title:c.titel,question:c.skalenfrage||'',people:c.personen,total:c.anzahl,
  mode:c.ansicht==='Bottom-up'?'bottom':c.ansicht==='Zusammenfassung'?'all':'list',
  main:(c.hauptansicht||[]).map(e=>({kind:e.art,index:e.art==='Synthese'?(c.gedanken||[]).findIndex(t=>t.id===e.id):c.aussagen.findIndex(r=>r.id===e.id)})),
  rows:c.aussagen.map(r=>({text:r.text,kind:r.art,group:r.unterthema||'',target:r.fuehrung||'',origin:(r.herkunft||[]).join(', '),people:r.personen,example:(c.beispiele||[]).includes(r.id)})),
  thoughts:(c.gedanken||[]).map(t=>({text:t.text,people:t.personen,origin:(t.herkunft||[]).join(', '),refs:t.aussagen.map(id=>c.aussagen.findIndex(r=>r.id===id)).filter(i=>i>=0)})), card:c.skalenkarte
 }));
 const jump={};sections.forEach((c,i)=>{if(/^q[0-9]+$/.test(c.card||'')){let j=Number(c.card.slice(1))-1;(jump[j]??=[]).push(i)}});
 return {bottom:p.freitext?.format===5,unit:p.unit,title:p.project,date,groups,data,sections,jump,start:groups.flatMap(g=>g.scale.concat(g.mc))[0]??0,participation:p.participation};
}
const h=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const B=(txt,code,c='',attr='')=>`<button type="button" class="${c}" onclick="${code}" ${attr}>${txt}</button>`;
if(!String.prototype.replaceAll)String.prototype.replaceAll=function(a,b){return this.split(a).join(b)}
const blank=c=>({page:'home',deck:[],filter:fresh(),localKinds:[],section:0,full:false,meta:true,group:true,dirty:false,back:'home',query:'',part:'',q:c.start,mode:'num',avg:true,n:true,hist:true,delta:true,oe:true,ci:false,windows:{},chartSlides:{},brief:false,scroll:0,editing:0});
const states=all.map(blank);if(source.saved)states[0]=source.saved;
let current=0,S=states[0],C=all[0],pos=0,timer;
const isExample=(s,r)=>s.mode==='sample'||s.mode==='all'&&!!r.example;
const label=s=>s.mode==='bottom'?(s.thoughts.length?'Ausgewählte Aussagen und Zusammenfassungen':'Aussagen') :s.mode==='list'?'Alle Aussagen':s.mode==='sample'?'Zusammenfassung und '+s.rows.length+' Beispiele':'Zusammenfassung, Beispiele und alle Aussagen';
const type=r=>`<span class="kind ${/Vorschlag|Wunsch/.test(r.kind)?'suggest':''}">${h(['Wunsch','Vorschlag'].includes(r.kind)?r.kind+' aus der Befragung':r.kind)}</span>`;
function notify(m){let a=$('#msg');if(!a)return;clearTimeout(timer);a.textContent=m;timer=setTimeout(()=>a.textContent='',3200)}
function header(){
 $('nav').innerHTML=`<strong class="brand">Puls ${h(C.unit)}</strong>${B('Überblick',"go('home')",'nav '+(S.page==='home'?'on':''))}${B('Vertiefung',"go('detail')",'nav '+(S.page==='detail'?'on':''))}<div class="grow"></div>${B('Ansicht','drawer(0)','link')}${B('Lesehilfe','drawer(1)','link')}${B('Speichern'+(S.dirty?' *':''),'drawer(2)')}${B('Folien · '+S.deck.length,"go('deck')",'primary')}`
}
function go(page){
 if(S.page==='home')S.scroll=page==='home'?0:scrollY;
 if(page==='deck'&&S.page!=='deck')S.back=S.page;
 S.page=page;render();scrollTo(0,page==='home'?S.scroll:0)
}
function openItem(i){S.localKinds=[];S.section=i;S.full=false;S.query=S.part='';S.mode='text';go('detail')}
function number(i){S.q=i;S.mode='num';go('detail')}
function switchCase(i){current=i;S=states[i];C=all[i];render();scrollTo(0,0)}
function render(){
 document.body.className='';root.innerHTML='<header><nav class="wide row"></nav></header><main></main><dialog id="drawer"></dialog><div role="status" id="msg"></div>';
 header();$('main').innerHTML=S.page==='home'?home():S.page==='detail'?detail():deck();if(S.page==='detail'&&S.mode==='text')rows();if(S.page==='detail'&&S.mode==='dir')results();if(S.page==='deck')scaleFrames()
}
const inDeck=key=>S.deck.some(p=>p.keys.includes(key));
function plus(key){let yes=inDeck(key);return B(yes?'✓ Ausgewählt':'+ Folie',"pick('"+key+"')",'add '+(yes?'chosen':''),'data-key="'+key+'"')}
function mark(){S.dirty=true;header()}
function drawer(k){
 const a=$('#drawer'),options={avg:'Mittelwert im Überblick',n:'Gültige Antworten im Überblick',...(hasHistory()?{hist:'Verlaufslinien im Überblick',delta:'Veränderung zur vorherigen Welle'}:{}),...(C.data.some(x=>x.o.length)?{oe:'OE-Vergleich in der Vertiefung'}:{}),ci:'95%-Intervall der Zustimmung in der Vertiefung',...(C.sections.length?{brief:'Vorhandene Zusammenfassungen im Überblick',meta:'Personenzahl und Herkunft bei Aussagen',group:'Vollständige Listen nach Unterthema gliedern'}:{})};
 a.innerHTML=`<div class="row split"><h2>${['Ansicht','Lesehilfe','Speichern'][k]}</h2>${B('Schliessen',"$('#drawer').close()",'link')}</div>`+[
 Object.entries(options).map(([id,n])=>`${id==='avg'?'<h3>Zahlen</h3>':id==='brief'?'<h3>Textantworten</h3>':''}<label><input type="checkbox" ${S[id]?'checked':''} onchange="config('${id}',this.checked)"> ${n}</label>`).join('')+'<p class="hint">Die Einstellungen gelten für diesen Bericht. Bei einem Zeitverlauf übernimmt die Folie den gewählten Ausschnitt und die Einstellung für die Intervalle. Beides kannst du auf der Folie separat anpassen.</p>',
 `<h3>Wer zählt mit?</h3><p>Die Leitung der ausgewerteten Einheit bleibt ausgeschlossen. n bezeichnet gültige Antworten je Frage. Enthaltungen zählen nicht dazu. Für ein Gruppenergebnis sind mindestens fünf gültige Antworten nötig.</p><h3>Wie lese ich die Zahlen?</h3><p>Die Zustimmung umfasst die Werte 4 und 5 der Skala von 1 bis 5. Ø ist der Mittelwert. Veränderungen in Prozentpunkten werden mit ungerundeten Werten berechnet.</p><p>Jeder Punkt der Verlaufslinie steht für eine Befragung. Ein gestricheltes Stück markiert einen geänderten Wortlaut. Im Überblick siehst du bis zu fünf Wellen. Die Vertiefung zeigt bis zu sechs auf einmal. Bei längeren Reihen kannst du zurückblättern. Die senkrechten Linien im Zeitverlauf und die Querlinien im OE-Vergleich zeigen auf Wunsch die 95%-Konfidenzintervalle. Das Intervall beschreibt die rechnerische Unsicherheit unter Stichprobenannahmen. Verzerrungen durch Nichtteilnahme sind darin nicht enthalten.</p><h3>Wie lese ich die Texte?</h3><p>Eine Einzelaussage stammt aus einer Antwort. Eine Person kann mehrere Gedanken beitragen. Zähle die Personenzahlen nicht zusammen. Die Herkunft zeigt, woher eine Rückmeldung stammt. «Angesprochen» bezeichnet die Führungsebene, auf die sie sich bezieht.</p><p>Auf den beiden untersten Organisationsebenen stehen alle zulässigen Einzelaussagen. Auf höheren Ebenen werden bei Bedarf wiederkehrende Gedanken zusammengefasst und die Hauptansicht auf zehn Elemente und 250 Wörter begrenzt. Alle zulässigen Einzelaussagen findest du im Verzeichnis. Eine Personenzahl zu einer Zusammenfassung bezeichnet die Personen hinter dem gesamten Absatz, nicht hinter jedem Teilgedanken. Fehlende Angaben erlauben keinen Rückschluss auf die Beteiligung.</p>`,
 `<h3>Weiterarbeiten</h3><p>Die Arbeitskopie enthält die Daten für ${h(C.unit)}, die Ansicht und alle bearbeiteten Folien. Öffne die neu gespeicherte Datei zum Fortsetzen. Änderungen werden nicht automatisch gespeichert.</p><div class="spaced">${B('Arbeitskopie speichern','work()','primary')}</div><h3>Präsentieren</h3><p>Die HTML-Präsentation enthält nur deine Folien samt eigenen Ergänzungen. Prüfe die Auswahl vor einer Weitergabe.</p><div class="spaced">${S.deck.length?B('Präsentation exportieren','publish()'):'Noch keine Folien ausgewählt.'}</div>`][k];a.showModal()
}
function config(k,v){S[k]=v;if(k==='meta'&&!v){S.filter.min=0;S.filter.origin='';S.filter.sort='group'}S.dirty=true;render();drawer(0)}
const f=(x,p=1)=>Number.isFinite(x)?x.toFixed(p).replace('.',','):'–',pct=x=>Number.isFinite(x)?f(x)+' %':'–',last=i=>C.data[i].h.slice(-1)[0],hasHistory=()=>C.data.some(x=>x.h.length>1);

function fresh(){return {q:'',question:'',topic:'',kinds:[],origin:'',target:'',min:0,selected:false,sort:'group',page:0,bundle:false,per:20}}
const kindList=['Rückmeldung','Wunsch','Vorschlag'];
const stripKind=name=>name.replace(' aus der Befragung','');
function simple(txt){return String(txt).toLocaleLowerCase('de-CH').replace(/ä/g,'ae').replace(/ü/g,'ue').replace(/ö/g,'oe').replace(/[^a-z0-9éèà]+/gi,' ').trim()}
function options(values,sel){return values.map(v=>{let [id,label]=Array.isArray(v)?v:[v,v];return `<option value="${h(id)}" ${String(id)===String(sel)?'selected':''}>${h(label)}</option>`}).join('')}
function chips(kinds,call){
 return kindList.map((k,i)=>B(k,call+'('+i+')',kinds.includes(k)?'chosen':'','aria-pressed="'+kinds.includes(k)+'"')).join('')
}
let cache=new Map();
function indexOfRows(){
 if(!cache.has(C))cache.set(C,C.sections.flatMap((s,i)=>s.rows.map((r,j)=>({s,i,j,r,key:i+'-'+j,words:simple([r.text,r.group,s.title].join(' '))}))));
 return cache.get(C)
}
function browse(i='',bundle=false){
 if(i!=='')S.filter={...fresh(),question:String(i),bundle};S.mode='dir';go('detail')
}
function showSub(section){S.localKinds=[];openItem(section)}
function setDir(k,v){
 let m=S.filter;m[k]=v;m.page=0;
 if(k==='question')m.topic='';
 if(k==='q')results();else refreshDir()
}
function toggleKind(i){let k=kindList[i],a=S.filter.kinds;setDir('kinds',a.includes(k)?a.filter(x=>x!==k):a.concat(k))}
function localKind(i){let k=kindList[i],a=S.localKinds;S.localKinds=a.includes(k)?a.filter(x=>x!==k):a.concat(k);$('#localKinds').innerHTML=chips(S.localKinds,'localKind');rows()}
function resetDir(){let m=S.filter;S.filter={...fresh(),bundle:m.bundle,per:m.per,sort:m.bundle?'down':'group'};refreshDir()}
function refreshDir(){$('#directory').innerHTML=directory();results()}
function bottomDirectory(){
 const m=S.filter,origins=[...new Set(indexOfRows().flatMap(({r})=>r.origin? r.origin.split(', '):[]))].sort((a,b)=>a.localeCompare(b,'de-CH'));
 const field=(name,key,values,first)=>`<label>${name}<select onchange="setDir('${key}',this.value)">${options([['',first],...values],m[key])}</select></label>`;
 return `<div class="cap">${h(C.unit)} · ${h(C.date)}</div><div class="row split"><h1>Aussagenverzeichnis</h1>${B('Filter zurücksetzen','resetDir()','link')}</div>
 <section class="filters5"><label>Wortsuche<input type="search" id="dirSearch" value="${h(m.q)}" oninput="setDir('q',this.value)" placeholder="Aussagen durchsuchen"></label>
 <div class="row kinds">${chips(m.kinds,'toggleKind')}</div><div class="fields">${field('Frage','question',C.sections.map((s,i)=>[i,s.title]),'Alle Fragen')}${field('Herkunft','origin',origins,'Alle Herkünfte')}</div></section><div id="hits"></div>`;
}
function bottomResults(){
 const m=S.filter,terms=simple(m.q).split(' ').filter(Boolean);
 let html='';
 C.sections.forEach((s,i)=>{
  if(m.question!==''&&+m.question!==i)return;
  const matches=j=>{let r=s.rows[j];return (!m.kinds.length||m.kinds.includes(stripKind(r.kind)))&&(!m.origin||r.origin.split(', ').includes(m.origin))&&terms.every(t=>simple(r.text).includes(t))};
  const groups=s.thoughts.map(t=>({title:t.text,ids:t.refs}));
  const assigned=new Set(groups.flatMap(g=>g.ids));
  groups.push({title:s.thoughts.length?'Weitere Aussagen ohne Zusammenfassung':'',ids:s.rows.map((_,j)=>j).filter(j=>!assigned.has(j))});
  let content=groups.map(g=>{const ids=g.ids.filter(matches);return ids.length?(g.title?`<h3>${h(g.title)}</h3>`:'')+ids.map(j=>bottomStatement(s,i,j)).join(''):''}).join('');
  if(content)html+=`<section><h2>${h(s.title)}</h2>${content}</section>`;
 });
 $('#hits').innerHTML=html||'<p>Keine passenden Einträge.</p>';
}
function bottomStatement(s,i,j){
 const r=s.rows[j];if(!r)return '';
 return `<div class="entry"><div>${type(r)}<p>${h(r.text)}</p>${detailsMeta(r,S.meta)}</div>${plus(i+'-'+j)}</div>`;
}
function bottomDetail(){
 const s=C.sections[S.section],i=S.section;
 const rail=C.sections.map((x,j)=>B(h(x.title),'openItem('+j+')',j===i?'on':'')).join('');
 const menu=C.sections.map((x,j)=>`<option value="${j}" ${j===i?'selected':''}>${h(x.title)}</option>`).join('');
 const main=s.main.map(e=>{
  if(e.kind!=='Synthese')return bottomStatement(s,i,e.index);
  const t=s.thoughts[e.index];if(!t)return '';
  return `<div class="entry"><div><p>${h(t.text)}</p>${detailsMeta(t,S.meta)}
  ${t.refs.length?`<details><summary>Zugehörige Aussagen</summary>${t.refs.map(j=>bottomStatement(s,i,j)).join('')}</details>`:''}</div>${plus(i+'-t'+e.index)}</div>`;
 }).join('');
 return `<div class="layout"><aside class="rail"><div class="cap">Fragen</div>${rail}</aside><div><select class="menu" aria-label="Frage" onchange="openItem(+this.value)">${menu}</select><div class="cap">Frage · ${h(C.unit)}</div><h1>${h(s.title)}</h1><p>${h(s.question)}</p>
 ${s.card?B('Zur Skalenfrage ›','number('+(Number(s.card.slice(1))-1)+')','link'):''}
 ${B('Alle Aussagen im Verzeichnis ›','browse('+i+')','link')}<section>${main||'<p>Keine ausgewählten Aussagen.</p>'}</section></div></div>`;
}
function directory(){
 if(C.bottom)return bottomDirectory();
 let m=S.filter,rr=indexOfRows().filter(x=>true),qq=C.sections.map((s,i)=>[i,s.title]);
 let names=ls=>[...new Set(ls.filter(Boolean))].sort((a,b)=>a.localeCompare(b,'de-CH'));
 let origins=names(rr.flatMap(({r})=>(r.origin||'').split(', '))),targets=names(rr.flatMap(({r})=>(r.target||'').split(', '))),topics=names(rr.filter(x=>m.question===''||x.i===+m.question).map(({r})=>r.group));
 let field=(name,key,values,first)=>`<label>${name}<select onchange="setDir('${key}',this.value)">${options([['',first],...values],m[key])}</select></label>`;

 return `<div class="cap">${h(C.unit)} · ${h(C.date)}</div><div class="row split"><h1>Aussagenverzeichnis</h1>${B('Filter zurücksetzen','resetDir()','link')}</div>
 <p class="hint">Alle freigegebenen Aussagen dieser Einheit, einmal pro Fall.</p>
 <section class="filters5"><div class="row"><label class="grow"><span class="sr">Suchbegriff</span><input type="search" id="dirSearch" value="${h(m.q)}" oninput="setDir('q',this.value)" placeholder="In Aussagen, Fragen und Themen suchen …"></label><label class="inSlides"><input type="checkbox" onchange="setDir('selected',this.checked)" ${m.selected?'checked':''}> Auf Folien</label></div>
 <div class="row kinds"><small>Aussageart</small>${chips(m.kinds,'toggleKind')}</div><div class="fields">${field('Frage','question',qq,'Alle Fragen')}${field('Thema','topic',topics,'Alle Themen')}${S.meta?field('Herkunft','origin',origins,'Alle Herkünfte'):''}${field('Angesprochene Ebene','target',targets,'Alle Ebenen')}
 ${S.meta?`<label>Personen je Eintrag<select onchange="setDir('min',+this.value)">${options([[0,'Alle'],[1,'Ab 1'],[2,'Ab 2'],[5,'Ab 5']],m.min)}</select></label>`:''}</div>
 <p class="hint">Mehrere Arten erweitern die Auswahl. Die übrigen Filter grenzen sie ein.</p></section><div id="hits"></div>`
}
const fmtN=n=>String(n).replace(/\B(?=(\d{3})+(?!\d))/g,'’')
function filterRows(){
 let m=S.filter,terms=simple(m.q).split(' ').filter(Boolean);
 let list=indexOfRows().filter(({r,i,words,key})=>(m.question===''||+m.question===i)&&(!m.topic||r.group===m.topic)&&(!m.kinds.length||m.kinds.includes(stripKind(r.kind)))&&(!S.meta||!m.origin||(r.origin||'').split(', ').includes(m.origin))&&(!m.target||(r.target||'').split(', ').includes(m.target))&&(!S.meta||!m.min||r.people>=m.min)&&(!m.selected||inDeck(key))&&terms.every(t=>words.includes(t)));
 let collator=new Intl.Collator('de-CH');
 if(m.sort==='up'||m.sort==='down')list.sort((a,b)=>a.r.people==null?1:b.r.people==null?-1:(a.r.people-b.r.people)*(m.sort==='up'?1:-1));
 else if(m.sort==='alpha')list.sort((a,b)=>collator.compare(a.r.text,b.r.text));
 else if(m.sort==='origin')list.sort((a,b)=>collator.compare(a.r.origin||'~',b.r.origin||'~'));
 else if(m.sort==='kind')list.sort((a,b)=>collator.compare(a.r.kind,b.r.kind));
 return list
}
function changePage(p){S.filter.page=p;results();$('#hits').scrollIntoView({block:'start'})}
function removeFilter(k){if(k==='q')$('#dirSearch').value='';setDir(k,fresh()[k])}
function results(){
 if(C.bottom)return bottomResults();
 let m=S.filter,rs=filterRows(),n=rs.length,N=indexOfRows().filter(x=>true).length,pages=Math.max(1,Math.ceil(n/m.per));m.page=Math.max(0,Math.min(m.page,pages-1));let start=m.page*m.per,end=Math.min(n,start+m.per);
 let active=[['q',m.q],['question',m.question!==''?C.sections[m.question].title:''],['topic',m.topic],['origin',m.origin],['target',m.target],['min',m.min?'Ab '+m.min+' Personen':''],['selected',m.selected?'Auf Folien':'']].filter(x=>x[1]);
 let activeHtml=active.length?'<div class="row active5">'+active.map(([k,x])=>B(h(x)+' ×',"removeFilter('"+k+"')",'chosen')).join('')+'</div>':'';
 let sorted=[['group','Frage und Thema'],['kind','Aussageart'],['alpha','Text A–Z']];if(S.meta)sorted.splice(1,0,['down','Meiste Personen zuerst'],['up','Wenigste Personen zuerst'],['origin','Herkunft']);
 let nav=()=>pages>1?`<div class="row pager">${B('‹','changePage('+(m.page-1)+')','','aria-label="Vorherige Seite" '+(m.page?'':'disabled'))}<select aria-label="Seite" onchange="changePage(+this.value)">${options(Array.from({length:pages},(_,k)=>[k,'Seite '+(k+1)+' von '+pages]),m.page)}</select>${B('›','changePage('+(m.page+1)+')','','aria-label="Nächste Seite" '+(m.page+1<pages?'':'disabled'))}</div>`:'';
 let out=rs.slice(start,end).map(({s,i,r,j,key})=>{

 return `<div class="entry result"><div><div class="where">${B(h(s.title),'showSub('+i+')','link')}<span> / ${h(r.group)}</span></div>${type(r)}<p>${h(r.text)}</p>${detailsMeta(r,S.meta)}</div><div class="tools5">${plus(key)}</div></div>`
 }).join('');
 $('#hits').innerHTML=activeHtml+`<div class="row split hithead"><div role="status"><b>${fmtN(n)} von ${fmtN(N)} Treffern</b>${n?'<small> · '+fmtN(start+1)+'–'+fmtN(end)+'</small>':''}</div><div class="row"><label>Sortieren <select onchange="setDir('sort',this.value)">${options(sorted,m.sort)}</select></label>${nav()}</div></div>`+
 (n?'<section class="resultlist">'+out+'</section>':'<section><h2>Keine passenden Einträge</h2><p class="hint">Versuche einen kürzeren Suchbegriff oder entferne einen Filter.</p>'+B('Filter zurücksetzen','resetDir()','link')+'</section>')+
 `<div class="row split"><label>Pro Seite <select onchange="setDir('per',+this.value)">${options([10,20,50,100],m.per)}</select></label>${nav()}</div>`
}

function browseHere(){
 S.filter={...fresh(),question:String(S.section),q:S.query,topic:S.part,kinds:S.localKinds.slice()};browse()
}

function detail(){
 let text=S.mode==='text';
 return `<div class="row split tools"><div class="switch">${B('Zahlen','number(S.q)',S.mode==='num'?'on':'')}${C.sections.length?B('Textantworten','openItem(S.section)',text?'on':'')+B('Alle Aussagen','browse()',S.mode==='dir'?'on':''):''}</div>${B('‹ Zurück zum Überblick',"go('home')",'link')}</div>`+(S.mode==='dir'?'<div id="directory">'+directory()+'</div>':text?textDetail():numbers())
}
const meter=(v,mc=false)=>!Number.isFinite(v)?'<span>–</span>':`<div class="meter"><div class="track ${mc?'mc':''}"><i style="width:${v}%"></i></div><b>${pct(v)}</b></div>`;
const MINI_LIMIT=5, TREND_LIMIT=6;
const yr=r=>r.wave.match(/\d{4}/)?.[0]||'';
const months='Januar Februar März April Mai Juni Juli August September Oktober November Dezember'.split(' ');
const month=r=>{let m=months.findIndex(m=>r.wave.toLowerCase().includes(m.toLowerCase()));let num=r.wave.match(/\d{4}[-_. ](0[1-9]|1[0-2])/);return m>=0?m:num?Number(num[1])-1:-1};
const dateCode=r=>Number(yr(r))*12+month(r);
const axis=()=>C.data[0]?.h||[];
function dateLabel(r,multi){
 const m=month(r),year=yr(r);
 if(!multi&&year)return year;
 return m<0||!year?r.wave:months[m].slice(0,3)+' '+year.slice(-2)
}
function needsMonths(rs){return new Set(rs.map(yr)).size<rs.length||new Set(rs.map(month)).size>1}
function smallHeader(){
 const a=axis().slice(-MINI_LIMIT);
 return a.length<2||needsMonths(a)?'Verlauf':yr(a[0])+'–'+yr(a[a.length-1]).slice(-2)
}
function previousLabel(){return C.data.some(s=>s.h.some((x,i,a)=>x.top2!=null&&i>0&&dateCode(x)-dateCode(a[i-1])!==12))?'Vorwelle':'Vorjahr'}
const windowStart=i=>Math.max(0,C.data[i].h.length-TREND_LIMIT);
function viewPrefs(i,onSlide=false){
 const latest=windowStart(i),p=onSlide?S.chartSlides[i]:null;
 return {ci:p?p.ci:S.ci,start:Math.min(latest,Math.max(0,p?.start??S.windows[i]??latest))}
}
function chartRows(i,onSlide=false){
 const start=viewPrefs(i,onSlide).start;return C.data[i].h.slice(start,start+TREND_LIMIT)
}
function captureChart(key){if(/^h\d+$/.test(key)){let i=+key.slice(1);S.chartSlides[i]=viewPrefs(i)}}
function chartChange(i,slide,key,value){
 if(slide)S.chartSlides[i]={...viewPrefs(i,true),[key]:value};
 else if(key==='ci')S.ci=value;else S.windows[i]=value;
 mark();
 if(slide){$('#draftview').innerHTML=slideHTML();$('#slideprefs'+i).innerHTML=chartControls(i,true);scaleFrames()}
 else {$('main').innerHTML=detail();let el=$('#chartctrl'+i+' input');if(key==='ci'&&el)el.focus({preventScroll:true})}
}
function slideHTML(){return slide(S.deck[S.editing],S.editing)}
function chartControls(i,onSlide=false){
 let p=viewPrefs(i,onSlide),a=C.data[i].h,n=a.length,lastStart=windowStart(i),available=a.some(r=>r.top2_ci95);
 const change=`chartChange(${i},${onSlide},`;
 let pick=available?`<label class="ciToggle"><input type="checkbox" ${p.ci?'checked':''} onchange="${change}'ci',this.checked)">95%-Intervalle${onSlide?' auf der Folie':''}</label>`:'';
 if(lastStart){
 const nav=(txt,to,name)=>B(txt,change+"'start',"+to+")",'',`aria-label="${name}" ${to<0||to>lastStart||to===p.start?'disabled':''}`);
 pick+=`<div class="waveSteps">${nav('‹',p.start-1,'Eine Welle zurück')}<span aria-live="polite">Wellen ${p.start+1}–${p.start+TREND_LIMIT} von ${n}</span>${nav('›',p.start+1,'Eine Welle vor')}${nav('Aktuell',lastStart,'Neueste Wellen')}</div>`
 }
 return pick
}
function interval(r){
 const c=r.top2_ci95;return c&&c.length===2&&c.every(Number.isFinite)&&c[0]<=r.top2&&c[1]>=r.top2?c:null
}
const ciCaption=r=>'95%-Konfidenzintervall '+interval(r).map(x=>f(x)).join('–')+' %';
function line(i,mini=false,onSlide=false){
 const full=C.data[i].h,axisRows=mini?axis().slice(-MINI_LIMIT):chartRows(i,onSlide);
 const data=mini?axisRows.map(a=>full.find(r=>r.wave===a.wave)):axisRows;
 const n=data.length,valid=data.filter(r=>r&&Number.isFinite(r.top2)),ci=!mini&&viewPrefs(i,onSlide).ci;
 const depth=ci&&!onSlide?36:0;
 const w=mini?88:560,H=mini?30:244+depth,left=mini?6:82,right=mini?82:516;
 const X=j=>n>1?left+j*(right-left)/(n-1):(left+right)/2,Y=v=>mini?26-v*.22:185+depth-(1.45+depth/100)*v;
 const title=r=>h(r.wave)+' · '+pct(r.top2)+(ci&&interval(r)?' · '+ciCaption(r):'');
 const label=valid.map(title).join(' / ')||'Keine Daten in diesem Zeitraum';
 let a=`<svg class="${mini?'spark':n>4?'trend dense':'trend'}" viewBox="0 0 ${w} ${H}" ${mini?'width="88" height="30"':''} role="img" aria-label="${label}"><title>${label}</title>`;
 if(!mini)for(let v of [0,50,100])a+=`<path d="M42 ${Y(v)}H551" stroke="#d6e3ed"/><text x="36" y="${Y(v)+5}" font-size="13" text-anchor="end" fill="#526d81">${v}%</text>`;
 data.forEach((r,j)=>{
  let prev=data[j-1];if(!r||!prev||!Number.isFinite(r.top2)||!Number.isFinite(prev.top2))return;
  a+=`<line x1="${X(j-1)}" y1="${Y(prev.top2)}" x2="${X(j)}" y2="${Y(r.top2)}" stroke="#006eac" stroke-width="${mini?2:3}" ${prev.wording!==r.wording?'stroke-dasharray="5 4"':''}/>`
 });
 const multi=needsMonths(valid);
 data.forEach((r,j)=>{
  if(!r||!Number.isFinite(r.top2)){if(!mini&&r)a+=`<text x="${X(j)}" y="${210+depth}" text-anchor="middle" font-size="16">${h(dateLabel(r,true))}</text>`;return;}
  let x=X(j),y=Y(r.top2),limits=ci&&interval(r);
  const upper=limits?Y(limits[1]):y,lower=limits?Y(limits[0]):y;
  a+=`<g><title>${title(r)}</title>`;
  if(limits)a+=`<path class="ciBar" d="M${x} ${upper}V${lower}M${x-6} ${upper}h12M${x-6} ${lower}h12" fill="none" stroke="#385c71" stroke-width="2.2"/>`;
  a+=`<circle cx="${x}" cy="${y}" r="${mini?2.8:limits?3.8:5.5}" fill="#00669f"/>`;
  if(!mini)a+=`<text class="value" x="${x}" y="${Math.min(upper-11,y-15)}" text-anchor="middle" font-size="${n>5?17:19}" font-weight="bold" fill="#003e6b" stroke="white" stroke-width="4" paint-order="stroke">${pct(r.top2)}</text><text x="${x}" y="${210+depth}" text-anchor="middle" font-size="16" fill="#254458">${h(dateLabel(r,multi))}</text><text x="${x}" y="${230+depth}" text-anchor="middle" font-size="14" fill="#526d81">n = ${r.n??'–'}</text>`;
  a+='</g>'
 });
 return a+'</svg>'
}
function historyPanel(i){
 const title='Zustimmung im Zeitverlauf';
 return block(title,'h'+i,`<div class="chartctrl" id="chartctrl${i}">${chartControls(i)}</div><div class="plot"><div class="plotleft">${line(i)}</div>${comparison(i,true)}</div>${note(i)}`)
}
function note(i,onSlide=false){
 const rs=chartRows(i,onSlide),distinct=new Map(),bits=[];
 if(viewPrefs(i,onSlide).ci&&rs.some(interval))bits.push('<span class="ciLegend">Vertikale Linien zeigen die 95%-Konfidenzintervalle.</span>');
 for(const r of rs)if(r.top2!=null&&r.wording!==last(i).wording){if(!distinct.has(r.wording))distinct.set(r.wording,[]);distinct.get(r.wording).push(h(r.wave))}
 for(const [v,waves] of distinct)bits.push(waves.join(', ')+' · Abweichender Wortlaut «'+h(v)+'»');
 return bits.map(x=>'<p class="hint">'+x+'</p>').join('')
}
function compareMeter(r,show){
 const limits=show&&interval(r);if(!limits)return meter(r.top2);
 const info=ciCaption(r);
 return `<div class="meter withCI" title="${info}"><div class="track"><i style="width:${r.top2}%"></i><span class="range" style="left:${limits[0]}%;width:${limits[1]-limits[0]}%"></span></div><b>${pct(r.top2)}</b><small class="ciExact">${info.replace('95%-Konfidenzintervall ','')}</small></div>`
}
function comparison(i,history,slide=false){
 const data=history?chartRows(i):[last(i),...C.data[i].o],ci=!history&&S.ci&&!slide&&data.some(interval);
 return table([history?'Welle':'Einheit','Zustimmung','Ø','n'],data.map((r,j)=>[h(history?r.wave:j===0?C.unit:r.unit),compareMeter(r,ci),f(r.mean,2),r.n??'–']))+(ci?'<p class="hint oeCI">Die Querlinien in den Balken zeigen die 95%-Konfidenzintervalle.</p>':'')
}

const block=(title,id,body)=>`<section><div class="row split"><h2>${title}</h2>${id?plus(id):''}</div>${body}</section>`;
function table(cols,rows){return '<div class="sheet"><table><thead><tr>'+cols.map(c=>'<th'+(c.includes('Zustimmung')||c==='Anteil'?' class="w"':'')+'>'+c+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}

function delta(i){
 let a=C.data[i].h;if(a.length<2||last(i).top2==null||a[a.length-2].top2==null)return '–';let d=last(i).top2-a[a.length-2].top2;
 return Math.abs(d)<.05?'0,0':(d>0?'+':'−')+f(Math.abs(d))
}
function overview(k,slide=false){
 const g=C.groups[k],has=g.scale.some(i=>C.data[i].h.length>1),spark=has&&!slide&&S.hist,diff=has&&(slide||S.delta);
 return table(['Frage','Zustimmung',...(spark?[smallHeader()]:[]),...(diff?['Δ '+previousLabel()]:[]),...(S.avg&&!slide?['Ø']:[]),...(S.n||slide?['n']:[])],
 g.scale.map(i=>{let r=last(i);return [slide?h(r.label):B(h(r.label)+' ›','number('+i+')','question'),meter(r.top2),...(spark?[line(i,true)]:[]),...(diff?[delta(i)]:[]),...(S.avg&&!slide?[f(r.mean,2)]:[]),...(S.n||slide?[r.n??'–']:[])]})).replace(/<(td|th)>(?=(?:\d{4}–\d{2}|Verlauf)<\/th>|<svg class="spark")/g,'<$1 class="sparkcol">')+(diff?'<p class="hint">Δ '+previousLabel()+' in Prozentpunkten</p>':'')
}
function multiTable(r,part=-1){
 if(!r.n||!r.counts||!Object.keys(r.counts).length)return '<p class="hint">Kein ausweisbares Ergebnis.</p>';let choices=Object.entries(r.counts).sort((a,b)=>b[1]-a[1]);if(part>=0)choices=choices.slice(part*7,part*7+7);
 return table(['Antwortoption','Anteil','Anzahl'],choices.map(([a,b])=>[h(a),meter(100*b/r.n,true),b]))+`<p class="hint">Mehrfachauswahl · ${h(r.wave)} · n = ${r.n??'–'}</p>`
}
function mc(i){
 let r=last(i),size=Object.keys(r.counts).length;
 return block(B(h(r.label)+' ›','number('+i+')','question'),null,'<p class="hint">'+h(r.wording)+'</p>'+multiTable(r)+'<div class="row spaced">'+Array.from({length:Math.ceil(size/7)},(_,j)=>`<small>Optionen ${j*7+1}–${Math.min(j*7+7,size)}</small>${plus('m'+i+'_'+j)}`).join('')+'</div>')
}
function participation(){return `<div class="stats">${C.participation.current.map((v,i)=>`<div><b>${h(v)}</b><small>${['Teilnehmende','Eingeladene','Rücklauf'][i]}</small></div>`).join('')}</div>`}
function participationTable(){return table(['Einheit','Teilnehmende','Eingeladene','Rücklauf'],C.participation.children.map(r=>r.map(h)))}
function showParticipation(){let a=$('#drawer');a.innerHTML=`<div class="row split"><h2 id="participation-heading">Rücklauf nach Einheit</h2>${B('Schliessen',"$('#drawer').close()",'link')}</div>${participationTable()}<div class="spaced">${plus('p1')}</div>`;a.showModal()}
function home(){
 return `<div class="hero"><div><div class="cap">${h(C.title)} · ${h(C.date)}</div><h1>Ergebnisse im Überblick</h1></div>${participation()}</div>
 <div class="row split intro"><div class="row">${C.sections.length?B('Zu den Textantworten ↓',"document.getElementById('texts').scrollIntoView()",'link'):''}${C.data.length?B('Zur Einzelfrage ›','number(S.q)','link'):''}${C.sections.length?B('Aussagenverzeichnis ›','browse()','link dirgo'):''}</div><div class="row">${C.participation.children.length?B('Rücklauf nach Einheit','showParticipation()','link'):''}<small>Teilnahme</small>${plus('p')}</div></div>
 <p class="note">Zustimmung umfasst die Skalenwerte 4 und 5. n steht für die gültigen Antworten.${hasHistory()&&S.hist?' Die Linien zeigen die letzten '+Math.min(MINI_LIMIT,axis().length)+' Wellen auf einer Skala von 0 bis 100 %. Gestrichelte Abschnitte markieren einen geänderten Wortlaut.':''}</p>
 ${C.groups.map((g,i)=>(g.scale.length?block('<span class="chapter">'+String(i+1).padStart(2,'0')+'</span>'+h(g.name),'g'+i,overview(i)):'<h2>'+h(g.name)+'</h2>')+g.mc.map(mc).join('')).join('')}
 ${C.sections.length?`<div class="row split" id="texts"><h2>Textantworten im Überblick</h2>${B('Nach oben ↑','scrollTo(0,0)','link')}</div>
 <p class="note">Eine Person kann mehrere Gedanken beitragen. Eine Aussage kann auf den Antworten mehrerer Personen beruhen.</p>
 <div class="spaced">${B('Alle Aussagen durchsuchen ›','browse()','primary')}</div>${textHome()}
 ${S.brief?C.sections.map((s,i)=>s.thoughts.length?block(B(h(s.title)+' ›','openItem('+i+')','question'),null,thoughts(s,i,false)):'').join(''):''}`:''}`
}
function thoughts(s,i,refs=true){return s.thoughts.map((t,j)=>`<div clse im Überblick</h1></div>${participation()}</div>
 <div class="row split intro"><div class="row">${C.sections.length?B('Zu den Textantworten ↓',"document.getElementById('texts').scrollIntoView()",'link'):''}${C.data.length?B('Zur Einzelfrage ›','number(S.q)','link'):''}${C.sections.length?B('Aussagenverzeichnis ›','browse()','link dirgo'):''}</div><div class="row">${C.participation.children.length?B('Rücklauf nach Einheit','showParticipation()','link'):''}<small>Teilnahme</small>${plus('p')}</div></div>
 <p class="note">Zustimmung umfasst die Skalenwerte 4 und 5. n steht für die gültigen Antworten.${hasHistory()&&S.hist?' Die Linien zeigen die letzten '+Math.min(MINI_LIMIT,axis().length)+' Wellen auf einer Skala von 0 bis 100 %. Gestrichelte Abschnitte markieren einen geänderten Wortlaut.':''}</p>
 ${C.groups.map((g,i)=>(g.scale.length?block('<span class="chapter">'+String(i+1).padStart(2,'0')+'</span>'+h(g.name),'g'+i,overview(i)):'<h2>'+h(g.name)+'</h2>')+g.mc.map(mc).join('')).join('')}
 ${C.sections.length?`<div class="row split" id="texts"><h2>Textantworten im Überblick</h2>${B('Nach oben ↑','scrollTo(0,0)','link')}</div>
 <p class="note">Eine Person kann mehrere Gedanken beitragen. Eine Aussage kann auf den Antworten mehrerer Personen beruhen.</p>
 <div class="spaced">${B('Alle Aussagen durchsuchen ›','browse()','primary')}</div>${textHome()}
 ${S.brief?C.sections.map((s,i)=>s.thoughts.length?block(B(h(s.title)+' ›','openItem('+i+')','question'),null,thoughts(s,i,false)):'').join(''):''}`:''}`
}
function thoughts(s,i,refs=true){return s.thoughts.map((t,j)=>`<div class="entry"><div><p>${h(t.text)}</p>${refs?`<details><summary>Zugehörige Aussagen</summary>${t.refs.map(k=>`<div class="entry"><div>${type(s.rows[k])}<p>${h(s.rows[k].text)}</p>${detailsMeta(s.rows[k],S.meta)}</div>${plus(i+'-'+k)}</div>`).join('')}</details>`:''}</div>${plus(i+'-t'+j)}</div>`).join('')}

function numbers(){
 if(!C.data.length)return '<p>Keine ausweisbaren quantitativen Ergebnisse.</p>';let i=S.q,r=last(i),c=C.data[i],j=C.jump[i],mcq=r.type!=='scale';
 const select=C.groups.map(g=>`<optgroup label="${h(g.name)}">${[...g.scale,...g.mc].map(x=>`<option value="${x}" ${i===x?'selected':''}>${h(last(x).label)}</option>`).join('')}</optgroup>`).join('');
 return `<select aria-label="Frage" class="chooser" onchange="number(+this.value)">${select}</select><div class="cap">${h(r.theme)} · ${h(r.wave)}</div><h1>${h(r.label)}</h1><p class="lead">${h(r.wording)}</p>
 ${!mcq?`<div class="cnt spaced"><span><b>${pct(r.top2)}</b> Zustimmung</span><span>Ø ${f(r.mean,2)}</span><span>n = ${r.n??'–'}</span>${S.ci&&c.h.length===1&&r.top2_ci95?'<span>95%-Intervall '+r.top2_ci95.map(x=>f(x)).join('–')+' %</span>':''}${plus('k'+i)}</div>`:''}
 ${j?.length?`<div class="bridge"><small>Passender Freitext</small>${j.map(k=>B(h(C.sections[k].title)+' �