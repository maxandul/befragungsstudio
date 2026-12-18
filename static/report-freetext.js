/* Only the released report projection is used. IDs are local to this document. */
(() => {
  'use strict';
  const collator=new Intl.Collator('de-CH',{numeric:true,sensitivity:'base'});
  const key=(fall,item)=>fall.id+':'+item.id;
  const rowsFor=data=>data.faelle.flatMap(fall=>fall.aussagen.map(item=>({fall,item,key:key(fall,item)})));
  const normalize=s=>String(s??'').normalize('NFC').toLocaleLowerCase('de-CH');
  function filtered(rows,filters,selected){
    const query=normalize(filters.search).trim().split(/\s+/).filter(Boolean);
    const result=rows.filter(({fall,item,key})=>{
      const publicText=[item.text,fall.titel,fall.skalenfrage,item.art,item.unterthema,item.fuehrung,...(item.herkunft||[])].map(normalize).join(' ');
      return query.every(term=>publicText.includes(term))
        && (!filters.art||item.art===filters.art)
        && (!filters.frage||(fall.typ==='Frage'&&fall.id===filters.frage))
        && (!filters.thema||(fall.typ==='Thema'&&fall.id===filters.thema))
        && (!filters.unterthema||item.unterthema===filters.unterthema)
        && (!filters.herkunft||item.herkunft?.includes(filters.herkunft))
        && (!filters.fuehrung||item.fuehrung===filters.fuehrung)
        && (!filters.personen||(Number.isInteger(item.personen)&&(
          filters.personen==='one'?item.personen===1:filters.personen==='many'?item.personen>1:item.personen>=5)))
        && (!filters.selection||(filters.selection==='selected'?selected.has(key):!selected.has(key)));
    });
    const order=filters.sort;
    if(order==='alpha')result.sort((a,b)=>collator.compare(a.item.text,b.item.text));
    if(order==='asc'||order==='desc')result.sort((a,b)=>{
      const x=a.item.personen,y=b.item.personen;
      if(x==null||y==null)return x==null?(y==null?0:1):-1;
      return (x-y)*(order==='desc'?-1:1);
    });
    return result;
  }
  function pageOf(rows,page,size=20){
    const pages=Math.max(1,Math.ceil(rows.length/size)),index=Math.max(0,Math.min(page,pages-1));
    return {index,pages,items:rows.slice(index*size,(index+1)*size)};
  }
  if(typeof module!=='undefined'&&module.exports){module.exports={rowsFor,filtered,pageOf,key};return;}
  const dataEl=document.getElementById('ft-report-data');
  if(!dataEl)return;
  const data=JSON.parse(dataEl.textContent),rows=rowsFor(data),byKey=new Map(rows.map(row=>[row.key,row]));
  const selected=new Set();
  const controls=Object.fromEntries([...document.querySelectorAll('[data-ft-filter]')].map(el=>[el.dataset.ftFilter,el]));
  const byId=id=>document.getElementById(id);
  const pageSize=20;
  let page=0;
  const options=(name,values)=>{
    const unique=new Map(values.filter(([value])=>value!=null&&value!==''));
    [...unique].sort((a,b)=>collator.compare(a[1],b[1])).forEach(([value,label])=>{
      const option=document.createElement('option');option.value=value;option.textContent=label;controls[name].append(option);
    });
  };
  const field=name=>rows.map(({item})=>[item[name],item[name]]);
  options('art',field('art'));
  for(const [name,type] of [['frage','Frage'],['thema','Thema']]){
    const cases=data.faelle.filter(f=>f.typ===type);
    options(name,cases.map((f,i)=>{
      const duplicate=cases.filter(other=>other.titel===f.titel).length>1;
      return [f.id,duplicate?f.titel+' · '+(f.skalenfrage||('Eintrag '+(i+1))):f.titel];
    }));
  }
  options('unterthema',field('unterthema'));options('fuehrung',field('fuehrung'));
  options('herkunft',rows.flatMap(({item})=>(item.herkunft||[]).map(h=>[h,h])));
  // Missing optional metadata never becomes a value or filter bucket.
  for(const name of ['art','frage','thema','unterthema','herkunft','fuehrung']){
    if(controls[name].options.length===1)controls[name].disabled=true;
  }
  if(!rows.some(({item})=>Number.isInteger(item.personen)))controls.personen.disabled=true;
  const controlsValue=()=>Object.fromEntries(Object.entries(controls).map(([name,el])=>[name,el.value]));
  function syncSelections(){
    document.querySelectorAll('[data-ft-select]').forEach(input=>{input.checked=selected.has(input.dataset.ftSelect);});
    byId('ft-selected-count').textContent=selected.size+' für Folien vorgemerkt';
  }
  function render(){
    const matches=filtered(rows,controlsValue(),selected);
    const result=pageOf(matches,page,pageSize);page=result.index;
    const dest=byId('ft-directory-results'),fragment=document.createDocumentFragment();
    for(const {fall,item} of result.items){
      const original=byId('freitext-'+fall.id+'-'+item.id);
      const clone=original.cloneNode(true);clone.removeAttribute('id');clone.removeAttribute('data-ft-record');clone.hidden=false;
      const context=document.createElement('a');context.href='#freitext-'+fall.id+'-'+item.id;context.dataset.ftReveal='';context.className='ft-context';context.textContent=fall.titel+' ›';
      clone.prepend(context);fragment.append(clone);
    }
    if(!matches.length){const empty=document.createElement('p');empty.textContent='Keine Aussagen entsprechen den gewählten Filtern.';fragment.append(empty);}
    dest.replaceChildren(fragment);
    byId('ft-result-count').textContent=matches.length+' von '+rows.length+' Aussagen';
    byId('ft-page').textContent='Seite '+(page+1)+' von '+result.pages;
    byId('ft-prev').disabled=page===0;byId('ft-next').disabled=page+1>=result.pages;
    syncSelections();window.reportSyncSlideButtons?.();
  }
  function reset(){
    for(const [name,el] of Object.entries(controls))el.value=name==='sort'?'case':'';
    page=0;
  }
  const caseFilter=section=>{
    const kind=section.querySelector('[data-ft-case-filter]').value;
    let count=0;
    section.querySelectorAll('[data-ft-art]').forEach(el=>{
      el.hidden=!!kind&&el.dataset.ftArt!==kind;
      if(!el.hidden&&el.hasAttribute('data-ft-record'))count++;
    });
    const total=data.faelle.find(f=>f.id===section.dataset.ftCase).anzahl;
    section.querySelector('[data-ft-case-count]').textContent=kind?count+' von '+total+' Aussagen in der vollständigen Liste':'';
  };
  function reveal(hash){
    const target=byId(hash.slice(1));
    if(!target?.hasAttribute('data-ft-record'))return;
    const section=target.closest('[data-ft-case]');
    const filter=section.querySelector('[data-ft-case-filter]');
    if(target.hidden){filter.value='';caseFilter(section);}
    for(let el=target;el;el=el.parentElement)if(el.tagName==='DETAILS')el.open=true;
  }
  document.addEventListener('change',event=>{
    const el=event.target;
    if(el.matches('[data-ft-select]')){
      const id=el.dataset.ftSelect;
      if(!byKey.has(id))return;
      if(el.checked)selected.add(id);else selected.delete(id);
      syncSelections();
      // When the active filter depends on selection, the changed row may leave the result.
      if(controls.selection.value)render();
      document.dispatchEvent(new CustomEvent('report-freetext-selection',{detail:[...selected]}));
    }else if(el.matches('[data-ft-case-filter]'))caseFilter(el.closest('[data-ft-case]'));
    else if(el.matches('[data-ft-filter]')){page=0;render();}
  });
  controls.search.addEventListener('input',()=>{page=0;render();});
  document.addEventListener('click',event=>{
    const link=event.target.closest('[data-ft-dir-case],[data-ft-reveal]');
    if(!link)return;
    if(link.hasAttribute('data-ft-dir-case')){
      reset();const fall=data.faelle.find(f=>f.id===link.dataset.ftDirCase);
      if(fall)controls[fall.typ==='Frage'?'frage':'thema'].value=fall.id;
      render();
    }else reveal(link.hash);
  });
  window.addEventListener('hashchange',()=>reveal(location.hash));
  byId('ft-reset').addEventListener('click',()=>{reset();render();});
  byId('ft-prev').addEventListener('click',()=>{page--;render();});
  byId('ft-next').addEventListener('click',()=>{page++;render();});
  // The stage 5 work-copy / slide composer can read the same document-local selection.
  window.reportFreetextSelection=()=>[...selected];
  window.reportFreetextState=()=>({filters:controlsValue(),page,selected:[...selected],
    cases:Object.fromEntries([...document.querySelectorAll('[data-ft-case]')].map(el=>[el.dataset.ftCase,el.querySelector('[data-ft-case-filter]').value]))});
  window.restoreReportFreetext=state=>{
    reset();selected.clear();
    for(const k of state.selected||[])if(byKey.has(k))selected.add(k);
    for(const [name,value] of Object.entries(state.filters||{})){
      const el=controls[name];if(!el||typeof value!=='string')continue;
      if(name==='search'||[...el.options].some(o=>o.value===value))el.value=value;
    }
    document.querySelectorAll('[data-ft-case]').forEach(el=>{
      const filter=el.querySelector('[data-ft-case-filter]'),value=state.cases?.[el.dataset.ftCase]||'';
      if([...filter.options].some(o=>o.value===value))filter.value=value;
      caseFilter(el);
    });
    page=Number.isInteger(state.page)?state.page:0;render();
  };
  render();reveal(location.hash);
})();
