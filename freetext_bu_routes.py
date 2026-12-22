"""Internal format-5 job and review cockpit; no production publication."""
from contextlib import closing
from io import BytesIO
import json
from flask import abort,flash,redirect,render_template,request,send_file,url_for
from freetext_bottom_up import VERSION, check, digest
from freetext_bu_exchange import prepare,export,import_version
from freetext_bu_review import load
from freetext_output import bundles
from freetext_cleanup import register_cleanup, available_waves, inventory
from report_filenames import wave_period
from freetext_bottom_up import archive_name


def export_label(c,job,group):
    date = c.execute("SELECT MIN(NULLIF(date,'')) FROM answers WHERE project=? AND wave=?",
                     (job['project'], job['wave'])).fetchone()[0]
    period = wave_period(job['wave'],date)
    if period.endswith('_00') or period.startswith('0000'):
        period = job['wave']
    return period + '_Puls_' + group['label']


def register(app,db,project,missing):
    register_cleanup(app,db,project)

    @app.route('/p/<int:pid>/freitext-bottom-up',methods=['GET','POST'])
    def bu_home(pid):
        p=project(pid)
        with closing(db()) as c,c:
            c.execute('BEGIN IMMEDIATE' if request.method=='POST' else 'BEGIN')
            waves=available_waves(c,pid)
            wave=request.args.get('focus_wave') or (waves[0] if waves else '')
            if wave and wave not in waves: abort(404)
            jobs=inventory(c,pid,wave) if wave and request.method=='GET' else []
            preparing=request.method=='POST' or not jobs or request.args.get('prepare')=='1'
            groups=bundles(c,pid,wave,missing) if wave and preparing else {}
            free_mb=c.execute('PRAGMA freelist_count').fetchone()[0]*c.execute('PRAGMA page_size').fetchone()[0]//1048576
            if request.method=='POST':
                office=request.form.get('office')
                check(office in groups,'Amt nicht verfügbar.')
                group=groups[office]
                snapshot=prepare(group)
                jid=snapshot['manifest']['auftrag']
                c.execute('''INSERT INTO ft_jobs(id,project,wave,office,format,content_hash,scope_hash,snapshot)
                             VALUES(?,?,?,?,?,?,?,?)''',
                          (jid,pid,wave,office,VERSION,group['content_hash'],group['bottom_up_scope_hash'],json.dumps(snapshot)))
                return redirect(url_for('bu_job',pid=pid,jid=jid),code=303)
        return render_template('bu_home.html',p=p,waves=waves,wave=wave,groups=groups,jobs=jobs,
                               free_mb=free_mb,preparing=preparing,tab='texts')

    def current(c,pid,jid):
        job=c.execute('SELECT * FROM ft_jobs WHERE project=? AND id=? AND format=?',(pid,jid,VERSION)).fetchone()
        if not job: abort(404)
        snapshot=json.loads(job['snapshot'])
        group=bundles(c,pid,job['wave'],missing).get(job['office'])
        stale=not group or job['content_hash']!=group['content_hash'] or job['scope_hash']!=group['bottom_up_scope_hash']
        return job,snapshot,group,stale

    @app.route('/p/<int:pid>/freitext-bottom-up/<jid>',methods=['GET','POST'])
    def bu_job(pid,jid):
        p=project(pid)
        with closing(db()) as c,c:
            c.execute('BEGIN IMMEDIATE' if request.method=='POST' else 'BEGIN')
            job,snapshot,group,stale=current(c,pid,jid)
            revision=digest(snapshot)
            page=max(1,request.args.get('page',1,type=int))
            allrows=list(snapshot['sources'].items())
            pages=(len(allrows)+24)//25
            rows=allrows[(page-1)*25:page*25]
            frozen='fingerprint' in snapshot['manifest']
            if request.method=='POST':
                check(not stale,'Grundlage verändert. Neuen Auftrag erstellen.')
                action=request.form.get('action')
                check(request.form.get('revision')==revision,'Auftrag wurde geändert. Neu laden.')
                if action=='supplement' and frozen and 'supplement' in snapshot:
                    from freetext_bu_supplement import subset
                    check(c.execute('SELECT 1 FROM ft_active WHERE version=?',
                                    (snapshot['supplement']['version'],)).fetchone(),
                          'Die Freigabe hat sich geändert.')
                    label=export_label(c,job,group)
                    return send_file(BytesIO(export(subset(snapshot),label=label)),mimetype='application/zip',
                                     as_attachment=True,download_name=archive_name(label,'Ergaenzung',jid))
                if action in ('save','download'):
                    if not frozen:
                        from text_analysis import redact
                        for ref,row in rows:
                            for field in ('text','wording'):
                                value=request.form.get(field+ref,'').strip()
                                check(value,'Exporttext fehlt.')
                                row[field]=redact(value)
                    if action=='download':
                        label=export_label(c,job,group)
                        payload=export(snapshot,label=label)
                    c.execute('UPDATE ft_jobs SET snapshot=? WHERE id=?',(json.dumps(snapshot),jid))
                    if action=='download':
                        return send_file(BytesIO(payload),mimetype='application/zip',as_attachment=True,
                                         download_name=archive_name(label,'Gesamtauftrag',jid))
                elif action in ('ratings_export','ratings_import') and frozen:
                    from freetext_ratings import export_ratings, import_ratings
                    vid=request.form.get('version')
                    version=c.execute("SELECT revision,state FROM ft_versions WHERE job=? AND id=?",(jid,vid)).fetchone()
                    check(version and version['state']=='approved','Nur für die freigegebene Auswertung verfügbar.')
                    check(str(version['revision'])==request.form.get('version_revision'),'Auswertung geändert. Bitte neu laden.')
                    review=load(c,vid,snapshot)
                    if action=='ratings_export':
                        label=export_label(c,job,group)
                        return send_file(BytesIO(export_ratings(review,label)),mimetype='application/zip',
                                         as_attachment=True,download_name=archive_name(label,'Nachklassifizierung',jid))
                    upload=request.files.get('file')
                    check(upload is not None,'Bewertungsdatei fehlt.')
                    count=import_ratings(c,review,upload.read(4_000_001))
                    flash(f'Bewertung für {count} Texte verarbeitet. Bitte Berichte neu exportieren.')
                elif action=='import' and frozen:
                    upload=request.files.get('file')
                    check(upload is not None,'Ergebnis-ZIP fehlt.')
                    vid,created=import_version(c,job,group,upload.read())
                    flash('Auswertung importiert.' if created else 'Bereits importiert; Korrekturen erhalten.')
                    return redirect(url_for('bu_review',pid=pid,jid=jid,vid=vid),code=303)
                elif action=='repeat' and frozen:
                    vid=request.form.get('version')
                    row=c.execute('SELECT original FROM ft_versions WHERE id=? AND job=?',(vid,jid)).fetchone()
                    check(row is not None,'Analyse fehlt.')
                    # A different protection basis must never be silently exported.
                    check(not c.execute('SELECT 1 FROM ft_bu_edits WHERE version=? AND (protected<>0 OR reviewed<>0)',(vid,)).fetchone(),
                          'HR-Schutzstand wurde geändert. Neue geprüfte Basis erforderlich.')
                    label=export_label(c,job,group)
                    payload=export(snapshot,json.loads(row['original']),label=label)
                    return send_file(BytesIO(payload),mimetype='application/zip',as_attachment=True,
                                     download_name=archive_name(label,'Syntheseauftrag',jid))
                else: raise ValueError('Aktion nicht verfügbar.')
                return redirect(url_for('bu_job',pid=pid,jid=jid,page=page),code=303)
            versions=c.execute('SELECT id,state,created,revision FROM ft_versions WHERE job=? ORDER BY rowid DESC',(jid,)).fetchall()
            pending=snapshot.get('supplement')
            count=len(pending['refs']) if pending and any(
                v['id']==pending['version'] and v['state']=='approved' for v in versions) else 0
        return render_template('bu_job.html',supplement_count=count,p=p,job=job,stale=stale,revision=revision,rows=rows,
                               page=page,pages=pages,frozen=frozen,versions=versions,tab='texts')

    @app.route('/p/<int:pid>/freitext-bottom-up/<jid>/pruefung/<vid>',methods=['GET','POST'])
    def bu_review(pid,jid,vid):
        p=project(pid)
        with closing(db()) as c,c:
            c.execute('BEGIN IMMEDIATE' if request.method=='POST' else 'BEGIN')
            job,snapshot,group,stale=current(c,pid,jid)
            version=c.execute('SELECT id,revision,state,created FROM ft_versions WHERE id=? AND job=?',(vid,jid)).fetchone()
            if not version: abort(404)
            rev=load(c,vid,snapshot)
            active=c.execute('SELECT version FROM ft_active WHERE project=? AND wave=? AND office=?',
                             (pid,job['wave'],job['office'])).fetchone()
            revision=digest([vid,version['revision'],active[0] if active else None])
            if request.method=='POST':
                check(not stale,'Grundlage veraltet.')
                check(request.form.get('revision')==revision,'Auswertung wurde geändert. Neu laden.')
                action=request.form.get('action')
                if action=='release':
                    rev.validate_budgets()
                    if active and active[0]!=vid:
                        c.execute('DELETE FROM ft_active WHERE version=?',(active[0],))
                        c.execute("UPDATE ft_versions SET state='archived' WHERE id=?",(active[0],))
                    if not active or active[0]!=vid:
                        c.execute("UPDATE ft_versions SET state='approved' WHERE id=?",(vid,))
                        c.execute('INSERT INTO ft_active VALUES(?,?,?,?)',(pid,job['wave'],job['office'],vid))
                elif action=='edit':
                    check(version['state']!='archived','Archivierte Auswertung ist schreibgeschützt.')
                    rev.apply(c,request.form.get('kind'),request.form.get('key'),request.form.get('body','').strip(),
                              request.form.get('visibility','show'),request.form.get('decision','unchanged'))
                else: raise ValueError('Aktion nicht verfügbar.')
                c.execute('UPDATE ft_versions SET revision=revision+1 WHERE id=?',(vid,))
                c.execute('INSERT INTO ft_changes(version,revision,changes) VALUES(?,?,?)',
                          (vid,version['revision']+1,json.dumps({k:v for k,v in request.form.items() if k not in ('csrf','revision')})))
                return redirect(url_for('bu_review',pid=pid,jid=jid,vid=vid),code=303)
            originals={tuple(r['key']):r for r in group['sources']} if group and not stale else {}
            original_texts={ref:originals.get(tuple(row['key']),row)['text']
                            for ref,row in snapshot['sources'].items()}
            tasks=list(rev.tasks())
            q=request.args.get('q','').casefold()
            kind=request.args.get('kind','')
            status=request.args.get('status','')
            tasks=[t for t in tasks if (not kind or t['kind']==kind) and
                   (not status or (t['protected'] if status=='protected' else t['hidden'])) and
                   (not q or q in (t['text']+' '+t['reason']).casefold())]
            page=max(1,request.args.get('page',1,type=int))
            pages=max(1,(len(tasks)+24)//25)
            tasks=tasks[(page-1)*25:page*25]
        return render_template('bu_review.html',p=p,job=job,v=version,revision=revision,stale=stale,
                               tasks=tasks,rev=rev,original_texts=original_texts,q=q,kind=kind,status=status,page=page,pages=pages,
                               active=bool(active and active[0]==vid),tab='texts')
