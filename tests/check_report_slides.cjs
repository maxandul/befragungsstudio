const assert=require('node:assert/strict');
const {catalog,projectSlide,deckDocument,waveWindow,jsonSafe}=require('../static/report-slides.js');
const waves=Array.from({length:8},(_,i)=>'W'+(i+1));
const row=(wave,wording='Frage A')=>({wave,wording,label:wording,type:'scale',minimum:1,maximum:5,top_from:4,mean:4.2,top2:78,n:20,top2_ci95:[62,88],mean_ci95:[3.9,4.5]});
const data={project:'Puls',unit:'Test',reference_wave:'W8',selected:waves,cards:[
 {label:'Frage A',wording:'Frage A',rows:waves.map(w=>row(w)),children:[{...row('W8'),unit:'Team X'}],comparisons:[{label:'UNSELECTED_COMPARISON',rows:[row('W8')]}]},
 {label:'UNSELECTED_QUESTION',wording:'UNSELECTED_QUESTION',rows:[row('W8','UNSELECTED_QUESTION')],children:[]},
 {label:'Mehrfachauswahl',rows:[{wave:'W8',wording:'Mehrfachauswahl',type:'choice_multiple',n:10,counts:{A:6,B:7}}],children:[]}
],overviews:[{theme:'Thema',indices:[0]}]};
const ft={faelle:[
 {id:'F1',titel:'Freitextfrage',aussagen:[
  {id:'A1',text:'SELECTED <script>alert(1)</script>',art:'Wunsch',personen:1,herkunft:['Team X']},
  {id:'A2',text:'UNSELECTED_SOURCE',art:'Rückmeldung'},
  {id:'A3',text:'UNSELECTED_EXAMPLE',art:'Vorschlag'}],
  gedanken:[{text:'SUMMARY_ONLY',aussagen:['A2']},{text:'UNSELECTED_THOUGHT',aussagen:['A1']}],beispiele:['A3']},
 {id:'F2',titel:'Andere Frage',aussagen:[{id:'A1',text:'UNSELECTED_OTHER_CASE',art:'Rückmeldung'}]}]};
const items=catalog(data,ft,{'participation:0':{title:'Rücklauf',rows:[['Teilnehmende','Rücklauf'],['Unter 5','Nicht ausgewiesen']]}});
const slide=(blocks,extra={})=>({title:'Test <Titel>',metric:'top2',ci:false,comparisons:false,end:7,blocks:blocks.map(id=>({type:'source',id})),...extra});
const output=s=>deckDocument([projectSlide(s,items,data)],{project:data.project,unit:data.unit,wave:data.reference_wave});
let html=output(slide(['thought:F1:0']));
assert.ok(html.includes('SUMMARY_ONLY'));
for(const forbidden of ['UNSELECTED_SOURCE','UNSELECTED_THOUGHT','UNSELECTED_EXAMPLE','UNSELECTED_OTHER_CASE','UNSELECTED_QUESTION','SELECTED <script>','ft-report-data','aussagenverzeichnis','chart-data'])assert.ok(!html.includes(forbidden),forbidden);
html=output(slide(['statement:F1:A1','q:0','participation:0'],{ci:true}));
assert.ok(html.includes('Wunsch aus der Befragung'));
assert.ok(html.includes('Herkunft: Team X'));
assert.ok(html.includes('SELECTED &lt;script&gt;alert(1)&lt;/script&gt;'));
assert.ok(!html.includes('UNSELECTED_OTHER_CASE'));
assert.ok(!html.includes('UNSELECTED_COMPARISON'));
assert.ok(html.includes('Konfidenzintervalle'));
assert.ok(html.includes('Unter 5')&&html.includes('Nicht ausgewiesen'));
assert.ok(!html.includes('>W2<'));assert.ok(html.includes('>W3<'));
const early=projectSlide(slide(['q:0'],{end:3,metric:'mean',ci:false}),items,data).blocks[0];
assert.equal(early.series[0].points.length,4);
assert.equal(early.series[0].points[0].label,'W1');
assert.equal(early.series[0].points[0].v,4.2);
assert.ok(!early.series[0].points[0].ci);
const late=projectSlide(slide(['q:0'],{ci:true}),items,data).blocks[0];
assert.equal(late.series[0].points.length,6);
assert.deepEqual(late.series[0].points[0].ci,[62,88]);
assert.deepEqual(waveWindow(waves,2),['W1','W2','W3']);
assert.deepEqual(waveWindow(waves,7,2),['W7','W8']);
assert.equal(projectSlide(slide(['q:0'],{count:2}),items,data).blocks[0].series[0].points.length,2);
assert.ok(output(slide(['q:2'])).includes('Mehrfachnennungen möglich'));
assert.ok(!output(slide(['q:2'],{end:3})).includes('Mehrfachnennungen möglich'));
assert.ok(output(slide(['oe:0'])).includes('Team X'));
assert.ok(!output(slide(['oe:0'])).includes('UNSELECTED_COMPARISON'));
assert.ok(output(slide(['oe:0'],{comparisons:true})).includes('UNSELECTED_COMPARISON'));
const own={...slide([]),blocks:[{type:'text',title:'Eigener Titel',text:'</script><img src=x onerror=alert(1)>'}]};
assert.ok(output(own).includes('&lt;/script&gt;&lt;img'));
const saved=jsonSafe({slides:[own]});
assert.ok(!saved.includes('</script>'));
assert.deepEqual(JSON.parse(saved),{slides:[own]});

// Incompatible historical scales are omitted with an explicit note.
const changedData={...data,cards:[{...data.cards[0],rows:[{...data.cards[0].rows[0],maximum:7},...data.cards[0].rows.slice(1)]}]};
const changedCatalog=catalog(changedData,null,{});
const projected=projectSlide(slide(['q:0'],{end:1}),changedCatalog,changedData);
assert.equal(projected.blocks[0].series[0].points[0].v,null);
assert.ok(deckDocument([projected],{project:'Test',unit:'OE',wave:'W2'}).includes('Nicht vergleichbare Skalenwerte ausgelassen.'));
