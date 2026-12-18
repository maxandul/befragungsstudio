"""HR review routes. Preview and confirmation run exactly the same transaction."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import hmac
import json
from flask import abort, flash, redirect, render_template, request, url_for

from freetext_review import Review, simulate
from freetext_history import summary_changes
from freetext_rules import KINDS, check, check_summary, read_json
from text_analysis import digest


STATUS = {'required':'Prüfung erforderlich','waiting':'Antwort noch zu prüfen',
          'recommended':'Prüfung empfohlen',
          'ready':'Keine Prüfung offen','excluded':'Durch HR ausgeschlossen'}
TYPES = {'statement':'Aussage','source':'Originalantwort','summary':'Zusammenfassung','topic':'Thema'}


def parse_change(kind, form):
    fields = {'statement':'body target subtopic kind leadership visibility reviewed supported meaning',
              'source':'decision','topic':'label','summary':'summary confirmed','release':''}[kind].split()
    allowed = set(fields) | {'csrf','revision','confirm'}
    check(not (set(form)-allowed) and all(len(form.getlist(k))==1 for k in form),
          'Unzulässige Bearbeitung. Die Originalquellen sind unveränderlich.')
    values = {k:form.get(k,'').strip().replace('\r\n','\n') for k in fields}
    if kind=='summary':
        check(values['confirmed']=='on','Bitte bestätige unten, dass Text, Zahlen und Beispiele zu den ausgewählten Aussagen passen.')
        return read_json(values['summary'].encode())
    for field in ('reviewed','supported','meaning'):
        if field in values:
            values[field] = values[field]=='on'
    return values


def filter_tasks(tasks, review, args):
    query = args.get('q','').strip().casefold()
    def matches(row):
        if any(args.get(k) and args[k]!=row[k] for k in ('kind','status','target','art')):
            return False
        if args.get('scope') and args['scope'] not in row['scopes']:
            return False
        if not query:
            return True
        text = [row[k] for k in ('text','key','art','leadership','reason','sub')]
        text.append(review.targets[row['target']])
        if row['kind']=='summary':
            summary = review.summaries.get(tuple(row['key'].split('/')),{})
            text.extend(t['text'] for t in summary.get('gedanken',[]))
        return query in ' '.join(text).casefold()
    return sorted(filter(matches,tasks),key=lambda r:(list(STATUS).index(r['status']),
                  ('source','statement','summary','topic').index(r['kind']),r['text'].casefold(),r['key']))


def register(app, db, project, bundles):
    @app.route('/p/<int:pid>/freitext/<jid>/pruefung/<vid>',methods=['GET','POST'])
    def freitext_review(pid,jid,vid):
        p = project(pid)
        args = request.args
        filters = {k:args[k] for k in ('q','status','kind','target','art','scope','page') if args.get(k)}
        def link(**changes):
            return url_for('freitext_review',pid=pid,jid=jid,vid=vid,**{**filters,**changes})
        with closing(db()) as c, c:
            c.execute('BEGIN IMMEDIATE' if request.method=='POST' else 'BEGIN')
            job = c.execute('SELECT * FROM ft_jobs WHERE id=? AND project=?',(jid,pid)).fetchone()
            version = c.execute('SELECT * FROM ft_versions WHERE id=? AND job=?',(vid,jid)).fetchone()
            if not job or not version:
                abort(404)
            group = bundles(c,pid,job['wave']).get(job['office'])
            check(group and all(group[k]==job[k] for k in ('scope_hash','content_hash')),
                  'Datenstand veraltet. Bitte den Auftrag neu vorbereiten.')
            rev = Review(c,vid,json.loads(job['snapshot']))
            scope = (pid,job['wave'],job['office'])
            active = c.execute('''SELECT a.version,v.revision,v.created FROM ft_active a
                                  JOIN ft_versions v ON v.id=a.version
                                  WHERE a.project=? AND a.wave=? AND a.office=?''',scope).fetchone()
            current = active and active['version']==vid
            revision = digest([vid,version['revision'],list(active) if active else None])
            tasks = list(rev.tasks())
            counts = Counter(t['status'] for t in tasks)
            common = dict(p=p,tab='texts',job=job,v=version,rev=rev,counts=counts,current=current,
                          active=active,revision=revision,link=link,types=TYPES,statuses=STATUS,
                          undecided=sum(1 for (k,_),f in rev.flags.items() if k in ('source','statement')
                                        and f['required'] and not f['resolved']),
                          kinds=KINDS,filters=filters,office=group['label'])
            kind, key = args.get('edit'), args.get('key','')
            if not kind:
                if request.method!='GET':
                    abort(400)
                rows = filter_tasks(tasks,rev,args)
                pages = max(1,(len(rows)+24)//25)
                page = max(1,min(pages,args.get('page',1,type=int)))
                return render_template('ft_review.html',**common,rows=rows[(page-1)*25:page*25],
                                       matches=len(rows),page=page,pages=pages,
                                       omitted=json.loads(version['original'])['ausgelassen'])
            task = next((t for t in tasks if t['kind']==kind and t['key']==key),None)
            if not task and kind!='release':
                abort(404)

            def editor(draft=None, error=''):
                draft = draft or {}
                context = dict(error=error,draft=draft,task=task,kind=kind,key=key,flag=rev.flags.get((kind,key)))
                if kind in ('source','statement'):
                    refs = [key] if kind=='source' else rev.statements[key]['refs']
                    originals = {tuple(r['key']):r for r in group['sources']}
                    context['originals'] = [(ref,originals[tuple(rev.snapshot['sources'][ref]['key'])])
                                            for ref in refs]
                if kind=='summary':
                    case = tuple(key.split('/'))
                    context['summary'] = rev.summaries.get(case,dict(gedanken=[],beispiele=[]))
                    if draft and draft.get('summary'):
                        try:
                            proposed = read_json(draft['summary'].encode())
                            check_summary(key,proposed,rev.cases[case])
                            context['summary'] = proposed
                        except ValueError:
                            pass
                    history = summary_changes(c,rev,case,json.loads(version['original']))
                    context['history'] = history
                    changed = {entry['id']:entry['notes'] for entry in history['changes']}
                    # Use local ordinal numbers for distinct counts within this editor.
                    numbers = {}
                    context['members'] = {}
                    for sid, refs in rev.cases[case].items():
                        ids = {rev.sources[ref]['person'] for ref in refs}
                        context['members'][sid] = dict(
                            body=rev.statements[sid]['body'], persons=len(ids), note=changed.get(sid,''),
                            people=[numbers.setdefault(person,len(numbers)) for person in sorted(ids)],
                            url=link(edit='statement',key=sid))

                return render_template('ft_edit.html',**common,**context), 400 if error else 200

            if request.method=='POST':
                check(request.form.get('revision')==revision,
                      'Die Auswertung hat sich inzwischen geändert. Öffne die Prüfung erneut.')
                if kind=='release':
                    change = parse_change(kind,request.form)
                    check(not current,'Diese Auswertung ist bereits aktiv.')
                    check(rev.ready,'Keine Berichtseinheit ist bereit.')
                    effects = []
                else:
                    if 'back' in request.form and 'confirm' not in request.form:
                        return editor(request.form)
                    try:
                        change = parse_change(kind,request.form)
                        effects = simulate(c,rev,kind,key,change)
                    except ValueError as error:
                        c.rollback()
                        if 'confirm' in request.form:
                            raise
                        return editor(request.form,str(error))
                signature = hmac.new(app.secret_key.encode(),
                    digest([revision,kind,key,change,effects]).encode(),sha256).hexdigest()
                if 'confirm' not in request.form:
                    # Never leave simulated writes in the database.
                    c.rollback()
                    values = [(k,v) for k,v in request.form.items() if k not in ('csrf','revision')]
                    return render_template('ft_preview.html',**common,task=task,kind=kind,key=key,
                                           values=values,change=change,effects=effects,signature=signature)
                check(hmac.compare_digest(request.form['confirm'].encode(),signature.encode()),
                      'Die Vorschau stimmt nicht mehr überein. Bitte erneut prüfen.')
                if kind=='release':
                    if active:
                        c.execute('DELETE FROM ft_active WHERE version=?',(active['version'],))
                        c.execute("UPDATE ft_versions SET state='archived' WHERE id=?",(active['version'],))
                    c.execute("UPDATE ft_versions SET state='approved' WHERE id=?",(vid,))
                    c.execute('INSERT INTO ft_active VALUES(?,?,?,?)',(*scope,vid))
                c.execute('UPDATE ft_versions SET revision=revision+1 WHERE id=?',(vid,))
                c.execute('INSERT INTO ft_changes(version,revision,changes) VALUES(?,?,?)',
                          (vid,version['revision']+1,json.dumps(dict(kind=kind,key=key,change=change))))
                flash('Die gültigen Berichtseinheiten sind freigegeben.' if kind=='release'
                      else 'Änderung gespeichert. Offene Zusammenfassungen findest du unter «Prüfung erforderlich».')
                return redirect(link(),code=303)
            if kind=='release':
                return redirect(link())
            return editor()
