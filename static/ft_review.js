(() => {
  const form = document.getElementById('ft-edit');
  const target = form.elements.namedItem('target');
  if (target) {
    const sub = form.elements.namedItem('subtopic');
    function updateTopics() {
      for (const option of sub.options) {
        option.hidden = option.disabled = !!option.value && option.dataset.parent !== target.value;
      }
      if (sub.selectedOptions[0]?.disabled) sub.value = '';
    }
    updateTopics();
    target.addEventListener('change', updateTopics);
  }
  const data = document.getElementById('ft-data');
  if (!data) return;
  const {summary, members} = JSON.parse(data.textContent);
  const picker = document.getElementById('picker');
  const choices = picker.querySelector('.ft-choices');
  const search = picker.querySelector('input');
  const counter = picker.querySelector('span');
  const thoughts = document.getElementById('thoughts');
  const examples = document.getElementById('examples');
  function element(tag, text, parent) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }
  function button(text, parent, fn) {
    const b = element('button', text, parent);
    b.type = 'button';
    b.className = 'secondary small';
    b.addEventListener('click', fn);
  }
  const options = Object.entries(members).map(([key, row]) => {
    const label = element('label','',choices);
    label.className = 'check';
    const box = element('input','',label);
    box.type = 'checkbox';
    label.append(row.body + ' · ' + row.persons + (row.persons===1?' Person':' Personen'));
    const link = element('a','Quellen ↗',label);
    link.target = '_blank';
    link.rel = 'noopener';
    link.href = row.url;
    return {box,key,label};
  });
  const selected = () => options.filter(o=>o.box.checked).map(o=>o.key);
  choices.onchange = () => {counter.textContent = selected().length + ' ausgewählt';};
  search.onkeydown = event => {
    if (event.key === 'Enter') event.preventDefault();
  };
  picker.querySelector('#cancel-pick').onclick = () => picker.close();
  search.oninput = () => {
    const query = search.value.toLocaleLowerCase();
    for (const {key,label} of options)
      label.hidden = !members[key].body.toLocaleLowerCase().includes(query);
  };
  function selection(parent, title, initial) {
    const state = {ids:initial.filter(id=>Object.hasOwn(members,id))};
    if (initial.length !== state.ids.length)
      element('p','Gesperrte Verweise wurden entfernt. Bitte Auswahl prüfen.',parent).className='notice';
    const list = element('ul','',parent);
    function show() {
      list.replaceChildren();
      state.ids.forEach(id => element('li',members[id].body,list));
    }
    button(title + ' auswählen', parent, () => {
      picker.querySelector('h3').textContent = title;
      search.value = '';
      search.oninput();
      for (const o of options) o.box.checked = state.ids.includes(o.key);
      choices.onchange();
      picker.querySelector('button').onclick = () => {
        const chosen = selected();
        state.ids = state.ids.filter(id => chosen.includes(id))
          .concat(chosen.filter(id => !state.ids.includes(id)));
        show();
        picker.close();
      };
      picker.showModal();
      choices.scrollTop = 0;
    });
    show();
    return state;
  }
  function addThought(item={text:'',aussagen:[]}) {
    const panel = element('fieldset','',thoughts);
    element('legend','Gedanke',panel);
    const text = element('textarea','',panel);
    text.setAttribute('aria-label','Formulierung des Gedankens');
    text.rows = 3;
    text.required = true;
    text.value = item.text;
    const refs = selection(panel,'Tragende Aussagen',item.aussagen);
    panel.readThought = () => ({text:text.value.trim(),aussagen:refs.ids});
    button('Nach oben',panel,()=> {
      if(panel.previousElementSibling) thoughts.insertBefore(panel,panel.previousElementSibling);
    });
    button('Entfernen',panel,()=>panel.remove());
  }
  summary.gedanken.forEach(addThought);
  if (!thoughts.children.length) addThought();
  document.getElementById('add-thought').onclick = ()=>addThought();
  const sample = selection(examples,'Beispiele',summary.beispiele);
  form.addEventListener('submit', event => {
    const rows = Array.from(thoughts.children, p=>p.readThought());
    if (!rows.length || rows.some(r=>!r.aussagen.length || !r.text)) {
      event.preventDefault();
      alert('Jeder Gedanke benötigt Text und mindestens eine tragende Aussage.');
    } else if (sample.ids.length < 3 || sample.ids.length > 5) {
      event.preventDefault();
      alert('Bitte drei bis fünf Beispiele auswählen.');
    } else {
      form.elements.namedItem('summary').value = JSON.stringify({gedanken:rows,beispiele:sample.ids});
    }
  });
})();
