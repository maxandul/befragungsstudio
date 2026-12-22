const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('static/report-original-v5.js','utf8');
const data={unit:'Amt',project:'Test',filename:'2026_11_Puls_Amt.html',cards:[],selected:['W'],reference_wave:'W',groups:[],participation:{current:[],history:[],children:[]},
freitext:{format:5,faelle:[{id:'F1',typ:'Frage',titel:'Frage A',bezeichnung:'Kurzname',skalenfrage:'SKALENWORTLAUT',skalenkarte:'q1',ansicht:'Bottom-up',
aussagen:[{id:'A1',text:'DETAILMARKER_ALPHA',art:'Rückmeldung',herkunft:['Nord']},{id:'A2',text:'DETAILMARKER_BETA',art:'Wunsch',herkunft:['Süd']},{id:'A3',text:'WEITEREMARKER',art:'Vorschlag',herkunft:['Nord']}],
gedanken:[{id:'S1',text:'SYNTHMARKER',aussagen:['A1','A2']}],
hauptansicht:[{art:'Synthese',id:'S1'},{art:'Aussage',id:'A3'}],weitere:['A3']}] }};
const nodes=new Map();function node(s){if(!nodes.has(s))nodes.set(s,{innerHTML:'',textContent:'',outerHTML:'<style></style>',showModal(){},close(){},scrollIntoView(){},focus(){}});return nodes.get(s)}
node('chart-data').textContent=JSON.stringify(data);node('logic').textContent=src;
const ctx=vm.createContext({console,document:{getElementById:node,querySelector:node,querySelectorAll:()=>[],body:{className:'',classList:{contains:()=>false}},addEventListener(){}},window:{addEventListener(){}},scrollY:0,scrollTo(){},setTimeout(){},clearTimeout(){}});
vm.runInContext(src,ctx);const run=code=>vm.runInContext(code,ctx);
assert(node('main').innerHTML.includes('1 Zusammenfassung, 3 Einzelaussagen'));
assert(node('main').innerHTML.includes('onclick="openItem(S.section)"'));
assert(node('main').innerHTML.includes('summaryChip'));
assert(run("S.brief && detailsMeta({target:'Team',origin:'Nord'}).includes('Angesprochen: Team')"));
run("S.brief=false;render()");
assert(!node('main').innerHTML.includes('SYNTHMARKER'));
run("S.brief=true;render()");
for(const title of ['01 Führung','01. Führung','01 – Führung','01_Führung','Führung']){
 ctx.testTitle=title;
 assert.equal(run('chapterHeading(testTitle,0)'),'<span class="chapter">01</span>Führung');
}
assert(run("chapterHeading('20 Jahre Erfahrung',1)").endsWith('20 Jahre Erfahrung'));
assert(run("chapterHeading('2026 im Blick',1)").endsWith('2026 im Blick'));
assert(!node('main').innerHTML.includes('scrollIntoView'));
run("C.data.push({o:[],h:[{wave:'W',type:'scale',top2:75}]});openItem(0)");
assert(node('main').innerHTML.includes('>Kurzname</button>'));
assert(node('main').innerHTML.includes('Zugehörige Skalenfrage'));
assert(node('main').innerHTML.includes('75,0 % Zustimmung'));
assert(node('main').innerHTML.includes('SKALENWORTLAUT'));
assert(!run("slide(draft('0-t0'),0)").includes('SKALENWORTLAUT'));
assert(!run("slide(draft('0-0'),0)").includes('SKALENWORTLAUT'));
run("C.data[0].h[0].top2=null;openItem(0)");
assert(!node('main').innerHTML.includes('% Zustimmung'));
run('drawer(1)');
const guide=node('#drawer').innerHTML;
assert(!guide.includes('Synthese')&&!guide.includes('Kleine Gruppen')&&!guide.includes('95%-Intervall'));
assert(!guide.includes('Auswahl')&&!guide.includes('Angesprochen'));
run("C.sections[0].rows[1].origin=originLabel('ad hoc');drawer(1)");
assert(node('#drawer').innerHTML.includes('Kleine Gruppen'));
run("C.sections[0].rows[1].origin='Süd';C.sections[0].main.pop();drawer(1)");
assert(node('#drawer').innerHTML.includes('Nur im Verzeichnis'));
run("C.sections[0].main.push({kind:'Aussage',index:2})");
assert(node('main').innerHTML.includes('SYNTHMARKER'));
assert(!node('main').innerHTML.includes('Beispiele'));
assert(node('main').innerHTML.indexOf('SYNTHMARKER')<node('main').innerHTML.indexOf('WEITEREMARKER'));
run('browse()');
assert(node('#hits').innerHTML.includes('Ohne Zusammenfassung'));
assert(node('#hits').innerHTML.includes('data-key="0-t0"'));
assert(node('#hits').innerHTML.includes('class="members"'));
run("setDir('synthesis','0-t0')");
assert(!node('#hits').innerHTML.includes('WEITEREMARKER'));
run("setDir('synthesis','only')");
assert(!node('#hits').innerHTML.includes('WEITEREMARKER'));
run("setDir('synthesis','direct')");
assert(node('#hits').innerHTML.includes('WEITEREMARKER'));
assert(!node('#hits').innerHTML.includes('SYNTHMARKER'));
run("allTexts();pick('0-t0');insertKey('0-0',0);pick('0-0')");
assert.equal(run("S.deck[0].keys.join()"),'0-t0');
run("pick('0-t0')");
assert.equal(run('S.deck.length'),0);
assert.equal((node('#hits').innerHTML.match(/DETAILMARKER_ALPHA/g)||[]).length,1);
run("setDir('origin','Nord');setDir('kinds',['Rückmeldung']);setDir('q','DETAILMARKER')");
assert(node('#hits').innerHTML.includes('DETAILMARKER_ALPHA'));
assert(!node('#hits').innerHTML.includes('DETAILMARKER_BETA'));
assert(!node('#hits').innerHTML.includes('WEITEREMARKER'));
assert(!node('#hits').innerHTML.includes('Treffern'));
ctx.output='';run("download=(html,suffix)=>{output=html};S.deck=[draft('0-t0')];publish()");
assert(ctx.output.includes('SYNTHMARKER'));
assert(!ctx.output.includes('DETAILMARKER_ALPHA'));
assert(!ctx.output.includes('WEITEREMARKER'));
assert(!ctx.output.includes('chart-data'));
run('work()');assert(ctx.output.includes('DETAILMARKER_ALPHA'));
console.log('Bottom-up V5 offline views OK');
