// Browser-independent DOM contract for the offline shell. Real visual
// rendering is checked separately when Chromium is available.
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const waves=['W1','W2','W3','W4','W5','W6','W7','W8'];
function el(data={}){return {dataset:data,hidden:false,events:{},children:[],attributes:{},
  addEventListener(n,f){this.events[n]=f;},setAttribute(n,v){this.attributes[n]=v;},removeAttribute(n){delete this.attributes[n];},
  append(x){this.children.push(x);},replaceChildren(x){this.children=[x];},contains(x){return this===x||this.children.includes(x);},
  scrollIntoView(){this.scrolled=true;}}}
const overview=el(),detail=el(),question=el(),spark=el({spark:'0'}),historical=el({choiceWave:'W1'}),active=el({choiceWave:'W8'});
detail.children.push(question);
const tabs=[el({page:'overview'}),el({page:'detail'})];
const values={
  'chart-data':{textContent:JSON.stringify({selected:waves,cards:[{rows:waves.filter(w=>w!=='W6').map((wave,i)=>({wave,top2:60+i,minimum:1,maximum:5,top_from:4,wording:i>3?'Neu':'Alt'}))}]})},
  'overview-page':overview,'detail-page':detail,'q1':question};
for(const page of ['overview','detail'])for(const button of ['earlier','later','latest','window'])values[page+'-'+button]=el();
const win={events:{},addEventListener(n,f){this.events[n]=f;},dispatchEvent(){}};
const doc={events:{},getElementById:id=>values[id],addEventListener(n,f){this.events[n]=f;},
  dispatchEvent(e){this.last=e;},querySelectorAll(s){return s==='[data-page]'?tabs:s==='[data-spark]'?[spark]:s==='[data-choice-wave]'?[historical,active]:[];},
  querySelector(){return null;},createElementNS(){return el();}};
const location={hash:''};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../static/report-v5.js'),'utf8'),{document:doc,window:win,
 location,Intl,requestAnimationFrame:f=>f(),Event:class{},CustomEvent:class{constructor(n,p){this.detail=p.detail;}}});
const range=key=>Array.from(win.reportWaveWindow(key));
assert.deepEqual(range('overview'),['W4','W5','W6','W7','W8']);
assert.deepEqual(range('detail'),['W3','W4','W5','W6','W7','W8']);
assert.equal(spark.children[0].attributes['aria-label'].includes('W6: kein ausweisbares Ergebnis'),true);
assert.equal(historical.hidden,true);assert.equal(active.hidden,false);
values['overview-earlier'].events.click();
assert.deepEqual(range('overview'),['W3','W4','W5','W6','W7']);
values['detail-earlier'].events.click();values['detail-earlier'].events.click();
assert.deepEqual(range('detail'),['W1','W2','W3','W4','W5','W6']);
assert.equal(historical.hidden,false);assert.equal(active.hidden,true);
assert.equal(doc.last.detail,'detail');
assert.equal(overview.hidden,false);assert.equal(detail.hidden,true);
location.hash='#q1';win.events.hashchange();assert.equal(detail.hidden,false);assert.equal(overview.hidden,true);
assert.equal(question.scrolled,true);
win.events.beforeprint();assert.equal(overview.hidden,false);assert.equal(detail.hidden,false);
win.events.afterprint();assert.equal(overview.hidden,true);assert.equal(detail.hidden,false);

const saved=JSON.parse(JSON.stringify(win.reportLayoutState()));
values['detail-latest'].events.click();
win.restoreReportLayout(saved);
assert.deepEqual(range('detail'),['W1','W2','W3','W4','W5','W6']);
assert.equal(detail.hidden,false);
