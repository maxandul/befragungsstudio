'use strict';
const anonymousOrigin='[anonymisierte OE]';
const source=JSON.parse(document.getElementById('chart-data').textContent),all=[model(source)],root=document.getElementById('app'),$=s=>document.querySelector(s);
function originLabel(name){return name==='ad hoc'?anonymousOrigin:name}
function model(p){
 const date=p.reference_wave, waves=p.selected, groups=p.groups;
 const data=p.cards.map(c=>{
  const ref=c.rows.find(r=>r.wave===date);
  const missing=wave=>({wave,label:c.label,wording:c.wording,theme:c.theme,type:c.rows[0].type,n:null,mean:null,top2:null,counts:{}});
  const compatible=r=>!ref||r.type!=='scale'||['minimum','maximum','top_from'].every(k=>r[k]===ref[k]);
  const history=waves.map(w=>{const r=c.rows.find(r=>r.wave===w);return r&&compatible(r)?{...r,counts:r.counts||{}}:missing(w)});
  const o=[...c.children,...c.comparisons.flatMap(x=>x.rows.filter(r=>r.wave===date).map(r=>({...r,unit:x.label,reference:x.kind,history:x.rows.filter(t=>t.wave!==date&&compatible(t))})))].filter(r=>r.type==='scale'&&r.top2!=null&&compatible(r));
  // Suppressed rows carry a name only. Never copy participation counts into a question.
  if(p.include_children && ref?.type==='scale'){
   const order=new Map(p.participation.children.map(([unit],j)=>[unit,j]));
   const shown=new Set(o.filter(r=>!r.reference).map(r=>r.unit));
   for(const unit of order.keys())if(!shown.has(unit))o.push({unit,withheld:true});
   o.sort((a,b)=>(order.get(a.unit)??Infinity)-(order.get(b.unit)??Infinity));
  }
  const references=c.comparisons.map(x=>({...x,rows:x.rows.filter(t=>t.type==='scale'&&compatible(t)&&Number.isFinite(t.top2))})).filter(x=>x.rows.length);
  return {h:history,o,references,sameWording:c.same_wording};
 });
 const sections=(p.freitext?.faelle||[]).map(c=>({
  kind:c.typ==='Frage'?'Frage':'Eigenständiges Thema',title:c.titel,theme:c.abschnitt||'Weitere Fragen',order:c.reihenfolge||0,nav:c.bezeichnung||c.titel,question:c.skalenfrage||'',people:c.personen,total:c.anzahl,
  mode:c.ansicht==='Bottom-up'?'bottom':c.ansicht==='Zusammenfassung'?'all':'list',
  main:(c.hauptansicht||[]).map(e=>({kind:e.art,index:e.art==='Synthese'?(c.gedanken||[]).findIndex(t=>t.id===e.id):c.aussagen.findIndex(r=>r.id===e.id)})),
  rows:c.aussagen.map(r=>({text:r.text,rating:r.art==='Rückmeldung'?r.bewertung:'',kind:r.art,group:r.unterthema||'',target:r.fuehrung||'',origin:(r.herkunft||[]).map(originLabel).join(', '),people:r.personen,example:(c.beispiele||[]).includes(r.id)})),
  thoughts:(c.gedanken||[]).map(t=>({text:t.text,rating:t.bewertung,people:t.personen,origin:(t.herkunft||[]).map(originLabel).join(', '),refs:t.aussagen.map(id=>c.aussagen.findIndex(r=>r.id===id)).filter(i=>i>=0)})), card:c.skalenkarte
 }));
 const jump={};sections.forEach((c,i)=>{if(/^q[0-9]+$/.test(c.card||'')){let j=Number(c.card.slice(1))-1;(jump[j]=jump[j]||[]).push(i)}});
 return {bottom:p.freitext?.format===5,unit:p.unit,title:p.project,date,groups,data,sections,jump,start:groups.flatMap(g=>g.scale.concat(g.mc))[0]??0,participation:p.participation};
}
const h=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const B=(txt,code,c='',attr='')=>`<button type="button" class="${c}" onclick="${code}" ${attr}>${txt}</button>`;
if(!String.prototype.replaceAll)String.prototype.replaceAll=function(a,b){return this.split(a).join(b)}
const blank=c=>({page:'home',deck:[],filter:fresh(),localKinds:[],section:0,full:false,meta:true,origins:true,group:true,dirty:false,back:'home',query:'',part:'',q:c.start,mode:'num',avg:true,n:true,hist:true,oe:true,parent:false,total:false,ci:false,windows:{},chartSlides:{},brief:true,ratings:true,scroll:0,editing:0});
const states=all.map(blank);if(source.saved)states[0]={origins:source.saved.meta!==false,...source.saved};
let current=0,S=states[0],C=all[0],pos=0,timer;
const isExample=(s,r)=>s.mode==='sample'||s.mode==='all'&&!!r.example;
const label=s=>s.mode==='bottom'?(s.thoughts.length?'Ausgewählte Aussagen und Zusammenfassungen':'Aussagen') :s.mode==='list'?'Alle Aussagen':s.mode==='sample'?'Zusammenfassung und '+s.rows.length+' Beispiele':'Zusammenfassung, Beispiele und alle Aussagen';
const chipClasses={Positiv:'positive',Kritisch:'critical',Neutral:'neutral',Differenziert:'balanced',Wunsch:'wish',Vorschlag:'suggest'};
const ratingNames=Object.keys(chipClasses);
const hasRatings=()=>C.bottom&&C.sections.some(s=>s.rows.some(r=>r.rating)||s.thoughts.some(t=>t.rating));
function categories(r){
 if(r.kind==='Wunsch'||r.kind==='Vorschlag')return [r.kind];
 return (r.rating||'').split(' + ').filter(v=>ratingNames.includes(v))
}
function ratingChip(r){
 if(!S.ratings&&r.kind!=='Wunsch'&&r.kind!=='Vorschlag')return '';
 return categories(r).map(v=>'<span class="kind ratingChip '+chipClasses[v]+'">'+v+'</span>').join('')
}
const type=r=>ratingChip(r)||'<span class="kind fallbackChip">'+h(r.kind)+'</span>';
function notify(m){let a=$('#msg');if(!a)return;clearTimeout(timer);a.textContent=m;timer=setTimeout(()=>a.textContent='',3200)}
function header(){
 $('nav').innerHTML=`<strong class="brand">Puls ${h(C.unit)}</strong>${B('Überblick',"go('home')",'nav '+(S.page==='home'?'on':''))}${B('Vertiefung',"go('detail')",'nav '+(S.page==='detail'?'on':''))}${C.sections.length?B('Aussagenverzeichnis','browse()','nav '+(S.page==='directory'?'on':'')):''}<div class="grow"></div>${B('Ansicht','drawer(0)','link')}${B('Lesehilfe','drawer(1)','link')}${B('Speichern'+(S.dirty?' *':''),'drawer(2)')}${B('Folien · '+S.deck.length,"go('deck')",'primary')}`
}
function go(page){
 if(S.page==='home')S.scroll=page==='home'?0:scrollY;
 if(page==='deck'&&S.page!=='deck')S.back=S.page;
 S.page=page;render();scrollTo(0,page==='home'?S.scroll:0)
}
function linkedCard(i){
 const k=Number(C.sections[i]?.card?.slice(1))-1;
 return C.bottom&&C.data[k]&&C.jump[k]?.includes(i)?k:-1
}
function openItem(i){
 S.localKinds=[];S.section=i;S.full=false;S.query=S.part='';
 const k=linkedCard(i);
 if(k>=0){
  S.q=k;S.mode='num';go('detail');
  document.getElementById('text'+i)?.scrollIntoView();
 }else{S.mode='text';go('detail')}
}
function number(i){S.q=i;if(C.jump[i]?.length)S.section=C.jump[i][0];S.mode='num';go('detail')}
function switchCase(i){current=i;S=states[i];C=all[i];render();scrollTo(0,0)}
const refObserver=typeof ResizeObserver==='function'?new ResizeObserver(()=>alignReferences(root)):null;
function observeReferences(){
 refObserver?.disconnect();
 root.querySelectorAll?.('.refPlot table').forEach(t=>refObserver?.observe(t));
 if(root.querySelectorAll)alignReferences(root)
}
function render(){
 hideTip();
 document.body.className='';root.innerHTML='<header><nav class="wide row"></nav></header><main></main><dialog id="drawer"></dialog><div role="status" id="msg"></div>';
 if(S.page==='detail'&&!C.data.length&&C.sections.length)S.mode='text';
 header();
 $('main').innerHTML=S.page==='home'?home():S.page==='detail'?detail():S.page==='directory'?'<div id="directory">'+directory()+'</div>':deck();
 if(S.page==='detail'&&S.mode==='text')rows();
 if(S.page==='directory')results();
 if(S.page==='deck')scaleFrames();
 observeReferences()
}
const inDeck=key=>S.deck.some(p=>p.keys.includes(key));
function plus(key){let yes=inDeck(key);return B(yes?'✓ Ausgewählt':'+ Folie',"pick('"+key+"')",'add '+(yes?'chosen':''),'data-key="'+key+'"'+(key.includes('-')?' aria-pressed="'+yes+'" title="'+(yes?'Von Folie entfernen':'Auf Folie übernehmen')+'"':''))}
function mark(){S.dirty=true;header()}
function statementGroups(s){
 const direct=new Set(s.main.filter(e=>e.kind==='Aussage').map(e=>e.index));
 const assigned=new Set(s.thoughts.flatMap(t=>t.refs));
 return {direct,assigned}
}
function readingGuide(){
 const row=(term,text)=>'<div><dt>'+term+'</dt><dd>'+text+'</dd></div>';
 const paragraphs=(...parts)=>parts.map(part=>'<p>'+part+'</p>').join('');
 const group=(title,items)=>items.length?'<h3>'+title+'</h3><dl>'+items.join('')+'</dl>':'';
 const scales=C.data.filter(c=>c.h.some(r=>r.type==='scale'));
 const participationNotes=[row('Leitung','Die Antworten von Leitungspersonen zählen nicht zum Ergebnis der Einheit, die sie leiten. Das gilt auch für die unterstellten Einheiten.')];
 if(C.participation.children.some(r=>r[0]==='Führungsteam')||C.data.some(c=>c.o.some(r=>r.unit==='Führungsteam'))||(S.origins&&C.sections.some(s=>s.rows.some(r=>r.origin.includes('Führungsteam')))))
  participationNotes.push(row('Führungsteam','Die Leitungen der direkt unterstellten Einheiten bilden zusammen das Führungsteam.'));
 if(C.data.length)participationNotes.push(row('Antwortzahl','Wer eine Frage überspringt oder sich enthält, zählt bei dieser Frage nicht mit.'));
 const numbers=[];
 if(scales.length)numbers.push(row('Ø','Durchschnitt aller gültigen Antworten auf der Skala von 1 bis 5.'));
 if(C.groups.some(g=>g.mc.length))numbers.push(row('Mehrfachauswahl','Eine Person kann mehrere Optionen wählen. Zusammen können die Anteile deshalb über 100 % liegen.'));
 if(scales.some(c=>c.h.length>1))numbers.push(row('Δ','Von 70 % auf 75 % sind es +5 Prozentpunkte. Wir berechnen die Differenz vor dem Runden.'));
 if(scales.some(c=>c.o.length))numbers.push(row('OE','Eine Organisationseinheit, zum Beispiel eine Abteilung oder ein Team.'));
 if(scales.some(c=>c.h.some(interval)||c.o.some(interval)))numbers.push(row('95%-Intervall',paragraphs(
  'Die Zustimmung beruht auf den Antworten der Teilnehmenden. Das 95%-Intervall zeigt, wie genau sich daraus die Zustimmung aller eingeladenen Personen schätzen lässt. Je breiter das Intervall, desto unsicherer ist die Schätzung.',
  'Bei kleinen Gruppen wird das Intervall schnell sehr breit. Insbesondere bei <strong>weniger als 30 gültigen Antworten (n)</strong> solltest du Unterschiede deshalb mit Vorsicht beurteilen.',
  'Das Intervall hilft, Unterschiede zwischen Gruppen oder Veränderungen gegenüber dem Vorjahr einzuordnen. Ob Personen, die nicht teilgenommen haben, anders geantwortet hätten, lässt sich damit nicht feststellen.',
  'Haben alle eingeladenen Personen die Frage beantwortet, entfällt die Schätzung.'
 )));
 const texts=[];
 if(S.ratings&&hasRatings())texts.push(row('Bewertung','«Differenziert» verbindet positive und kritische Aspekte. «Neutral» steht für sachliche oder nicht eindeutig wertende Aussagen. «Kritisch» sagt nichts über die Schwere aus.'));
 const anyEntry=test=>C.sections.some(s=>s.rows.some(test)||s.thoughts.some(test));
 if(S.origins&&anyEntry(r=>r.origin))texts.push(row('Herkunft','Die Herkunft zeigt, aus welchen direkt unterstellten Einheiten oder Gruppen die Rückmeldungen stammen. Auf einer höheren Ebene kann die gemeinsame übergeordnete Einheit erscheinen.'));
 if(S.meta&&C.bottom&&C.sections.some(s=>s.thoughts.length))texts.push(row('Anzahl Personen','Wir zählen jede Person pro Zusammenfassung einmal. Bei anonymisierter Herkunft oder ausgeblendeten Belegen zeigen wir keine Zahl. Eine Person kann zu mehreren Zusammenfassungen beitragen.'));
 if(C.bottom&&C.sections.some(s=>{
  const {direct,assigned}=statementGroups(s);
  return s.rows.some((_,i)=>!direct.has(i)&&!assigned.has(i))
 }))texts.push(row('Auswahl','Der Filter «Nur im Verzeichnis» zeigt Aussagen, die weder in einer Zusammenfassung im Überblick noch einzeln in der Vertiefung stehen.'));
 if(anyEntry(r=>r.target))texts.push(row('Angesprochen','Diese Führungsebene ist in der Rückmeldung gemeint.'));
 if(S.origins&&anyEntry(r=>r.origin.split(', ').includes(anonymousOrigin)))texts.push(row(anonymousOrigin,paragraphs(
  'Bei weniger als fünf Teilnehmenden anonymisieren wir die Herkunft. Bei Fragen an bestimmte Gruppen zählen dafür nur die Personen, die die Frage erhalten haben. Auf einer höheren Ebene können wir diese Antworten gemeinsam zeigen, wenn die Einheiten mit anonymisierter Herkunft zusammen mindestens fünf Teilnehmende erreichen.',
  '<strong>Beispiel</strong><br>In drei Teams nehmen 6, 4 und 3 Personen teil. Team 1 erscheint separat. Die Textantworten aus Team 2 und 3 können im Abteilungsbericht gemeinsam unter «'+anonymousOrigin+'» erscheinen (4 + 3 = 7).'
 )));
 return '<div class="readingGuide">'+group('Wer zählt mit?',participationNotes)+group('Zahlen und Vergleiche',numbers)+group('Textantworten',texts)+'</div>'
}
function visibleUnits(i,slide=false){
 const prefs=slide?S.chartSlides['o'+i]:null;
 return C.data[i].o.filter(r=>{
  const key=r.reference||'oe';
  return prefs?.[key]??S[key]
 })
}
function unitOptions(){
 const units=C.data.flatMap(c=>[...c.o,...c.references.map(x=>({unit:x.label,reference:x.kind}))]),options={};
 if(units.some(r=>!r.reference))options.oe='Unterstellte Einheiten und Gruppen';
 if(units.some(r=>r.reference==='parent'))options.parent='Übergeordnete OE';
 const total=units.find(r=>r.reference==='total');
 if(total)options.total=total.unit==='Alle Organisationseinheiten'?total.unit:'Amt';
 return options
}
function drawer(k){
 const a=$('#drawer'),units=unitOptions(),options={avg:'Mittelwert im Überblick',n:'Gültige Antworten im Überblick',...(hasHistory()?{hist:'Verlauf und Veränderung im Überblick und im OE-Vergleich'}:{}),ci:'95%-Intervall der Zustimmung in der Vertiefung',...units,...(C.sections.length?{brief:'Vorhandene Zusammenfassungen im Überblick',meta:'Personenzahl bei Zusammenfassungen',origins:'Herkunft in Bericht und Folien',...(hasRatings()?{ratings:'Bewertungen in Bericht und Folien'}:{}),...(!C.bottom&&C.sections.some(s=>s.rows.some(r=>r.group))?{group:'Vollständige Listen nach Unterthema gliedern'}:{})}:{})};
 a.innerHTML=`<div class="row split"><h2>${['Ansicht','Lesehilfe','Speichern'][k]}</h2>${B('Schliessen',"$('#drawer').close()",'link')}</div>`+[
 Object.entries(options).map(([id,n])=>`${id==='avg'?'<h3>Zahlen</h3>':id==='brief'?'<h3>Textantworten</h3>':id===Object.keys(units)[0]?'<h3>Vergleiche in der Vertiefung</h3>':''}<label><input type="checkbox" ${S[id]?'checked':''} onchange="config('${id}',this.checked)"> ${n}</label>`).join('')+'<p class="hint">Folien übernehmen die beim Hinzufügen sichtbaren Vergleichswerte. Den Zeitabschnitt und die 95%-Intervalle kannst du auf der Folie separat anpassen.</p>',
 k===1?readingGuide():'',
 `<h3>Weiterarbeiten</h3><p>Die Arbeitskopie enthält die Daten für ${h(C.unit)}, die Ansicht und alle bearbeiteten Folien. Öffne die neu gespeicherte Datei zum Fortsetzen. Änderungen werden nicht automatisch gespeichert.</p><div class="spaced">${B('Arbeitskopie speichern','work()','primary')}</div><h3>Präsentieren</h3><p>Die HTML-Präsentation enthält nur deine Folien samt eigenen Ergänzungen. Prüfe die Auswahl vor einer Weitergabe.</p><div class="spaced">${S.deck.length?B('Präsentation exportieren','publish()'):'Noch keine Folien ausgewählt.'}</div>`][k];a.showModal();if(k===1)a.scrollTop=0
}
function config(k,v){S[k]=v;if(k==='ratings'){S.filter.rating='';S.filter.kinds=[]}if(k==='meta'&&!v){S.filter.min=0;if(['up','down'].includes(S.filter.sort))S.filter.sort='group'}
 if(k==='origins'&&!v){S.filter.origin='';S.filter.page=0;if(S.filter.sort==='origin')S.filter.sort='group'}
 S.dirty=true;render();drawer(0)}
