"""Wave-wide export, local eligibility preview and transactional import."""
from contextlib import closing
from io import BytesIO
import json
from flask import abort, flash, redirect, render_template, request, send_file, url_for

from freetext_exchange import export, prepare, import_version
from freetext_rules import VERSION
from freetext_output import bundles as wave_bundles, for_report, active_review
from text_analysis import digest, redact
from wave_analysis import BATCH_SIZES, batch_limits
from freetext_review_routes import register as register_review
from freetext_revalidation import equivalent, revalidate


def register(app, db, project, missing):
    def bundles(c, pid, wave):
        return wave_bundles(c,pid,wave,missing)

    @app.get('/p/<int:pid>/freitext/vorschau/<unit>')
    def freitext_preview(pid,unit):
        p = project(pid)
        wave = request.args.get('wave','')
        with closing(db()) as c, c:
            c.execute('BEGIN')
            payload = for_report(c,pid,wave,unit,missing)
            if payload is None:
                abort(404)
            return render_template('ft_output.html',p=p,tab='texts',wave=wave,payload=payload)

    register_review(app, db, project, bundles)

    @app.route('/p/<int:pid>/freitext', methods=['GET','POST'])
    def freitext(pid):
        p = project(pid)
        with closing(db()) as c, c:
            c.execute('BEGIN IMMEDIATE' if request.method == 'POST' else 'BEGIN')
            waves = [r[0] for r in c.execute(
                'SELECT wave FROM answers WHERE project=? GROUP BY wave ORDER BY MIN(date) DESC,wave DESC',
                (pid,))]
            wave = request.args.get('focus_wave') or (waves[0] if waves else '')
            if wave and wave not in waves:
                abort(404)
            groups = bundles(c, pid, wave) if wave else {}
            if request.method == 'POST':
                office = request.form.get('office','')
                if office not in groups:
                    raise ValueError('Keine aktuelle Berichtseinheit gefunden.')
                group = groups[office]
                key = (pid,wave,office,VERSION,group['content_hash'],group['scope_hash'])
                existing = c.execute('''SELECT id FROM ft_jobs WHERE project=? AND wave=? AND office=?
                                        AND format=? AND content_hash=? AND scope_hash=?''', key).fetchone()
                if existing:
                    jid = existing[0]
                else:
                    snapshot = prepare(group)
                    size = request.form.get('size','standard')
                    batch_limits(size)
                    snapshot.update(size=size, frozen=False)
                    jid = snapshot['manifest']['auftrag']
                    c.execute('''INSERT INTO ft_jobs(id,project,wave,office,format,content_hash,scope_hash,snapshot)
                                 VALUES(?,?,?,?,?,?,?,?)''', (jid,*key,json.dumps(snapshot)))
                return redirect(url_for('freitext_job',pid=pid,jid=jid))
            for office, group in groups.items():
                active = active_review(c,pid,wave,office,group)
                group['ready'] = {active.local[k] for k in active.ready} if active else set()
                group['held'] = {active.local[k] for k in active.held} if active else set()
                group['usable'] = sum(bool(item['allowed']) for item in group['sources'])
                group['jobs'] = c.execute('''SELECT j.id, j.created, j.format, j.content_hash, j.scope_hash, j.snapshot,
                        COUNT(v.id) AS versions FROM ft_jobs j LEFT JOIN ft_versions v ON v.job=j.id
                        WHERE j.project=? AND j.wave=? AND j.office=? AND j.format=4 GROUP BY j.id ORDER BY j.rowid DESC''',
                        (pid,wave,office)).fetchall()
                group['reusable'] = {j['id'] for j in group['jobs'] if j['versions'] and
                                     equivalent(j,group,json.loads(j['snapshot']))}
                for scope, report in group['reports'].items():
                    report['usable'] = sum(scope in item['allowed'] for item in group['sources'])
        return render_template('freitext.html', p=p, waves=waves, wave=wave, groups=groups,
                               sizes=BATCH_SIZES, tab='texts')

    @app.route('/p/<int:pid>/freitext/<jid>', methods=['GET','POST'])
    def freitext_job(pid, jid):
        p = project(pid)
        page = max(1,request.args.get('page',1,type=int))
        with closing(db()) as c, c:
            c.execute('BEGIN IMMEDIATE' if request.method == 'POST' else 'BEGIN')
            job = c.execute('SELECT * FROM ft_jobs WHERE id=? AND project=?',(jid,pid)).fetchone()
            if not job:
                abort(404)
            snapshot = json.loads(job['snapshot'])
            group = bundles(c,pid,job['wave']).get(job['office'])
            stale = not group or any(group[k]!=job[k] for k in ('content_hash','scope_hash'))
            version = digest(snapshot)
            items = list(snapshot['sources'].items())
            pages = (len(items)+49)//50
            if page > pages:
                abort(404)
            current = items[(page-1)*50:page*50]
            if request.method == 'POST':
                action = request.form.get('action')
                if action == 'revalidate':
                    if version != request.form.get('revision'):
                        raise ValueError('Der Auftrag wurde inzwischen geändert. Bitte neu laden.')
                    target = revalidate(c,job,group,snapshot)
                    flash('Grundlage erneut geprüft. Alle bisherigen Korrekturen sind erhalten. Bitte die Auswertung erneut freigeben.')
                    return redirect(url_for('freitext_review',pid=pid,jid=jid,vid=target),code=303)
                if stale:
                    raise ValueError('Veraltete Zuordnung. Bitte den Auftrag neu vorbereiten.')
                if action == 'import' and snapshot['frozen']:
                    upload = request.files.get('file')
                    if not upload:
                        raise ValueError('Bitte Ergebnis.zip auswählen.')
                    _, created = import_version(c,job,group,upload.read())
                    flash('Auswertung importiert. Öffne die Prüfübersicht, um fortzufahren.' if created else
                          'Diese Auswertung ist bereits vorhanden. Korrekturen bleiben erhalten.')
                elif action in ('save','download'):
                    if version != request.form.get('revision'):
                        raise ValueError('Der Auftrag wurde inzwischen geändert. Bitte neu laden.')
                    if not snapshot['frozen']:
                        for ref, row in current:
                            for field in ('text','wording'):
                                value = request.form.get(field+ref,'').strip()
                                if not value:
                                    raise ValueError('Frage und Exporttext dürfen nicht leer sein.')
                                row[field] = redact(value)
                        if action == 'download':
                            snapshot['frozen'] = True
                    if action == 'download':
                        archive = export(snapshot,snapshot['size'])
                    c.execute('UPDATE ft_jobs SET snapshot=? WHERE id=?',(json.dumps(snapshot),jid))
                    if action == 'download':
                        return send_file(BytesIO(archive),mimetype='application/zip',as_attachment=True,
                                         download_name=f'Freitext_{jid[:8]}.zip')
                    flash('Exporttexte dieser Seite gespeichert.')
                else:
                    raise ValueError('Diese Aktion ist im aktuellen Stand nicht verfügbar.')
                return redirect(url_for('freitext_job',pid=pid,jid=jid,page=page))
            versions = c.execute('''SELECT v.id,v.created,v.state,
                   (SELECT count(*) FROM ft_statements WHERE version=v.id) AS statements,
                   (SELECT count(*) FROM ft_summaries WHERE version=v.id AND basis<>'') AS summaries,
                   (SELECT count(*) FROM ft_reviews WHERE version=v.id AND required=1 AND resolved=0) AS pending
                   FROM ft_versions v WHERE v.job=? ORDER BY v.rowid DESC''',(jid,)).fetchall()
        return render_template('freitext_job.html',p=p,job=job,stale=stale,versions=versions,
                               page=page,pages=pages,current=current,revision=version,total=len(items),
                               reusable=bool(versions) and equivalent(job,group,snapshot),
                               frozen=snapshot['frozen'],tab='texts')
