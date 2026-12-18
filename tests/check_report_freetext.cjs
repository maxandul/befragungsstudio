const assert=require('node:assert/strict');
const {rowsFor,filtered,pageOf}=require('../static/report-freetext.js');
const item=(id,text,art,other={})=>({id,text,art,...other});
const data={faelle:[
 {id:'F1',typ:'Frage',titel:'Arbeitsalltag',anzahl:3,aussagen:[
  item('A1','Flexible Zeiten','Wunsch',{personen:5,herkunft:['A','B'],unterthema:'Planung'}),
  item('A2','Flexible Zeiten','Vorschlag',{personen:1,herkunft:['B'],fuehrung:'Teamleitung'}),
  item('A3','Flexible Zeiten','Rückmeldung')]},
 {id:'F2',typ:'Thema',titel:'Arbeitsalltag',anzahl:1,aussagen:[item('A1','Austausch','Rückmeldung',{personen:2,herkunft:['B']})]}
]};
const rows=rowsFor(data),selected=new Set(['F1:A1']);
const keys=(filter={})=>filtered(rows,filter,selected).map(r=>r.key);
assert.deepEqual(keys(),['F1:A1','F1:A2','F1:A3','F2:A1']);
assert.deepEqual(keys({search:'FLEXIBLE zeiten',art:'Wunsch',herkunft:'B',personen:'five',unterthema:'Planung'}),['F1:A1']);
assert.deepEqual(keys({frage:'F1',personen:'many'}),['F1:A1']);
assert.deepEqual(keys({thema:'F2',personen:'many'}),['F2:A1']);
assert.deepEqual(keys({frage:'F1',thema:'F2'}),[]);
assert.deepEqual(keys({fuehrung:'Teamleitung',personen:'one'}),['F1:A2']);
assert.deepEqual(keys({personen:'one'}),['F1:A2']);
assert.deepEqual(keys({selection:'selected'}),['F1:A1']);
assert.deepEqual(keys({selection:'unselected'}),['F1:A2','F1:A3','F2:A1']);
assert.deepEqual(keys({sort:'asc'}),['F1:A2','F2:A1','F1:A1','F1:A3']);
assert.deepEqual(keys({sort:'desc'}),['F1:A1','F2:A1','F1:A2','F1:A3']);
assert.deepEqual(pageOf(rows,9,2).items.map(r=>r.key),['F1:A3','F2:A1']);
assert.equal(pageOf([],9).pages,1);
assert.equal(pageOf([],9).index,0);