const f=(x,p=1)=>Number.isFinite(x)?x.toFixed(p).replace('.',','):'–',pct=x=>Number.isFinite(x)?f(x)+' %':'–',last=i=>C.data[i].h.slice(-1)[0],hasHistory=()=>C.data.some(x=>x.h.length>1);

function fresh(){return {q:'',question:'',synthesis:'',rating:'',topic:'',kinds:[],origin:'',target:'',min:0,selected:false,sort:'group',page:0,bundle:false,per:20}}
const kindList=['Rückmeldung','Wunsch','Vorschlag'];
const stripKind=name=>name.replace(' aus der Befragung','');
function simple(txt){return String(txt).toLocaleLowerCase('de-CH').replace(/ä/g,'ae').replace(/ü/g,'ue').replace(/ö/g,'oe').replace(/[^a-z0-9éèà]+/gi,' ').trim()}
function options(values,sel){return values.map(v=>{let [id,label]=Array.isArray(v)?v:[v,v];return `<option value="${h(id)}" ${String(id)===String(sel)?'selected':''}>${h(label)}</option>`}).join('')}
function chips(kinds,call){
 return kindList.map((k,i)=>B(k,call+'('+i+')',(kinds.includes(k)?'chosen ':'')+(k==='Wunsch'?'wishFilter':k==='Vorschlag'?'suggestFilter':''),'aria-pressed="'+kinds.includes(k)+'"')).join('')
}
let cache=new Map();
function indexOfRows(){
 if(!cache.has(C))cache.set(C,C.sections.flatMap((s,i)=>s.rows.map((r,j)=>({s,i,j,r,key:i+'-'+j,words:simple([r.text,r.group,s.title].join(' '))}))));
 return cache.get(C)
}
function allTexts(){S.filter=fresh();browse()}
function browse(i='',bundle=false){
 if(i!=='')S.filter={...fresh(),question:String(i),bundle};go('directory')
}
function showSub(section){S.localKinds=[];openItem(section)}
function setDir(k,v){
 let m=S.filter;m[k]=v;m.page=0;
 if(k==='question'){m.topic='';m.synthesis=''}
 if(k==='q')results();else refreshDir()
}
function toggleKind(i){let k=kindList[i],a=S.filter.kinds;setDir('kinds',a.includes(k)?a.filter(x=>x!==k):a.concat(k))}
function localKind(i){let k=kindList[i],a=S.localKinds;S.localKinds=a.includes(k)?a.filter(x=>x!==k):a.concat(k);$('#localKinds').innerHTML=chips(S.localKinds,'localKind');rows()}
function resetDir(){let m=S.filter;S.filter={...fresh(),bundle:m.bundle,per:m.per,sort:m.bundle?'down':'group'};refreshDir()}
function refreshDir(){$('#directory').innerHTML=directory();results()}
function bottomDirectory(){
 const m=S.filter,origins=[...new Set(indexOfRows().flatMap(({r})=>r.origin? r.origin.split(', '):[]))].sort((a,b)=>a.localeCompare(b,'de-CH'));
 const field=(name,key,values,first)=>`<label>${name}<select onchange="setDir('${key}',this.value)">${options([['',first],...values],m[key])}</select></label>`;
 const ratings=S.ratings&&hasRatings()?field('Bewertung','rating',ratingNames.map(v=>[v,v]),'Alle Bewertungen'):'';
 const choices=[['with','Mit Zusammenfassung'],['none','Ohne Zusammenfassung'],['direct','Einzeln in der Vertiefung'],['only','Nur im Verzeichnis']];
 const grouped=C.sections.map((s,i)=>(m.question===''||+m.question===i)&&s.thoughts.length?`<optgroup label="${h(s.title)}">${options(s.thoughts.map((t,j)=>[i+'-t'+j,t.text]),m.synthesis)}</optgroup>`:'').join('');
 return `<div class="cap">${h(C.unit)} · ${h(C.date)}</div><h1>Aussagenverzeichnis</h1><p class="note">Jede Einzelaussage stammt aus einer Antwort. Eine Person kann mehrere Einzelaussagen beitragen.</p>
 <section class="filters5">
 <div class="fields">${field('Frage','question',C.sections.map((s,i)=>[i,s.title]),'Alle Fragen')}
 <label>Zusammenfassung<select id="synthesis" onchange="setDir('synthesis',this.value)">${options([['','Alle Aussagen'],...choices],m.synthesis)}${grouped}</select></label>
 ${S.origins?field('Herkunft','origin',origins,'Alle Herkünfte'):''}${ratings}</div>
 <div class="findrow"><label>Wortsuche<input type="search" id="dirSearch" value="${h(m.q)}" oninput="setDir('q',this.value)" placeholder="Aussagen durchsuchen"></label>
 ${ratings?'':'<div class="row kinds">'+chips(m.kinds,'toggleKind')+'</div>'}${B('Filter zurücksetzen','resetDir()','link reset')}</div></section><div id="hits"></div>`;
}
function bottomResults(){
 const m=S.filter,terms=simple(m.q).split(' ').filter(Boolean);
 let html='';
 C.sections.forEach((s,i)=>{
  if(m.question!==''&&+m.question!==i)return;
  const rated=r=>!m.rating||categories(r).includes(m.rating);
  const matches=j=>{let r=s.rows[j];return rated(r)&&(!m.kinds.length||m.kinds.includes(stripKind(r.kind)))&&(!m.origin||r.origin.split(', ').includes(m.origin))&&terms.every(t=>simple(r.text).includes(t))};
  const f=m.synthesis,{direct,assigned}=statementGroups(s);
  let content=s.thoughts.map((t,j)=>{
   const key=i+'-t'+j;
   if(f&&f!=='with'&&f!==key)return '';
   const ids=t.refs.filter(matches);
   const showSummary=rated(t)&&(ids.length||(m.rating&&!m.kinds.length&&
    (!m.origin||t.origin.split(', ').includes(m.origin))&&terms.every(term=>simple(t.text).includes(term))));
   const entries=ids.map(k=>bottomStatement(s,i,k)).join('');
   if(!showSummary)return entries;
   return `<div class="sGroup"><div class="entry syn"><div>${summaryChip}${ratingChip(t)}<p>${h(t.text)}</p>${detailsMeta(t,S.meta)}</div>${plus(key)}</div>${entries?'<div class="members">'+entries+'</div>':''}</div>`
  }).join('');
  if(!f||['direct','none','only'].includes(f)){
   const ids=s.rows.map((_,j)=>j).filter(j=>!assigned.has(j)&&matches(j)&&(f==='direct'?direct.has(j):f==='only'?!direct.has(j):true));
   if(ids.length)content+=(s.thoughts.length||f?`<div class="cap rest">${f==='only'?'Nur im Verzeichnis':f==='direct'?'Einzeln in der Vertiefung':'Ohne Zusammenfassung'}</div>`:'')+ids.map(j=>bottomStatement(s,i,j)).join('');
  }
  if(content)html+=`<section><h2>${h(s.title)}</h2>${content}</section>`;
 });
 $('#hits').innerHTML=html||'<p>Keine passenden Einträge.</p>';
}
function bottomStatement(s,i,j){
 const r=s.rows[j];if(!r)return '';
 return `<div class="entry"><div>${type(r)}<p>${h(r.text)}</p>${detailsMeta(r,S.meta)}</div>${plus(i+'-'+j)}</div>`;
}
const summaryChip='<span class="kind summaryChip">Zusammenfassung</span>';
function freitextRows(i){
 const s=C.sections[i];
 return s.main.map(e=>{
  if(e.kind!=='Synthese')return bottomStatement(s,i,e.index);
  const t=s.thoughts[e.index];if(!t)return '';
  return `<div class="entry syn"><div>${summaryChip}${ratingChip(t)}<p>${h(t.text)}</p>${detailsMeta(t,S.meta)}
  ${t.refs.length?`<details><summary>Zugehörige Aussagen</summary>${t.refs.map(j=>bottomStatement(s,i,j)).join('')}</details>`:''}</div>${plus(i+'-t'+e.index)}</div>`;
 }).join('');
}
function nestedText(k){
 const s=C.sections[k];
 return `<section class="nestedText" id="text${k}"><div class="cap">Textantworten</div><h2>${h(s.title)}</h2>${B('Alle Aussagen im Verzeichnis ›','browse('+k+')','link')}${freitextRows(k)}</section>`
}
function bottomDetail(){
 const s=C.sections[S.section],i=S.section;
 const main=freitextRows(i);
 return `<div class="cap">${h(s.theme)} · ${h(C.date)}</div><h1>${h(s.title)}</h1>
 ${s.question?`<div class="bridge"><div><small>Zugehörige Frage</small><p>${h(s.question)}</p></div></div>`:''}
 ${B('Alle Aussagen im Verzeichnis ›','browse('+i+')','link')}<section>${main||'<p>Keine ausgewählten Aussagen.</p>'}</section>`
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
 <div class="row kinds"><small>Aussageart</small>${chips(m.kinds,'toggleKind')}</div><div class="fields">${field('Frage','question',qq,'Alle Fragen')}${field('Thema','topic',topics,'Alle Themen')}${S.origins?field('Herkunft','origin',origins,'Alle Herkünfte'):''}${field('Angesprochene Ebene','target',targets,'Alle Ebenen')}
 ${S.meta?`<label>Personen je Eintrag<select onchange="setDir('min',+this.value)">${options([[0,'Alle'],[1,'Ab 1'],[2,'Ab 2'],[5,'Ab 5']],m.min)}</select></label>`:''}</div>
 <p class="hint">Mehrere Arten erweitern die Auswahl. Die übrigen Filter grenzen sie ein.</p></section><div id="hits"></div>`
}
const fmtN=n=>String(n).replace(/\B(?=(\d{3})+(?!\d))/g,'’')
function filterRows(){
 let m=S.filter,terms=simple(m.q).split(' ').filter(Boolean);
 let list=indexOfRows().filter(({r,i,words,key})=>(m.question===''||+m.question===i)&&(!m.topic||r.group===m.topic)&&(!m.kinds.length||m.kinds.includes(stripKind(r.kind)))&&(!S.origins||!m.origin||(r.origin||'').split(', ').includes(m.origin))&&(!m.target||(r.target||'').split(', ').includes(m.target))&&(!S.meta||!m.min||r.people>=m.min)&&(!m.selected||inDeck(key))&&terms.every(t=>words.includes(t)));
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
 let sorted=[['group','Frage und Thema'],['kind','Aussageart'],['alpha','Text A–Z']];if(S.meta)sorted.splice(1,0,['down','Meiste Personen zuerst'],['up','Wenigste Personen zuerst']);if(S.origins)sorted.splice(1,0,['origin','Herkunft']);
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
 const text=S.mode==='text';
 const groups=new Map();
 function add(theme,value,label,order,active){
  if(!groups.has(theme))groups.set(theme,[]);
  groups.get(theme).push({value,label,order,active})
 }
 C.groups.forEach(g=>[...g.scale,...g.mc].forEach(x=>{
  const row=last(x);
  add(g.name,x,row.label,row.sort_order||0,!text&&S.q===x)
 }));
 C.sections.forEach((s,i)=>{
  if(linkedCard(i)<0)add(s.theme,'t'+i,s.nav,s.order,text&&i===S.section)
 });
 const names=[...groups.keys()].sort((a,b)=>Number(a==='Weitere Fragen')-Number(b==='Weitere Fragen'));
 const choices=names.map(name=>`<optgroup label="${h(name)}">${groups.get(name).sort((a,b)=>a.order-b.order).map(x=>
  `<option value="${x.value}" ${x.active?'selected':''}>${h(x.label)}</option>`).join('')}</optgroup>`).join('');
 const chooser=choices?`<select aria-label="Frage" class="chooser" onchange="this.value.startsWith('t')?openItem(+this.value.slice(1)):number(+this.value)">${choices}</select>`:'';
 return chooser+(text?textDetail():numbers())
}
// Only use values already released for this chart and its visible time window.
function tipAttrs(label,rows,foot=''){
 const description=[label,...rows.map(row=>row.join(' · ')),foot].filter(Boolean).join('. ');
 return ' tabindex="0" aria-label="'+h(description)+'" data-chart-tip="'+h(JSON.stringify([label,rows,foot]))+'"'
}
function valueTip(label,r,ci){
 if(!Number.isFinite(r.top2))return '';
 const rows=[[r.wave,pct(r.top2)]];
 if(Number.isFinite(r.mean))rows.push(['Mittelwert',f(r.mean,2)]);
 if(Number.isFinite(r.n))rows.push(['Gültige Antworten',r.n]);
 if(ci&&interval(r))rows.push(['95%-Intervall',interval(r).map(v=>f(v)).join('–')+' %']);
 return tipAttrs(label,rows,ci&&complete(r)?'Alle Eingeladenen haben geantwortet.':'')
}
function seriesTip(i,label,data){
 const rows=data.map((r,j)=>[r.wave,Number.isFinite(r.top2)?pct(r.top2):'–',delta(i,[data[j-1],r])]);
 const changed=data.some((r,j)=>Number.isFinite(r.top2)&&Number.isFinite(data[j-1]?.top2)&&wordingChanged(i,data[j-1],r));
 return tipAttrs(label,rows,'Δ in Prozentpunkten zur Vorwelle.'+(changed?' Gestrichelt bedeutet geänderter Wortlaut.':''))
}
let tipOwner=null,tipBox=null;
function hideTip(){
 tipBox?.remove();tipBox=null;tipOwner=null
}
function showTip(owner){
 if(!owner||owner===tipOwner)return;
 hideTip();
 const [label,rows,foot]=JSON.parse(owner.dataset.chartTip);
 tipOwner=owner;
 const box=tipBox=document.createElement('div');
 box.className='chartTip';box.setAttribute('role','tooltip');
 box.innerHTML='<strong>'+h(label)+'</strong><div class="tipGrid">'+
  (rows[0].length===3?'<small>Welle</small><small>Zustimmung</small><small>Δ</small>':'')+
  rows.map(row=>row.map((v,j)=>'<span class="col'+j+'">'+h(v)+'</span>').join('')).join('')+'</div>'+
  (foot?'<small>'+h(foot)+'</small>':'');
 box.style.setProperty('--cols',rows[0].length);
 document.body.append(box);
 const r=owner.getBoundingClientRect(),w=box.offsetWidth,b=box.offsetHeight;
 const x=Math.max(8,Math.min(innerWidth-w-12,r.left+(r.width-w)/2));
 const y=r.top>=b+16?r.top-b-8:r.bottom+8;
 box.style.left=x+'px';box.style.top=Math.max(8,Math.min(innerHeight-b-8,y))+'px'
}
const tipTarget=e=>e.target.closest?.('[data-chart-tip]');
document.addEventListener('pointerover',e=>{if(e.pointerType==='mouse')showTip(tipTarget(e))});
document.addEventListener('pointerout',e=>{
 if(e.pointerType==='mouse'&&tipOwner&&tipTarget(e)===tipOwner&&!tipOwner.contains(e.relatedTarget))hideTip()
});
document.addEventListener('pointerdown',e=>{if(!tipTarget(e))hideTip()});
document.addEventListener('click',e=>showTip(tipTarget(e)));
document.addEventListener('focusin',e=>{
 const owner=tipTarget(e);
 if(owner)requestAnimationFrame(()=>{if(document.activeElement===owner)showTip(owner)})
});
document.addEventListener('focusout',e=>{if(tipTarget(e)===tipOwner)hideTip()});
document.addEventListener('keydown',e=>{if(e.key==='Escape')hideTip()});
// Scrolling can move a chart under a stationary pointer without a new
// pointerover. Reopen on the first real mouse movement after scrolling.
document.addEventListener('scroll',()=>{
 hideTip();
 document.addEventListener('pointermove',resumeHover,{once:true})
},true);
function resumeHover(e){if(e.pointerType==='mouse')showTip(tipTarget(e))}

window.addEventListener('resize',hideTip);
const meter=(v,mc=false,star=false,attrs="")=>!Number.isFinite(v)?'<span>–</span>':`<div class="meter"${attrs}><div class="track ${mc?'mc':''}"><i style="width:${v}%"></i></div><b>${pct(v)}${star?'*':''}</b></div>`;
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
 return {parent:p?.parent??S.parent,total:p?.total??S.total,ci:p?p.ci:S.ci,start:Math.min(latest,Math.max(0,p?.start??S.windows[i]??latest))}
}
function chartRows(i,onSlide=false){
 const start=viewPrefs(i,onSlide).start;return C.data[i].h.slice(start,start+TREND_LIMIT)
}
function captureChart(key){
 if(/^h\d+$/.test(key))S.chartSlides[+key.slice(1)]=viewPrefs(+key.slice(1));
 if(/^o\d+$/.test(key))S.chartSlides[key]={ci:S.ci,oe:S.oe,parent:S.parent,total:S.total}
}
function oeIntervals(i){return S.chartSlides['o'+i]?.ci??S.ci}
function slideControls(key){
 const i=+key.slice(1);
 if(key[0]==='h')return chartControls(i,true);
 if(![last(i),...visibleUnits(i,true)].some(r=>interval(r)||complete(r)))return '';
 return `<label class="ciToggle"><input type="checkbox" ${oeIntervals(i)?'checked':''} onchange="S.chartSlides['o${i}']={...S.chartSlides['o${i}'],ci:this.checked};mark();refreshDraft()">95%-Intervalle im OE-Vergleich auf der Folie</label>`
}
function refreshDraft(){$('#draftview').innerHTML=slideHTML();scaleFrames()}
function chartChange(i,slide,key,value){
 if(slide)S.chartSlides[i]={...viewPrefs(i,true),[key]:value};
 else S.windows[i]=value;
 mark();
 if(slide){refreshDraft();$('#slideprefs'+i).innerHTML=chartControls(i,true)}
 else {$('main').innerHTML=detail();observeReferences();}
}
function slideHTML(){return slide(S.deck[S.editing],S.editing)}
function chartControls(i,onSlide=false){
 let p=viewPrefs(i,onSlide),a=C.data[i].h,n=a.length,lastStart=windowStart(i),available=a.some(r=>interval(r)||complete(r));
 const change=`chartChange(${i},${onSlide},`;
 let pick=onSlide&&available?`<label class="ciToggle"><input type="checkbox" ${p.ci?'checked':''} onchange="${change}'ci',this.checked)">95%-Intervalle${onSlide?' auf der Folie':''}</label>`:'';
 if(lastStart){
 const nav=(txt,to,name)=>B(txt,change+"'start',"+to+")",'',`aria-label="${name}" ${to<0||to>lastStart||to===p.start?'disabled':''}`);
 pick+=`<div class="waveSteps">${nav('‹',p.start-1,'Eine Welle zurück')}<span aria-live="polite">Wellen ${p.start+1}–${p.start+TREND_LIMIT} von ${n}</span>${nav('›',p.start+1,'Eine Welle vor')}${nav('Aktuell',lastStart,'Neueste Wellen')}</div>`
 }
 return pick
}
const complete=r=>r.complete_population===true&&Number.isFinite(r.top2);
const censusNote='* Alle Eingeladenen haben diese Frage beantwortet. Deshalb entfällt das 95%-Intervall.';
function interval(r){
 if(complete(r))return null;
 const c=r.top2_ci95;return c&&c.length===2&&c.every(Number.isFinite)&&c[0]<=r.top2&&c[1]>=r.top2?c:null
}
const ciCaption=r=>'95%-Konfidenzintervall '+interval(r).map(x=>f(x)).join('–')+' %';
function wordingChanged(i,a,b){
 if(C.data[i].sameWording)return false;
 const clean=text=>(text||'').replace(/[\u200b\ufeff]/g,'').replace(/\s+/g,' ').trim();
 return clean(a.wording)!==clean(b.wording)
}
function axisLabel(r,multi,n){
 const label=dateLabel(r,multi),limit=n>=5?8:12;
 return '<title>'+h(r.wave)+'</title>'+h(label.length>limit?label.slice(0,limit-1)+'…':label)
}
const refColor={parent:'#a54000',total:'#007564'};
const refSymbol={parent:'◆',total:'■'};
function trendReferences(i,slide){
 const prefs=viewPrefs(i,slide),waves=chartRows(i,slide);
 return C.data[i].references.filter(x=>prefs[x.kind]).map(x=>({...x,
  points:waves.map(w=>x.rows.find(r=>r.wave===w.wave))
 })).filter(x=>x.points.some(Boolean))
}
function line(i,mini=false,onSlide=false,full=C.data[i].h,caption=last(i).label){
 const axisRows=mini?axis().slice(-MINI_LIMIT):chartRows(i,onSlide);
 const data=mini?axisRows.map(a=>full.find(r=>r?.wave===a.wave)||{wave:a.wave}):axisRows;
 const n=data.length,valid=data.filter(r=>r&&Number.isFinite(r.top2)),ci=!mini&&viewPrefs(i,onSlide).ci;
 const refs=mini?[]:trendReferences(i,onSlide);
 const depth=ci&&!onSlide?36:0;
 const w=mini?88:560,H=mini?30:244+depth+(refs.length?24*(1+refs.length):0),left=mini?6:82,right=mini?82:516;
 const X=j=>n>1?left+j*(right-left)/(n-1):(left+right)/2,Y=v=>mini?26-v*.22:185+depth-(1.45+depth/100)*v;
 const title=r=>h(r.wave)+' · '+pct(r.top2)+(ci&&complete(r)?' · Vollerhebung':ci&&interval(r)?' · '+ciCaption(r):'');
 const label=valid.map(title).join(' / ')||'Keine Daten in diesem Zeitraum';
 let a=`<svg class="${mini?'spark':n>4?'trend dense':'trend'}" viewBox="0 0 ${w} ${H}" ${mini?'width="88" height="30"':''} role="${mini||onSlide?'img':'group'}"${mini&&valid.length?seriesTip(i,caption,data):' aria-label="'+label+'"'}>${onSlide?'<title>'+label+'</title>':''}`;
 if(!mini)for(let v of [0,50,100])a+=`<path d="M42 ${Y(v)}H551" stroke="#d6e3ed"/><text x="36" y="${Y(v)+5}" font-size="13" text-anchor="end" fill="#526d81">${v}%</text>`;
 // Each series has a dedicated value row, even when several points coincide.
 if(refs.length){
  const series=[{points:data,label:C.unit},...refs];
  series.forEach(({points,kind,label},index)=>{
   const color=refColor[kind]||'#003e6b',base=254+depth+24*index;
   a+='<text x="12" y="'+base+'" fill="'+color+'" font-weight="bold" font-size="15">'+(index+1)+'</text>';
   points.forEach((r,j)=>{
    const value=Number.isFinite(r?.top2)?pct(r.top2)+(!kind&&ci&&complete(r)?'*':''):'–';
    a+='<text text-anchor="middle" x="'+X(j)+'" y="'+base+'" fill="'+color+'" font-weight="bold" font-size="15">'+value+'</text>';
    if(!kind||!r)return;
    const prev=points[j-1];
    if(prev)a+='<line x1="'+X(j-1)+'" y1="'+Y(prev.top2)+'" x2="'+X(j)+'" y2="'+Y(r.top2)+'" stroke="'+color+'" stroke-width="2" '+(wordingChanged(i,prev,r)?'stroke-dasharray="5 4"':'')+'/>';
    a+='<g transform="translate('+X(j)+' '+Y(r.top2)+')" fill="'+color+'"><title>'+h(label)+' · '+h(r.wave)+' · '+value+'</title>'+(kind==='parent'?'<path d="M0 -8L8 0 0 8 -8 0Z"/>':'<rect x="-6" y="-6" width="12" height="12"/>')+'</g>'
   })
  })
 }
 data.forEach((r,j)=>{
  let prev=data[j-1];if(!r||!prev||!Number.isFinite(r.top2)||!Number.isFinite(prev.top2))return;
  a+=`<line x1="${X(j-1)}" y1="${Y(prev.top2)}" x2="${X(j)}" y2="${Y(r.top2)}" stroke="#006eac" stroke-width="${mini?2:3}" ${wordingChanged(i,prev,r)?'stroke-dasharray="5 4"':''}/>`
 });
 const multi=!mini&&needsMonths(data);
 data.forEach((r,j)=>{
  if(!r||!Number.isFinite(r.top2)){if(!mini&&r)a+=`<text x="${X(j)}" y="${210+depth}" text-anchor="middle" font-size="16">${axisLabel(r,multi,n)}</text>`;return;}
  let x=X(j),y=Y(r.top2),limits=ci&&interval(r);
  const upper=limits?Y(limits[1]):y,lower=limits?Y(limits[0]):y;
  a+=`<g${mini||onSlide?'':' role="img"'+valueTip(caption,r,ci)}>${onSlide?'<title>'+title(r)+'</title>':''}`;
  if(limits)a+=`<path class="ciBar" d="M${x} ${upper}V${lower}M${x-6} ${upper}h12M${x-6} ${lower}h12" fill="none" stroke="#385c71" stroke-width="2.2"/>`;
  a+=`<circle cx="${x}" cy="${y}" r="${mini?2.8:limits?3.8:5.5}" fill="#00669f"/>`;
  if(!mini)a+=(refs.length?"":`<text class="value" x="${x}" y="${Math.min(upper-11,y-15)}" text-anchor="middle" font-size="${n>5?17:19}" font-weight="bold" fill="#003e6b" stroke="white" stroke-width="4" paint-order="stroke">${pct(r.top2)}${ci&&complete(r)?'*':''}</text>`)+`<text x="${x}" y="${210+depth}" text-anchor="middle" font-size="16" fill="#254458">${axisLabel(r,multi,n)}</text><text x="${x}" y="${230+depth}" text-anchor="middle" font-size="14" fill="#526d81">n = ${r.n??'–'}</text>`;
  if(!mini&&!onSlide)a+=`<rect x="${x-28}" y="0" width="56" height="${H}" fill="transparent"/>`;
  a+='</g>'
 });
 const legend=refs.length?'<div class="refLegend">'+[ {label:C.unit},...refs ].map((x,j)=>'<span style="color:'+(refColor[x.kind]||'#003e6b')+'">'+(j+1)+' '+(refSymbol[x.kind]||'●')+' '+h(x.label)+'</span>').join('')+'</div>':'';
 return legend+a+'</svg>'
}
function historyPanel(i){
 const title='Zustimmung im Zeitverlauf';
 return block(title,'h'+i,`<div class="chartctrl" id="chartctrl${i}">${chartControls(i)}</div><div class="plot"><div class="plotleft">${line(i)}</div>${comparison(i,true)}</div>${note(i)}`)
}
function note(i,onSlide=false){
 const rs=chartRows(i,onSlide),distinct=new Map(),bits=[];
 if(viewPrefs(i,onSlide).ci&&rs.some(interval))bits.push('<span class="ciLegend">Vertikale Linien zeigen die 95%-Konfidenzintervalle.</span>');
 if(viewPrefs(i,onSlide).ci&&rs.some(complete))bits.push(censusNote);
 for(const r of rs)if(r.top2!=null&&wordingChanged(i,r,last(i))){if(!distinct.has(r.wording))distinct.set(r.wording,[]);distinct.get(r.wording).push(h(r.wave))}
 for(const [v,waves] of distinct)bits.push(waves.join(', ')+' · Abweichender Wortlaut «'+h(v)+'»');
 return bits.map(x=>'<p class="hint">'+x+'</p>').join('')
}
function compareMeter(r,show,attrs){
 const limits=show&&interval(r);if(!limits)return meter(r.top2,false,show&&complete(r),attrs);
 const info=ciCaption(r);
 return `<div class="meter withCI"${attrs}><div class="track"><i style="width:${r.top2}%"></i><span class="range" style="left:${limits[0]}%;width:${limits[1]-limits[0]}%"></span></div><b>${pct(r.top2)}</b><small class="ciExact">${info.replace('95%-Konfidenzintervall ','')}</small></div>`
}
function comparison(i,history,slide=false){
 const units=history?[]:visibleUnits(i,slide),refs=units.filter(r=>r.reference);
 const data=history?chartRows(i):[last(i),...units.filter(r=>!r.reference)],ci=slide?oeIntervals(i):history?viewPrefs(i,false).ci:S.ci;
 const hints=[];
 if(!history&&ci&&data.some(interval))hints.push('Die Querlinien in den Balken zeigen die 95%-Konfidenzintervalle.');
 if(!history&&ci&&data.some(complete))hints.push(censusNote);
 const trends=!history&&!slide&&S.hist&&hasHistory();
 const columns=[history?'Welle':'Einheit','Zustimmung',...(trends?[smallHeader(),'Δ '+previousLabel()]:[]),'Ø','n'];
 const rows=data.map((r,j)=>{
  if(r.withheld)return [h(r.unit)+'<div class="withheld">Nicht ausgewiesen</div>',...columns.slice(1).map(()=> '')];
  const extra=[];
  if(trends){
   const series=j===0?C.data[i].h:axis().map(w=>w.wave===r.wave?r:r.history?.find(t=>t.wave===w.wave));
   const enough=series.slice(-MINI_LIMIT).filter(t=>Number.isFinite(t?.top2)).length>=2;
   extra.push(enough?line(i,true,false,series,j===0?C.unit:r.unit):'–',delta(i,series))
  }
  const attrs=slide?'':valueTip(history?last(i).label:j===0?C.unit:r.unit,r,ci);
  return [h(history?r.wave:j===0?C.unit:r.unit),history?meter(r.top2,false,ci&&complete(r),attrs):compareMeter(r,ci,attrs),...extra,f(r.mean,2),r.n??'–']
 });
 if(trends)hints.push('Δ '+previousLabel()+' in Prozentpunkten');
 let result=table(columns,rows);
 if(refs.length){
  const legend=refs.map(r=>'<span style="color:'+refColor[r.reference]+'">┃ '+h(r.unit)+' '+pct(r.top2)+'</span>').join('');
  const lines=refs.map(r=>'<i class="referenceLine" data-value="'+r.top2+'" style="background:'+refColor[r.reference]+'"></i>').join('');
  result='<div class="refLegend">'+legend+'</div><div class="refPlot">'+result+lines+'</div>'
 }
 return (trends?'<div class="oeTrends">'+result+'</div>':result)+hints.map(t=>'<p class="hint oeCI">'+t+'</p>').join('')
}

const block=(title,id,body)=>`<section><div class="row split"><h2>${title}</h2>${id?plus(id):''}</div>${body}</section>`;
function table(cols,rows){return '<div class="sheet"><table><thead><tr>'+cols.map(c=>'<th'+(c.includes('Zustimmung')||c==='Anteil'?' class="w"':'')+'>'+c+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}

function delta(i,a=C.data[i].h){
 const now=a[a.length-1]?.top2,previous=a[a.length-2]?.top2;
 if(now==null||previous==null)return '–';
 const d=now-previous;
 return Math.abs(d)<.05?'0,0':(d>0?'+':'−')+f(Math.abs(d))
}
function overview(k,slide=false){
 const g=C.groups[k],has=g.scale.some(i=>C.data[i].h.length>1),spark=has&&!slide&&S.hist,diff=has&&(slide||S.hist);
 return table(['Frage','Zustimmung',...(spark?[smallHeader()]:[]),...(diff?['Δ '+previousLabel()]:[]),...(S.avg&&!slide?['Ø']:[]),...(S.n||slide?['n']:[])],
 g.scale.map(i=>{let r=last(i);return [slide?h(r.label):B(h(r.label)+' ›','number('+i+')','question'),meter(r.top2,false,false,slide?'':valueTip(r.label,r,false)),...(spark?[line(i,true)]:[]),...(diff?[delta(i)]:[]),...(S.avg&&!slide?[f(r.mean,2)]:[]),...(S.n||slide?[r.n??'–']:[])]})).replace(/<(td|th)>(?=(?:\d{4}–\d{2}|Verlauf)<\/th>|<svg class="spark")/g,'<$1 class="sparkcol">')+(diff?'<p class="hint">Δ '+previousLabel()+' in Prozentpunkten</p>':'')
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
// Strip an existing chapter prefix only where the overview supplies a number.
function chapterHeading(name,i){
 const number=String(i+1).padStart(2,'0');
 const title=name.trim().replace(/^(\d{2})(?:\s*[.:)·|_–—-]\s*|\s+)(?=[^\d\s])/,
  (prefix,digits)=>digits===number||digits.startsWith('0')?'':prefix);
 return '<span class="chapter">'+number+'</span>'+h(title||name)
}
function home(){
 return `<div class="hero"><div><div class="cap">${h(C.title)} · ${h(C.date)}</div><h1>Ergebnisse im Überblick</h1></div>${participation()}</div>
 <div class="row split intro"><div class="row">${C.data.length||C.sections.length?B('Zur Vertiefung ›',"go('detail')",'link'):''}${C.sections.length?B('Zum Aussagenverzeichnis ›','allTexts()','link'):''}</div><div class="row">${C.participation.children.length?B('Rücklauf nach Einheit','showParticipation()','link'):''}<small>Teilnahme</small>${plus('p')}</div></div>
 <p class="note">Zustimmung umfasst die Skalenwerte 4 und 5. n steht für die gültigen Antworten.${hasHistory()&&S.hist?' Die Linien zeigen die letzten '+Math.min(MINI_LIMIT,axis().length)+' Wellen auf einer Skala von 0 bis 100 %. Gestrichelte Abschnitte markieren einen geänderten Wortlaut.':''}</p>
 ${C.groups.map((g,i)=>(g.scale.length?block(chapterHeading(g.name,i),'g'+i,overview(i)):'<h2>'+h(g.name)+'</h2>')+g.mc.map(mc).join('')).join('')}
 ${C.sections.length?`<div class="row split" id="texts"><h2>Textantworten im Überblick</h2>${B('Nach oben ↑','scrollTo(0,0)','link')}</div>
 ${textHome()}
 ${S.brief?C.sections.map((s,i)=>s.thoughts.length?block(B(h(s.title)+' ›','openItem('+i+')','question'),null,thoughts(s,i,false)):'').join(''):''}`:''}`
}
function thoughts(s,i,refs=true){return s.thoughts.map((t,j)=>`<div class="entry${C.bottom?' syn':''}"><div>${C.bottom?summaryChip+ratingChip(t):''}<p>${h(t.text)}</p>${detailsMeta(t,S.meta)}${refs?`<details><summary>Zugehörige Aussagen</summary>${t.refs.map(k=>`<div class="entry"><div>${type(s.rows[k])}<p>${h(s.rows[k].text)}</p>${detailsMeta(s.rows[k],S.meta)}</div>${plus(i+'-'+k)}</div>`).join('')}</details>`:''}</div>${plus(i+'-t'+j)}</div>`).join('')}

function numbers(){
 if(!C.data.length)return '<p>Keine ausweisbaren quantitativen Ergebnisse.</p>';let i=S.q,r=last(i),c=C.data[i],j=C.jump[i],mcq=r.type!=='scale';
 return `<div class="cap">${h(r.theme)} · ${h(r.wave)}</div><h1>${h(r.label)}</h1><p class="lead">${h(r.wording)}</p>
 ${!mcq?`<div class="cnt spaced"><span><b>${pct(r.top2)}${S.ci&&c.h.length===1&&complete(r)?'*':''}</b> Zustimmung</span><span>Ø ${f(r.mean,2)}</span><span>n = ${r.n??'–'}</span>${S.ci&&c.h.length===1&&interval(r)?'<span>95%-Intervall '+r.top2_ci95.map(x=>f(x)).join('–')+' %</span>':''}${plus('k'+i)}</div>${S.ci&&c.h.length===1&&complete(r)?'<p class="hint">'+censusNote+'</p>':''}`:''}
 ${j?.length?`<div class="bridge"><small>Zu den Textantworten</small>${j.map(k=>C.bottom
  ?B(h(C.sections[k].title)+' ↓',"document.getElementById('text"+k+"').scrollIntoView()",'link')
  :B(h(C.sections[k].title)+' ›','openItem('+k+')','link')).join('')}</div>`:''}
 ${mcq?mc(i)+(c.h.length>1?'<p class="note">Die Optionen unterscheiden sich je Welle. Die Ergebnisse stehen deshalb getrennt.</p>'+c.h.slice(0,-1).filter(x=>x.n).reverse().map(x=>block(h(x.wave),null,multiTable(x))).join(''):''):
 (c.h.length>1?historyPanel(i):'')+
 (visibleUnits(i).length?block('OE-Vergleich · '+h(r.wave),'o'+i,comparison(i,false)+'<p class="hint">Ergebnisse ab fünf gültigen Antworten pro Frage.</p>'):'')}
 ${C.bottom&&j?j.map(nestedText).join(''):''}`
}
function textHome(){
 if(C.bottom)return `<section class="textIndex">
  <div class="indexHead"><span>Frage</span><span>Zusammenfassungen</span><span>Einzelaussagen im Verzeichnis</span></div>
  ${C.sections.map((s,i)=>{
   const n=s.thoughts.length,m=s.rows.length;
   const counts=n+(n===1?' Zusammenfassung':' Zusammenfassungen')+', '+m+(m===1?' Einzelaussage':' Einzelaussagen');
   return `<button class="indexRow" onclick="openItem(${i})" aria-label="${h(s.title)} · ${counts}">
    <span>${h(s.title)}</span><span class="total">${n}<span class="mobileN"> ${n===1?'Zusammenfassung':'Zusammenfassungen'}</span></span>
    <span class="total">${m}<span class="mobileN"> ${m===1?'Einzelaussage':'Einzelaussagen'}</span></span><span aria-hidden="true">›</span>
   </button>`
  }).join('')}
  <div class="indexFoot">${B('Alle Aussagen durchsuchen ›','allTexts()','link')}</div></section>`;
 let groups=['Frage','Eigenständiges Thema'].map(kind=>{
 let contents=C.sections.map((s,i)=>s.kind!==kind?'':`<div class="tr">${B(h(s.title),'openItem('+i+')','link')}${['people','total'].map((x,j)=>`<div class="n">${s[x]!=null?`<strong data-label=" ${j?'Aussagen':'Personen'}">${s[x]}</strong>`:''}</div>`).join('')}<span class="extra">${label(s)}</span>${B('›','openItem('+i+')','jump','aria-label="Öffnen – '+h(s.title)+'"')}</div>`).join('');
 return contents?`<section><h2>${kind==='Frage'?'Nach Frage':'Eigenständige Themen'}</h2><div class="table"><div class="tr th"><span>${kind}</span><span class="n">Personen</span><span class="n">Aussagen</span><span>Im Bericht</span><span></span></div>${contents}</div></section>`:''}).join('');
 return groups
}
function counts(s){return `<div class="cnt spaced">${s.people!=null?'<span><b>'+s.people+'</b> Personen</span>':''}${s.total!=null?'<span><b>'+s.total+'</b> Aussagen <em>insgesamt</em></span>':''}${s.target?'<small>Angesprochen: '+h(s.target)+'</small>':''}</div>`}
function detailsMeta(r,show=true){
 let what=[r.target?'Angesprochen: '+h(r.target):'',show&&r.people!=null?'<b>'+r.people+(r.people===1?' Person':' Personen')+'</b>':show&&r.refs?'[Anzahl Personen anonymisiert]':'',S.origins&&r.origin?'Herkunft: '+h(r.origin):''].filter(Boolean);
 return what.length?'<div class="meta">'+what.map(x=>'<span>'+x+'</span>').join('')+'</div>':''
}
function textDetail(){
 if(C.bottom)return bottomDetail();
 let s=C.sections[S.section],sample=s.mode==='sample'||s.mode==='all'&&!S.full;
 let switcher=s.mode==='all'?`<div class="switch">${B('Beispiele ('+s.rows.filter(r=>r.example).length+')','scope(false)',!S.full?'on':'')}${B('Alle Aussagen'+(s.total?' ('+s.total+')':''),'scope(true)',S.full?'on':'')}</div>`:`<h2>${sample?s.rows.length+' ausgewählte Beispiele':'Alle Aussagen'}</h2>`;
 let gs=[...new Set(s.rows.map(r=>r.group).filter(Boolean))];
 return `<div class="cap">${s.kind} · ${h(C.unit)}</div><h1>${h(s.title)}</h1><p>${h(s.question)}</p>${counts(s)}${B('Im Verzeichnis öffnen ›','browseHere()','link')}
 ${s.card?B('Zur Skalenfrage ›','number('+(Number(s.card.slice(1))-1)+')','link'):''}${s.thoughts.length?`<div class="summary"><h2>Zusammenfassung</h2><p class="hint">Bezieht sich auf alle ${s.total} Aussagen.</p>${thoughts(s,S.section)}</div>`:''}
 <section>${switcher}${sample?'<p class="hint">Die Beispiele sind Teil der Gesamtzahl. Ihre Reihenfolge und Auswahl sagen nichts darüber aus, wie verbreitet die Meinungen sind.</p>':s.mode==='all'?'<p class="hint">Die Beispiele sind in der vollständigen Liste enthalten und markiert.</p>':''}
 ${!sample&&s.rows.length>5?`<div class="filters"><input type="search" id="search" placeholder="In den Aussagen suchen" aria-label="In den Aussagen suchen" value="${h(S.query)}" oninput="S.query=this.value;rows()">${gs.length?`<select aria-label="Unterthema" onchange="S.part=this.value;rows()"><option value="">Alle Unterthemen</option>${gs.map(x=>`<option ${x===S.part?'selected':''}>${h(x)}</option>`).join('')}</select>`:''}</div>`:''}
 <div class="row kinds" id="localKinds">${chips(S.localKinds,'localKind')}</div><span class="smallhelp" id="localCount"></span><div class="spaced" id="entries"></div></section>`
}
function scope(full){S.full=full;S.query=S.part='';render()}
function rows(){
 if(C.bottom)return;
 const s=C.sections[S.section],sample=s.mode==='sample'||s.mode==='all'&&!S.full;
 let prev='',matches=0;let result=s.rows.map((r,i)=>{if(S.localKinds.length&&!S.localKinds.includes(stripKind(r.kind)))return '';
 if(sample&&!isExample(s,r))return '';
 if(!sample&&((S.part&&r.group!==S.part)||!simple(S.query).split(' ').every(t=>simple([r.text,r.group,s.title].join(' ')).includes(t))))return '';
 matches++;let head=!sample&&S.group&&r.group&&prev!==r.group?'<h3 class="sub">'+h(r.group)+'</h3>':'';prev=r.group;
 return `${head}<div class="entry"><div>${type(r)}${!sample&&r.example?' <small>· Beispiel</small>':''}<p>${h(r.text)}</p>${detailsMeta(r,S.meta)}</div>${plus(S.section+'-'+i)}</div>`}).join('');
 $('#localCount').textContent=(S.query||S.part||S.localKinds.length)?matches+' Treffer'+(sample?' in den Beispielen':''):'';$('#entries').innerHTML=result||'<p>Keine Treffer für diese Auswahl.</p>'
}

function content(key){
 let i=Number(key.slice(1).split('_')[0]),t=key[0];
 if(key.includes('-')){
  let [idx,n]=key.split('-'),s=C.sections[idx],thought=n.startsWith('t'),a=thought?null:s.rows[n];
  return {title:s.title,tag:thought?'Zusammenfassung':isExample(s,a)?'Ausgewähltes Beispiel':'Aussage',text:thought?s.thoughts[Number(n.slice(1))].text:a.text,txt:true,context:s.title,target:a?.target,kind:a?type(a):ratingChip(s.thoughts[Number(n.slice(1))]),meta:a?detailsMeta(a,S.meta):thought?detailsMeta(s.thoughts[Number(n.slice(1))],S.meta):''}
 }
 if(key==='p1')return {title:'Rücklauf nach Einheit',html:participationTable(),tag:'Teilnahme',large:true};
 if(t==='p')return {title:'Teilnahme und Rücklauf',html:participation(),tag:'Teilnahme'};
 if(t==='g')return {title:C.groups[i].name,html:overview(i,true),tag:'Überblick',large:true};
 let r=last(i),p=+key.split('_')[1];
 if(t==='m')return {title:r.label,tag:'Mehrfachauswahl · Teil '+(p+1),context:r.wording,html:multiTable(r,p),large:true};
 return {title:r.label,tag:({k:'Zustimmung',h:'Zeitverlauf',o:'OE-Vergleich'})[t],context:r.wording,large:t==='o',html:t==='k'?`<div class="focus">${pct(r.top2)}</div><p>Ø ${f(r.mean,2)} · n = ${r.n??'–'}</p>`:t==='h'?line(i,false,true)+note(i,true):comparison(i,false,true)}
}
function fits(keys){
 let large=keys.filter(x=>content(x).large).length,charts=keys.filter(x=>x[0]==='h').length;
 return large?keys.length===1:keys.length<=(charts?2:3)
}
const draft=(key='')=>({keys:key?[key]:[],title:'',body:''});
function defaultTitle(a){return a.keys.length===0?'Eigene Folie':a.keys.length===1?content(a.keys[0]).title:new Set(a.keys.map(k=>content(k).title)).size===1?content(a.keys[0]).title:'Ergebnisse im Gespräch'}
function pick(key){
 let j=S.deck.findIndex(x=>x.keys.includes(key)),a=$('#drawer');if(a.open)a.close();
 if(j>=0){
  if(!key.includes('-')){S.editing=j;go('deck');return}
  // Remove only this contribution. Keep other elements and handwritten slide content.
  const slide=S.deck[j];
  slide.keys=slide.keys.filter(k=>k!==key);
  if(!slide.keys.length&&!slide.title&&!slide.body){
   S.deck.splice(j,1);
   if(S.editing>j)S.editing--;
   S.editing=Math.max(0,Math.min(S.editing,S.deck.length-1))
  }
  mark(); document.querySelectorAll('[data-key="'+key+'"]').forEach(x=>x.outerHTML=plus(key));
  notify('Aus der Präsentation entfernt');return
 }
 let options=S.deck.map((x,i)=>fits([...x.keys,key])?B((i+1)+' · '+h(x.title||defaultTitle(x)),"insertKey('"+key+"',"+i+")",'dest'):'').filter(Boolean);
 if(!options.length)return insertKey(key,-1);
 a.innerHTML=`<div class="row split"><h2>Auf welche Folie?</h2>${B('Schliessen',"$('#drawer').close()",'link')}</div><p class="spaced">${h(content(key).title)}</p><div class="spaced">${B('Neue Folie',"insertKey('"+key+"',-1)",'primary')}</div><h3>Auf einer Folie ergänzen</h3>${options.join('')}<p class="hint">Bis zu drei kompakte Inhalte oder ein Zeitverlauf mit einem weiteren Inhalt. Tabellen füllen eine eigene Folie.</p>`;a.showModal()
}
function insertKey(key,j){
 if(inDeck(key))return;
 if(j<0){delete S.removed;S.deck.push(draft(key));j=S.deck.length-1}else if(fits([...S.deck[j].keys,key]))S.deck[j].keys.push(key);else return;
 captureChart(key);S.editing=j;$('#drawer').close();mark();document.querySelectorAll('[data-key="'+key+'"]').forEach(x=>x.outerHTML=plus(key));notify('Auf Folie '+(j+1)+' übernommen')
}
function edit(j){S.editing=j;render()}
function addOwn(){S.deck.push(draft());S.dirty=true;edit(S.deck.length-1);$('#heading').focus()}
function changeOrder(d){let j=S.editing;S.deck.splice(j+d,0,S.deck.splice(j,1)[0]);S.dirty=true;edit(j+d)}
function removeSlide(){S.removed={j:S.editing,slide:S.deck.splice(S.editing,1)[0]};S.dirty=true;edit(Math.max(0,Math.min(S.editing,S.deck.length-1)))}
function restoreSlide(){let r=S.removed;if(!r)return;r.slide.keys=r.slide.keys.filter(key=>!inDeck(key));let j=Math.min(r.j,S.deck.length);S.deck.splice(j,0,r.slide);delete S.removed;S.dirty=true;edit(j)}
function changePart(i,d){
 let a=S.deck[S.editing],k=a.keys.splice(i,1)[0];
 if(d===2)S.deck.splice(S.editing+1,0,draft(k));
 else if(d)a.keys.splice(i+d,0,k);
 else if(!a.keys.length&&!a.body&&!a.title){a.keys.push(k);return removeSlide()}
 S.dirty=true;render()
}
function combine(i){
 let a=S.deck[S.editing],b=S.deck[i];if(!b||b.body||b.title||!fits([...a.keys,...b.keys]))return;
 a.keys.push(...b.keys);S.deck.splice(i,1);S.dirty=true;edit(S.editing-(i<S.editing?1:0))
}
function updateField(k,v){
 S.deck[S.editing][k]=v;mark();refreshDraft();$('#item'+S.editing).textContent=(S.editing+1)+' · '+(S.deck[S.editing].title||defaultTitle(S.deck[S.editing]))
}
function deck(){
 let j=S.editing,a=S.deck[j];
 let head=`<div class="row split"><h1>Meine Folien</h1><div class="row">${B('Arbeitskopie speichern','work()')}${a?B('Vorschau','preview(S.editing)')+B('Präsentation exportieren','publish()','primary'):''}</div></div><div class="row split tools">${B('‹ Weitere Inhalte auswählen','go(S.back)','link')}${S.removed?B('Löschen rückgängig','restoreSlide()','link'):''}${B('+ Eigene Folie','addOwn()')}</div>`;
 if(!a)return head+'<section><h2>Welche Ergebnisse möchtest du zeigen?</h2><p class="hint">Wähle im Bericht «+ Folie» oder erstelle eine eigene Folie.</p>'+B('Zum Überblick ›',"go('home')",'link')+'</section>';
 let joins=S.deck.map((b,i)=>i!==j&&b.keys.length&&!b.body&&!b.title&&fits([...a.keys,...b.keys])?`<option value="${i}">${i+1} · ${h(defaultTitle(b))}</option>`:'').join('');
 return head+`<div class="layout"><aside class="rail deckrail"><div class="cap">Reihenfolge</div>${S.deck.map((x,i)=>B((i+1)+' · '+h(x.title||defaultTitle(x)),'edit('+i+')',j===i?'on':'','id="item'+i+'"')).join('')}<hr>${j?B('↑ Nach oben','changeOrder(-1)'):''}${j<S.deck.length-1?B('↓ Nach unten','changeOrder(1)'):''}${B('Folie löschen','removeSlide()','delete')}</aside>
 <div class="editing"><div class="window" id="draftview">${slide(a,j)}</div><p id="slideStatus" role="status" hidden></p>
 <section><h2>Folie ${j+1} bearbeiten</h2>
 <label>Überschrift<input id="heading" maxlength="90" value="${h(a.title)}" placeholder="${h(defaultTitle(a))}" oninput="updateField('title',this.value)"></label>
 ${a.keys.map((key,i)=>{let x=content(key);return `<div class="flat"><div class="grow"><b>${h(x.title)}</b><p class="hint">${h(x.tag)}${x.text?' · '+h(x.text):''}</p></div><div class="row">${i?B('↑','changePart('+i+',-1)','','aria-label="Element nach oben"'):''}${i<a.keys.length-1?B('↓','changePart('+i+',1)','','aria-label="Element nach unten"'):''}${a.keys.length>1?B('Abtrennen','changePart('+i+',2)'):''}${B('Entfernen','changePart('+i+',0)','link')}</div></div>`}).join('')}
 ${a.keys.filter(k=>/^[ho]\d+$/.test(k)).map(k=>`<div class="chartctrl" id="slideprefs${k.slice(1)}">${slideControls(k)}</div>`).join('')}
 ${joins?`<label>Weitere Folie integrieren<select onchange="if(this.value!=='')combine(+this.value)"><option value="">Passende Folie wählen …</option>${joins}</select></label>`:''}
 <label>Eigener Text oder Gesprächsfrage<textarea maxlength="420" rows="3" oninput="updateField('body',this.value)" placeholder="Was möchten wir im Team besprechen?">${h(a.body)}</textarea></label>
 <p class="hint">Eigene Ergänzungen werden separat ausgewiesen. Prüfe die Lesbarkeit und mögliche Rückschlüsse auf Personen vor der Weitergabe.</p></section></div></div>`
}
function slide(a,j){
 let parts=a.keys.map(content),n=parts.length;
 return `<article class="slide"><div class="inner"><div class="cap">Puls ${h(C.unit)} &nbsp; / &nbsp; ${h(C.date)}</div><h2>${h(a.title||defaultTitle(a))}</h2>
 <div class="panes panes${n}">${parts.map(v=>`<div class="piece"><div class="piecehead">${h(v.tag)}${(n>1||a.title)&&v.title!==v.context?' · '+h(v.title):''}</div>${v.context&&v.context!==(a.title||defaultTitle(a))?'<p class="contextline">'+h(v.context)+'</p>':''}${v.txt?`<div class="quote">${v.kind}<p>${h(v.text)}</p>${v.meta||''}</div>`:v.html}</div>`).join('')}</div>
 ${a.body?`<div class="own ${n?'':'solo'}"><b>Eigener Beitrag</b><p>${h(a.body)}</p></div>`:''}</div><footer>${parts.some(v=>v.txt)?'Rückmeldungen aus der Befragung':''} ${a.keys.some(k=>/^[kgho]/.test(k))?(parts.some(v=>v.txt)?' · ':'')+'Zustimmung 4–5 auf der Skala 1–5 · n = gültige Antworten':''}<b>${j+1} / ${S.deck.length}</b></footer></article>`
}
// Also embedded in standalone presentations. Measure in the unscaled 1280 × 720 frame.
// One continuous rule per reference. Work in local coordinates before slide scaling.
function alignReferences(scope){
 scope.querySelectorAll('.refPlot').forEach(box=>{
  const track=box.querySelector('.track'),body=box.querySelector('tbody');
  const lines=[...box.querySelectorAll('.referenceLine')];
  lines.forEach(el=>el.hidden=!track?.offsetWidth);
  if(!track?.offsetWidth)return;
  const rect=box.getBoundingClientRect(),scale=rect.width/box.offsetWidth;
  if(!scale)return;
  const bar=track.getBoundingClientRect(),area=body.getBoundingClientRect();
  const xs=lines.map(el=>(bar.left-rect.left+bar.width*Number(el.dataset.value)/100)/scale);
  lines.forEach((el,j)=>{
   const overlap=xs.length===2&&Math.abs(xs[0]-xs[1])<3;
   // Give coincident rules opposite edges, keeping the true bar length unchanged.
   const shift=overlap?(xs[0]<=xs[1]?1:-1)*(j?1:-1)*(3-Math.abs(xs[0]-xs[1]))/2:0;
   el.style.left=(xs[j]+shift)+'px';
   el.style.top=(area.top-rect.top)/scale+'px';
   el.style.height=area.height/scale+'px'
  })
 })
}
function fitFrame(win){
 const row=win.querySelector('.slide'),inner=row.querySelector('.inner');
 const style=getComputedStyle(row);
 const room=row.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom);
 const over=()=>inner.scrollHeight>room||inner.scrollWidth>inner.clientWidth+1;
 let size=30;
 inner.style.fontSize=size+'px';
 inner.style.removeProperty('--plotWidth');
 inner.classList.remove('compact');
 if(over()&&inner.querySelector('.trend')){
  for(const width of [760,680,600,540]){
   inner.style.setProperty('--plotWidth',width+'px');
   if(!over())break
  }
 }
 if(over()&&inner.querySelector('table'))inner.classList.add('compact');
 while(over()&&size>18)inner.style.fontSize=--size+'px';
 const status=over()?'overflow':size<22?'dense':'ok';
 win.dataset.fit=status;
 const scale=win.clientWidth/1280;
 row.style.transform='scale('+scale+')';win.style.height=720*scale+'px';
 alignReferences(win);
 return status
}
function scaleFrames(){
 document.querySelectorAll('.window').forEach(win=>{
  if(!win.clientWidth||!win.querySelector('.slide'))return;
  const status=fitFrame(win);
  if(win.id!=='draftview')return;
  const note=document.getElementById('slideStatus');
  note.hidden=status==='ok';note.dataset.fit=status;
  note.textContent=status==='overflow'?'Der Inhalt passt nicht auf die Folie. Kürze den Text oder verteile die Inhalte auf mehrere Folien.':status==='dense'?'Die Schrift ist klein. Prüfe die Lesbarkeit in der Vorschau.':''
 })
}
function inspectSlides(){
 const probe=document.createElement('div');
 probe.className='window slideProbe';probe.setAttribute('aria-hidden','true');
 document.body.append(probe);
 try{
  return S.deck.map((a,j)=>{probe.innerHTML=slide(a,j);return fitFrame(probe)})
 }finally{probe.remove()}
}
function fixSlide(j){$('#drawer').close();S.editing=j;go('deck');$('#draftview').scrollIntoView({block:'center'})}
function publish(){checkExport(false)}
function checkExport(confirmed){
 if(!S.deck.length)return;
 const status=inspectSlides(),blocked=status.includes('overflow');
 if(!blocked&&(confirmed||!status.includes('dense')))return exportDeck();
 const drawer=$('#drawer');
 const links=kind=>status.map((v,j)=>v===kind?B('Folie '+(j+1),'fixSlide('+j+')','link'):'').join('');
 drawer.innerHTML=`<div class="row split"><h2>Folien prüfen</h2>${B('Schliessen',"$('#drawer').close()",'link')}</div>
 ${blocked?'<h3>Inhalt passt nicht</h3><p>Bitte kürze oder teile diese Folien vor dem Export.</p>'+links('overflow'):''}
 ${status.includes('dense')?'<h3>Kleine Schrift</h3><p>Prüfe die Lesbarkeit dieser Folien in der Vorschau.</p>'+links('dense'):''}
 ${blocked?'':'<div class="spaced">'+B('Trotzdem exportieren','checkExport(true)','primary')+'</div>'}`;
 if(!drawer.open)drawer.showModal();
 drawer.scrollTop=0
}
window.addEventListener('resize',scaleFrames)
function slideSelector(){
 return `<select aria-label="Direkt zu einer Folie" class="slidejump" onchange="jumpTo(+this.value)">${S.deck.map((a,i)=>`<option value="${i}">${i+1} · ${h(a.title||defaultTitle(a))}</option>`).join('')}</select>`
}
function jumpTo(i){preview(i)}
function controls(){return `<header><nav class="wide row"><b class="grow">Puls ${h(C.unit)}</b>${slideSelector()}${B('‹ Zurück','turn(-1)')}${B('Weiter ›','turn(1)')}${B('Vollbild','document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()','link')}</nav></header>`}
function preview(i){pos=(i+S.deck.length)%S.deck.length;document.body.className='show';root.innerHTML=controls().replace('</nav>',B('Schliessen','leave()')+'</nav>')+'<main><div class="window">'+slide(S.deck[pos],pos)+'</div></main>';$('.slidejump').value=String(pos);scaleFrames();scrollTo(0,0)}
function turn(d){preview(pos+d)}
function leave(){if(document.fullscreenElement)document.exitFullscreen();render()}
document.addEventListener('keydown',e=>{if(!document.body.classList.contains('show')||e.target.tagName==='SELECT')return;if(e.key==='ArrowLeft')turn(-1);if(e.key==='ArrowRight')turn(1);if(e.key==='Escape')leave()})

function download(content,suffix){let a=document.createElement('a');a.download=source.filename.replace(/\.html$/i,'')+'_'+suffix+'.html';a.href=URL.createObjectURL(new Blob([content],{type:'text/html;charset=utf-8'}));document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000)}
const topOfFile=()=>`<!doctype html><html lang="de-CH"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">${$('style').outerHTML}<title>Puls ${h(C.unit)}</title></head>`;
function work(){
 let data=JSON.stringify({...source,saved:{...S,removed:undefined,dirty:false}}).replaceAll('<','\\u003c');
 let logic=document.getElementById('logic').textContent;
 let doc=topOfFile()+'<body><div id="app"></div><script id="chart-data" type="application/json">'+data+'<\/script><script id="logic">'+logic+'<\/script></body></html>';
 download(doc,'Arbeitskopie');S.dirty=false;$('#drawer').close();header();notify('Download der Arbeitskopie gestartet')
}
function exportDeck(){
 let doc=topOfFile()+'<body class="show">'+controls()+'<main>'+S.deck.map((a,j)=>'<div class="window">'+slide(a,j)+'</div>').join('')+'</main><script>'+alignReferences.toString()+'\n'+fitFrame.toString()+'\n'+scaleFrames.toString()+`
 let p=0,slides=[...document.querySelectorAll('.window')];function jumpTo(n){turn(n-p)}function turn(d){p=(p+d+slides.length)%slides.length;document.querySelector('.slidejump').value=String(p);slides.forEach((x,i)=>x.hidden=i!==p);scaleFrames();scrollTo(0,0)}
 window.addEventListener('resize',scaleFrames);scaleFrames();turn(0);document.onkeydown=e=>{if(e.target.tagName==='SELECT')return;if(e.key==='ArrowLeft')turn(-1);if(e.key==='ArrowRight')turn(1)}<\/script></body></html>`;
 download(doc,'Folien');$('#drawer').close();notify('Download der Präsentation gestartet')
}
window.addEventListener('beforeunload',e=>{if(states.some(x=>x.dirty)){e.preventDefault();e.returnValue=''}})
render()

