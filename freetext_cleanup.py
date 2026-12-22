"""List and delete one selected analysis job, including retired SQLite formats."""
from contextlib import closing
from hashlib import sha256
import json
import sqlite3

from flask import abort, flash, redirect, render_template, request, url_for
from freetext_bottom_up import check, digest

LEGACY = {'wave': ('wave_text_jobs', 'Früherer Wellenauftrag'),
          'single': ('text_jobs', 'Früherer Einzelauftrag')}
DEPENDENTS = ('ft_active', 'ft_bu_ratings', 'ft_bu_edits', 'ft_changes', 'ft_reviews', 'ft_summaries',
              'ft_topics', 'ft_sources', 'ft_statements')


def tables(c):
    return {row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def available_waves(c, pid):
    waves = [r[0] for r in c.execute('''SELECT wave FROM answers WHERE project=?
              GROUP BY wave ORDER BY MIN(date) DESC,wave DESC''', (pid,))]
    existing = tables(c)
    for table in ['ft_jobs', *(name for name, _ in LEGACY.values())]:
        if table in existing:
            for wave, in c.execute(f'SELECT DISTINCT wave FROM {table} WHERE project=?', (pid,)):
                if wave and wave not in waves:
                    waves.append(wave)
    return waves


def office_name(c, jid):
    # One lookup per office, even if there are many generations of the same job.
    row = c.execute("""SELECT json_extract(snapshot,'$.reports') FROM ft_jobs
                       WHERE id=? AND json_valid(snapshot)""", (jid,)).fetchone()
    if row and row[0]:
        for report in json.loads(row[0]).values():
            if report.get('office'):
                return report['office'][0][1]
    return 'Gesamt'


def inventory(c, pid, wave):
    jobs = []
    names = {}
    for row in c.execute('''SELECT j.id,j.created,j.format,j.office,
            (SELECT count(*) FROM ft_versions WHERE job=j.id) AS versions,
            EXISTS(SELECT 1 FROM ft_versions v JOIN ft_active a ON a.version=v.id
                   WHERE v.job=j.id) AS active
            FROM ft_jobs j WHERE j.project=? AND j.wave=? AND j.format IN (4,5)
            ORDER BY j.format DESC,j.rowid DESC''', (pid,wave)):
        if row['office'] not in names:
            names[row['office']] = office_name(c,row['id'])
        jobs.append(dict(row, kind='ft', label=names[row['office']]))
    existing = tables(c)
    for kind,(table,label) in LEGACY.items():
        if table in existing:
            cols = {r[1] for r in c.execute(f'PRAGMA table_info({table})')}
            date = 'created' if 'created' in cols else "''"
            for jid,created in c.execute(f'SELECT id,{date} FROM {table} WHERE project=? AND wave=? ORDER BY rowid DESC',
                                         (pid,wave)):
                jobs.append(dict(id=jid, kind=kind, label=label, created=created))
    return jobs


def deletion_plan(c, pid, kind, jid):
    if kind not in ('ft', *LEGACY):
        abort(404)
    table = 'ft_jobs' if kind == 'ft' else LEGACY[kind][0]
    existing = tables(c)
    if table not in existing:
        abort(404)
    row = c.execute(f'SELECT * FROM {table} WHERE id=? AND project=?',(jid,pid)).fetchone()
    if not row:
        abort(404)
    active = False
    if kind == 'ft':
        check(row['format'] in (4,5), 'Unbekanntes Auftragsformat.')
        label = office_name(c,jid) + ' · Format ' + str(row['format'])
        versions = [tuple(v) for v in c.execute('''SELECT v.id,v.revision,v.state,a.version
                    FROM ft_versions v LEFT JOIN ft_active a ON a.version=v.id
                    WHERE v.job=? ORDER BY v.id''',(jid,))]
        active = any(v[3] is not None for v in versions)
        children = DEPENDENTS
        condition = 'version IN (SELECT id FROM ft_versions WHERE job=?)'
        summary = f'{len(versions)} Auswertungen'
    else:
        label = LEGACY[kind][1]
        children = [t for t in ('wave_text_parts','text_concerns','wave_syntheses')
                    if kind == 'wave' and t in existing]
        condition = 'job=?'
        versions = []
        for child in children:
            cols = {r[1] for r in c.execute(f'PRAGMA table_info({child})')}
            rev = 'revision' if 'revision' in cols else 'rowid'
            versions.append(tuple(c.execute(f'SELECT count(*),sum({rev}) FROM {child} WHERE job=?',(jid,)).fetchone()))
        summary = 'Alle gespeicherten Teile und Ergebnisse'
    # Hash the potentially large snapshot once, without JSON-escaping the entire job.
    state = {k:sha256(v.encode()).hexdigest() if isinstance(v,str) else v for k,v in dict(row).items()}
    revision = digest([kind,state,versions])
    return dict(id=jid,wave=row['wave'],label=label,summary=summary,active=active,
                created=dict(row).get('created',''),revision=revision), table, children, condition


def register_cleanup(app, db, project):
    @app.route('/p/<int:pid>/freitext-loeschen/<kind>/<jid>',methods=['GET','POST'])
    def remove_text_job(pid,kind,jid):
        p = project(pid)
        with closing(db()) as c,c:
            c.execute('BEGIN IMMEDIATE' if request.method=='POST' else 'BEGIN')
            job,table,children,condition = deletion_plan(c,pid,kind,jid)
            if request.method=='GET':
                return render_template('ft_delete.html',p=p,job=job,tab='texts')
            check(request.form.get('revision')==job['revision'],'Auftrag verändert. Bitte erneut prüfen.')
            check(request.form.get('confirm')=='yes','Löschung ausdrücklich bestätigen.')
            if job['active']:
                check(request.form.get('active')=='yes','Aktive Freigabe ausdrücklich bestätigen.')
            for child in children:
                c.execute(f'DELETE FROM {child} WHERE {condition}',(jid,))
            if kind=='ft':
                c.execute('DELETE FROM ft_versions WHERE job=?',(jid,))
            check(c.execute(f'DELETE FROM {table} WHERE project=? AND id=?',(pid,jid)).rowcount==1,
                  'Auftrag nicht mehr eindeutig.')
        flash('Auftrag und zugehörige Auswertungen gelöscht. Der freie Platz ist wiederverwendbar.')
        with closing(db()) as c:
            wave = job['wave'] if job['wave'] in available_waves(c,pid) else None
        return redirect(url_for('bu_home',pid=pid,focus_wave=wave),code=303)

    @app.post('/p/<int:pid>/freitext-komprimieren')
    def compact_text_db(pid):
        project(pid)
        check(request.form.get('confirm')=='yes','Komprimierung bestätigen.')
        try:
            with closing(db()) as c:
                c.execute('VACUUM')
        except sqlite3.Error:
            flash('Komprimierung nicht möglich. Bitte freien Speicher prüfen und andere Zugriffe beenden.')
        else:
            flash('Datenbank komprimiert.')
        return redirect(url_for('bu_home',pid=pid),code=303)
