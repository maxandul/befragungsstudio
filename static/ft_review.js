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
    const field = name => form.elements.namedItem(name);
    const dirty = el => el.value.trim().replaceAll('\r\n','\n') !== el.dataset.original.replaceAll('\r\n','\n');
    function toggle(control, show, required=false) {
      if (!control) return;
      control.closest('label').hidden = !show;
      control.disabled = !show;
      control.required = show && required;
    }
    function conditions() {
      toggle(field('supported'), dirty(field('body')), true);
      toggle(field('meaning'), dirty(field('kind')) || dirty(field('leadership')));
      toggle(field('reviewed'), field('visibility').value === 'show', true);
    }
    form.addEventListener('input', event => {
      if (event.target === field('body')) field('supported').checked = false;
      conditions();
    });
    form.addEventListener('change', conditions);
    window.addEventListener('pageshow', conditions);
    conditions();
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
    label.append((row.note ? row.note+' · ' : '') + row.body + ' · ' + row.persons + (row.persons===1?' Person':' Personen'));
    const link = element('a','Antworten ↗',label);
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
  function selection(panel, title, initial) {
    const isExample = panel === examples;
    const parent = element('div','',panel);
    parent.className = 'ft-evidence';
    const info = element('strong','',parent);
    const state = {ids:initial.filter(id=>Object.hasOwn(members,id))};
    if (initial.length !== state.ids.length)
      element('p','Eine bisherige Aussage fällt weg. Prüfe die verbleibende Auswahl.',parent).className='notice';
    const list = element('ul','',parent);
    function show() {
      list.replaceChildren();
      const people = new Set(state.ids.flatMap(id => members[id].people));
      info.textContent = isExample ? 'Ausgewählte Beispiele (' + state.ids.length + ')' :
        'Grundlage für diesen Abschnitt · ' + state.ids.length +
        (state.ids.length === 1 ? ' Aussage' : ' Aussagen') + ' von ' + people.size +
        (people.size === 1 ? ' Person' : ' Personen');
      for (const id of state.ids) {
        const member = members[id];
        const line = element('li',member.body,list);
        const detail = element('small', (member.note ? member.note + ' · ' : '') +
          member.persons + (member.persons === 1 ? ' Person · ' : ' Personen · '),line);
        const link = element('a','Originalantworten ansehen ↗',detail);
        link.href = member.url;
        link.target = '_blank';
        link.rel = 'noopener';
      }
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
    element('legend','',panel);
    const text = element('textarea','',panel);
    text.setAttribute('aria-label','Text für den Bericht');
    text.maxLength = 8000;
    text.rows = 3;
    text.required = true;
    text.value = item.text;
    const refs = selection(panel,'Aussagen für diesen Abschnitt',item.aussagen);
    panel.readThought = () => ({text:text.value.trim(),aussagen:refs.ids});
    button('Nach oben',panel,()=> {
      if(panel.previousElementSibling) thoughts.insertBefore(panel,panel.previousElementSibling);
      renumber();
    });
    button('Abschnitt entfernen',panel,()=>{panel.remove(); renumber();});
    renumber();
  }
  function renumber() {
    Array.from(thoughts.children).forEach((panel,i) => {
      panel.querySelector('legend').textContent = 'Abschnitt ' + (i+1) + ' · Text für den Bericht';
    });
  }
  summary.gedanken.forEach(addThought);
  if (!thoughts.children.length) addThought();
  document.getElementById('add-thought').onclick = ()=>addThought();
  const sample = selection(examples,'Beispiele',summary.beispiele);
  const confirmed = form.elements.namedItem('confirmed');
  thoughts.addEventListener('input', () => {confirmed.checked = false;});
  form.addEventListener('click', event => {
    if (event.target.matches('#thoughts button, #add-thought, #picker button:not(#cancel-pick)')) confirmed.checked = false;
  });
  form.addEventListener('submit', event => {
    const rows = Array.from(thoughts.children, p=>p.readThought());
    if (!rows.length || rows.some(r=>!r.aussagen.length || !r.text)) {
      event.preventDefault();
      alert('Bitte gib für jeden Abschnitt einen Text ein und wähle mindestens eine passende Aussage aus.');
    } else if (sample.ids.length < 3 || sample.ids.length > 5) {
      event.preventDefault();
      alert('Bitte drei bis fünf Beispiele auswählen.');
    } else {
      form.elements.namedItem('summary').value = JSON.stringify({gedanken:rows,beispiele:sample.ids});
    }
  });
})();
