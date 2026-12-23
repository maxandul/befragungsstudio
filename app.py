from __future__ import annotations
import io
import json
import secrets
import sqlite3
from collections import Counter
from contextlib import closing, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, urlencode
from werkzeug.exceptions import HTTPException

from flask import (Flask, abort, flash, redirect, render_template, request, send_file, jsonify,
                   session, url_for, g)
from core import MINIMUM, read_table, normalize, content_hash, aggregate
from report_cockpit import display_options, editorial_values
from report_filenames import report_filename, wave_period
from organisation import tree, organisation_entries
from population import direct_invitations
import freetext_store
from segment_preview import SegmentPreviews
from survey_sources import SurveySources, install_source_revisions, load_sources
from report_data_boundary import quantitative_row, freetext_unit
from report_groups import virtual_units, in_report_branch, report_unit_name

ROOT = Path(__file__).resolve().parent
DIMENSIONS = ['Amt', 'Bereich', 'Abteilung', 'RAV Gruppe', 'RAV', 'Team']
TYPES = {'ignore': 'Nicht auswerten', 'scale': 'Skala', 'choice_single': 'Einfachauswahl',
         'choice_multiple': 'Mehrfachauswahl', 'yesno': 'Ja/Nein', 'text': 'Freitext'}
DEFAULT_MISSING = 'Keine Antwort\nKeine Anmerkung\nKann ich noch nicht beurteilen\nN. v.'


@dataclass
class ReportOutline:
    project: dict
    available: list
    focus_wave: str
    selected: list
    reference_wave: str
    minimum: int
    sources: tuple
    dimensions: dict
    nodes: list
    reference_nodes: list
    dated: dict
    virtual_by_wave: dict
    virtual_issues: dict


@dataclass
class ReportSelection(ReportOutline):
    """Inputs for one wave selection. A ZIP shares them across its OE reports."""
    eligible: set
    selected_records: list
    grounds: list
    wave_nodes: dict
    participation_policies: dict
    comparison_rows: dict = field(default_factory=dict)
    freetext_read: object = None

    def filename(self, unit):
        period=wave_period(self.reference_wave,self.dated.get(self.reference_wave))
        return report_filename(period,unit)


def report_minimum():
    return MINIMUM


def create_app(instance=None):
    app = Flask(__name__)
    report_icon='data:image/svg+xml,'+quote((ROOT/'static/favicon.svg').read_text(encoding='utf-8'))
    data_dir = Path(instance or ROOT / 'instance')
    data_dir.mkdir(parents=True, exist_ok=True)
    freetext_store.back_up_before_upgrade(data_dir)
    key = data_dir / 'secret.key'
    if not key.exists():
        key.write_text(secrets.token_hex(32))
    app.secret_key = key.read_text()
    app.config.update(MAX_CONTENT_LENGTH=60*1024*1024, SESSION_COOKIE_HTTPONLY=True,
                      MAX_FORM_PARTS=20000,MAX_FORM_MEMORY_SIZE=5*1024*1024,
                      SESSION_COOKIE_NAME='befragungsstudio_session',
                      SESSION_COOKIE_SAMESITE='Strict', DATA_DIR=data_dir)

    def db():
        conn = sqlite3.connect(data_dir / 'studio.sqlite3')
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY,name TEXT NOT NULL,kind TEXT NOT NULL,
          config TEXT NOT NULL DEFAULT '{}',min_n INTEGER NOT NULL DEFAULT 5);
        CREATE TABLE IF NOT EXISTS staged(id TEXT PRIMARY KEY,project INTEGER,filename TEXT,hash TEXT,content TEXT);
        CREATE TABLE IF NOT EXISTS answers(project INTEGER,wave TEXT,feedback TEXT,source TEXT,
          answer TEXT,date TEXT,raw TEXT,PRIMARY KEY(project,wave,feedback,source));
        CREATE TABLE IF NOT EXISTS questions(project INTEGER,source TEXT,canonical TEXT,label TEXT,
          type TEXT,theme TEXT DEFAULT '',minimum REAL DEFAULT 1,maximum REAL DEFAULT 5,
          top_from REAL DEFAULT 4,missing TEXT,options TEXT DEFAULT '',include INTEGER DEFAULT 1,
          PRIMARY KEY(project,source));
        CREATE TABLE IF NOT EXISTS mappings(id INTEGER PRIMARY KEY,project INTEGER,wave TEXT,
          dimension TEXT,source TEXT,UNIQUE(project,wave,dimension));
        CREATE TABLE IF NOT EXISTS aliases(id INTEGER PRIMARY KEY,project INTEGER,wave TEXT,
          dimension TEXT,source TEXT,target TEXT,UNIQUE(project,wave,dimension,source));
        CREATE TABLE IF NOT EXISTS grounds(project INTEGER,wave TEXT,dimension TEXT,unit TEXT,
          total INTEGER NOT NULL,PRIMARY KEY(project,wave,dimension,unit));
        CREATE TABLE IF NOT EXISTS ground_leaders(project INTEGER,wave TEXT,dimension TEXT,unit TEXT,
          total INTEGER NOT NULL,PRIMARY KEY(project,wave,dimension,unit));
        CREATE TABLE IF NOT EXISTS participation_policies(project INTEGER,wave TEXT,dimension TEXT,unit TEXT,
          mode TEXT NOT NULL,rate REAL,note TEXT NOT NULL,
          PRIMARY KEY(project,wave,dimension,unit),
          CHECK ((mode='published' AND rate IS NOT NULL AND rate>=0 AND rate<=100 AND length(trim(note))>0)
                 OR (mode='omit' AND rate IS NULL)));
        CREATE TABLE IF NOT EXISTS population_snapshots(project INTEGER,wave TEXT,
          source TEXT,source_hash TEXT,reference_hash TEXT,details TEXT,created TEXT,
          PRIMARY KEY(project,wave));
        CREATE TABLE IF NOT EXISTS population_oe(project INTEGER,wave TEXT,code TEXT,total INTEGER,
          PRIMARY KEY(project,wave,code));
        CREATE TABLE IF NOT EXISTS imports(id INTEGER PRIMARY KEY,project INTEGER,filename TEXT,
          hash TEXT,rows INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS organisation(code TEXT PRIMARY KEY,attributes TEXT);
        CREATE TABLE IF NOT EXISTS organisation_history(valid_from TEXT PRIMARY KEY,entries TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS report_notes(project INTEGER,scope TEXT,wave TEXT,theme TEXT,body TEXT,
          PRIMARY KEY(project,scope,wave,theme));
        CREATE TABLE IF NOT EXISTS report_evidence(project INTEGER,scope TEXT,wave TEXT,theme TEXT,token TEXT,
          PRIMARY KEY(project,scope,wave,theme,token));
        CREATE TABLE IF NOT EXISTS report_migrations(project INTEGER,version TEXT,PRIMARY KEY(project,version));
        CREATE TABLE IF NOT EXISTS question_exclusions(project INTEGER,source TEXT,wave TEXT,reason TEXT,
          PRIMARY KEY(project,source,wave));
        CREATE TABLE IF NOT EXISTS question_settings(project INTEGER PRIMARY KEY,missing TEXT NOT NULL);
        ''')
        if 'missing_override' not in [r[1] for r in c.execute('PRAGMA table_info(questions)')]:
            c.execute('ALTER TABLE questions ADD COLUMN missing_override INTEGER NOT NULL DEFAULT 0')
            c.execute('UPDATE questions SET missing_override=1 WHERE missing != ?', (DEFAULT_MISSING,))
        for column,definition in [('same_wording','INTEGER NOT NULL DEFAULT 0'),('sort_order','INTEGER NOT NULL DEFAULT 0'),('text_parent',"TEXT NOT NULL DEFAULT ''")]:
            if column not in [r[1] for r in c.execute('PRAGMA table_info(questions)')]:
                c.execute(f'ALTER TABLE questions ADD COLUMN {column} {definition}')
        from report_themes import apply_afa_report_defaults
        apply_afa_report_defaults(c)
        install_source_revisions(c)
        freetext_store.install(c)

    def project(pid, connection=None):
        with (nullcontext(connection) if connection is not None else closing(db())) as c:
            p = c.execute('SELECT * FROM projects WHERE id=?', (pid,)).fetchone()
        if not p:
            abort(404)
        return dict(p)

    segment_previews=SegmentPreviews(db)
    source_cache=SurveySources(db,DEFAULT_MISSING)

    def survey_snapshot(pid, wave=None):
        snapshots=g.setdefault('survey_snapshots',{})
        if (pid,None) in snapshots:
            return snapshots[(pid,None)]
        if (pid,wave) not in snapshots:
            snapshots[(pid,wave)]=source_cache.get(pid,wave)
        return snapshots[(pid,wave)]

    def result_sources(pid, wave=None):
        return survey_snapshot(pid,wave)[0]

    def adjusted_grounds(pid, records, grounds, connection=None):
        role_waves={r['wave'] for r in records if 'Kadertyp (subject)' in r['raw'] or 'Kadertyp' in r['raw']}
        with (nullcontext(connection) if connection is not None else closing(db())) as c:
            leader_totals={(r['wave'],r['dimension'],r['unit']):r['total'] for r in c.execute('SELECT * FROM ground_leaders WHERE project=?',(pid,))}
        adjusted=[]
        for ground in grounds:
            row=dict(ground)
            leaders=leader_totals.get((row['wave'],row['dimension'],row['unit']))
            row['inclusive_total']=row['total']
            row['leaders']=leaders
            row['leader_basis_missing']=row['wave'] in role_waves and (leaders is None or leaders>row['total'])
            if row['wave'] in role_waves:
                row['total']=row['total']-leaders if leaders is not None and leaders<=row['total'] else None
            adjusted.append(row)
        return adjusted

    @app.before_request
    def protect():
        session.setdefault('csrf', secrets.token_hex(24))
        if request.method == 'POST' and request.form.get('csrf') != session['csrf']:
            if request.accept_mimetypes.best=='application/json':
                return jsonify(error='Die Formularsitzung wurde erneuert. Ihre Änderungen wurden noch nicht verarbeitet.',
                               code='csrf_expired'),400
            abort(400, 'Formular abgelaufen. Bitte Seite neu laden.')

    @app.get('/session/csrf')
    def session_token():
        # Gleicher Ursprung; keine Freigabe per CORS. Erlaubt die Erneuerung ohne Formularverlust.
        return jsonify(csrf=session['csrf'])

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.errorhandler(ValueError)
    def bad_input(error):
        if request.accept_mimetypes.best=='application/json':
            return jsonify(error=str(error)),400
        return render_template('error.html', error=str(error)), 400

    @app.errorhandler(413)
    def too_large(error):
        if request.accept_mimetypes.best=='application/json':
            return jsonify(error='Die Anfrage ist zu gross. Bitte weniger Fragen auf einmal übertragen.',code='request_too_large'),413
        return render_template('error.html', error='Die Datei ist grösser als 60 MB.'), 413

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.accept_mimetypes.best=='application/json':
            return jsonify(error=error.description,code='http_error'),error.code
        return render_template('error.html',error=error.description),error.code

    @app.errorhandler(500)
    def server_error(error):
        import traceback
        from datetime import datetime
        reference=secrets.token_hex(4)
        original=getattr(error,'original_exception',None) or error
        try:
            with (data_dir/'app.log').open('a',encoding='utf-8') as log:
                log.write(f'\n{datetime.now().isoformat()} Fehler {reference}\n')
                log.write(''.join(traceback.format_exception(original)))
        except OSError:
            pass
        message=f'Serverfehler beim Verarbeiten. Kennung: {reference}. Details stehen in instance/app.log. Ihre Eingaben bleiben im Formular.'
        if request.accept_mimetypes.best=='application/json':
            return jsonify(error=message,code='server_error',reference=reference),500
        return render_template('error.html',error=message),500

    @app.route('/')
    def home():
        with db() as c:
            projects = [dict(r) for r in c.execute('SELECT * FROM projects ORDER BY name')]
        return render_template('home.html', projects=projects, kind=request.args.get('kind', 'echonovum'))

    @app.post('/projects')
    def new_project():
        name = request.form['name'].strip()
        kind = request.form['kind']
        if not name or kind not in ('echonovum', 'other'):
            raise ValueError('Name und Bereich auswählen.')
        with db() as c:
            pid = c.execute('INSERT INTO projects(name,kind) VALUES(?,?)', (name, kind)).lastrowid
        return redirect(url_for('overview', pid=pid))

    @app.route('/p/<int:pid>')
    def overview(pid):
        p = project(pid)
        with db() as c:
            imports = c.execute('SELECT * FROM imports WHERE project=? ORDER BY id DESC', (pid,)).fetchall()
            counts = c.execute('SELECT wave,COUNT(DISTINCT feedback) n,COUNT(*) answers FROM answers WHERE project=? GROUP BY wave', (pid,)).fetchall()
        return render_template('overview.html', p=p, imports=imports, counts=counts, tab='overview')

    @app.post('/p/<int:pid>/upload')
    def upload(pid):
        project(pid)
        file = request.files['file']
        if not file.filename:
            raise ValueError('Bitte eine Datei auswählen.')
        data = file.read()
        sheet = request.form.get('sheet', '').strip()
        df = read_table(data, file.filename, sheet or 0)
        token = secrets.token_hex(16)
        with db() as c:
            c.execute('INSERT INTO staged VALUES(?,?,?,?,?)',
                      (token, pid, Path(file.filename).name, content_hash(data), df.to_json(orient='split')))
        return redirect(url_for('configure', pid=pid, token=token))

    @app.route('/p/<int:pid>/import/<token>', methods=['GET', 'POST'])
    def configure(pid, token):
        import pandas as pd
        p = project(pid)
        with db() as c:
            staged = c.execute('SELECT * FROM staged WHERE id=? AND project=?', (token, pid)).fetchone()
        if not staged:
            abort(404)
        df = pd.read_json(io.StringIO(staged['content']), orient='split', dtype=False).fillna('').astype(str)
        saved = json.loads(p['config'])
        if request.method == 'POST':
            cfg = {k: request.form.get(k, '') for k in ['mode','feedback','qid','title','type','answer','date','wave','fixed_wave','periods','wave_mode']}
            if cfg['wave_mode']=='periods' and 'period_name' in request.form:
                period_rows=zip(request.form.getlist('period_name'),request.form.getlist('period_start'),request.form.getlist('period_end'))
                cfg['periods']='\n'.join(' | '.join(row) for row in period_rows if any(value.strip() for value in row))
            cfg['questions'] = {col: request.form.get(f'q_{i}', 'ignore') for i,col in enumerate(df.columns)}
            records = normalize(df, cfg, staged['hash'])
            # Erst Vorschau; Originaldaten bleiben bis zur expliziten Übernahme unberührt.
            if request.form.get('commit') != 'yes':
                return render_template('confirm.html', p=p, token=token, cfg=cfg,
                    count=len(records), feedbacks=len({(r['wave'],r['feedback']) for r in records}),
                    wave_counts={w:len({r['feedback'] for r in records if r['wave']==w}) for w in sorted({r['wave'] for r in records})}, tab='overview')
            with db() as c:
                for r in records:
                    typ = r['type'] if r['type'] in TYPES else 'text'
                    c.execute('''INSERT OR IGNORE INTO questions(project,source,canonical,label,type,missing)
                      VALUES(?,?,?,?,?,?)''', (pid,r['source'],r['source'],r['title'],typ,
                      'Keine Antwort\nKeine Anmerkung\nKann ich noch nicht beurteilen\nN. v.'))
                    c.execute('''INSERT INTO answers VALUES(?,?,?,?,?,?,?) ON CONFLICT(project,wave,feedback,source)
                      DO UPDATE SET answer=excluded.answer,date=excluded.date,raw=excluded.raw''',
                      (pid,r['wave'],r['feedback'],r['source'],r['answer'],r['date'],json.dumps(r['raw'],ensure_ascii=False)))
                c.execute('UPDATE projects SET config=? WHERE id=?', (json.dumps(cfg),pid))
                c.execute('INSERT INTO imports(project,filename,hash,rows) VALUES(?,?,?,?)',
                          (pid,staged['filename'],staged['hash'],len(records)))
                c.execute('DELETE FROM staged WHERE id=?',(token,))
            flash('Daten übernommen. Bekannte Antworten wurden aktualisiert; neue wurden ergänzt.')
            return redirect(url_for('questions', pid=pid))
        defaults = {'mode':'long' if p['kind']=='echonovum' else 'wide', 'feedback':'Feedback ID',
                    'qid':'Question ID','title':'Question title','type':'Question type','answer':'Answer',
                    'date':'Answer given at','wave':'Befragung (object)',
                    'wave_mode':'month' if p['kind']=='echonovum' else 'fixed'}
        defaults.update(saved)
        if saved and not saved.get('wave_mode'):
            defaults['wave_mode']='legacy'
        from core import parse_rules, date_value
        period_rows=[dict(name=n,start=a,end=b) for n,a,b in parse_rules(defaults.get('periods',''))]
        months={}
        if defaults.get('date') in df.columns:
            for value in df[defaults['date']].unique():
                try:
                    date=date_value(value)
                    if date:
                        months[date[:7]]=True
                except ValueError:
                    pass
        period_rows += [dict(name='',start='',end='') for _ in range(3)]
        return render_template('configure.html', p=p, columns=list(df.columns), sample=df.head(3).values.tolist(),
                               cfg=defaults, types=TYPES, filename=staged['filename'], tab='overview',
                               period_rows=period_rows, months=sorted(months))

    @app.route('/p/<int:pid>/questions', methods=['GET','POST'])
    def questions(pid):
        p = project(pid)
        with db() as c:
            qs = [dict(r) for r in c.execute('SELECT * FROM questions WHERE project=? ORDER BY theme,sort_order,label,source', (pid,))]
            groups={}
            for q in qs:
                groups.setdefault(q['canonical'],[]).append(q)
            setting=c.execute('SELECT missing FROM question_settings WHERE project=?',(pid,)).fetchone()
            common_missing=setting[0] if setting else DEFAULT_MISSING
            if request.method == 'POST':
                f=request.form
                # Vor Änderungen wird alles geprüft; bei Fehler bleibt die Transaktion unverändert.
                pending=[]
                keys=f.getlist('group_key')
                if len(keys)!=len(set(keys)) or set(keys)!=set(groups):
                    raise ValueError('Die Fragenliste hat sich geändert. Bitte Änderungen sichern und die Seite neu laden.')
                common_missing=f.get('common_missing',common_missing).strip()
                for i,key in enumerate(keys):
                    def value(field):
                        return f.get(f'{field}_{i}','')
                    try:
                        lo,hi,top=[float(value(k)) for k in ('minimum','maximum','top_from')]
                    except ValueError:
                        raise ValueError('Bitte gültige Zahlen für die Skala angeben.')
                    import math
                    if not all(math.isfinite(n) for n in (lo,hi,top)) or lo>=hi or not lo<=top<=hi:
                        raise ValueError(f'Skalengrenzen oder Zustimmungsgrenze prüfen: {value("label")}')
                    typ,label=value('type'),value('label').strip()
                    if typ not in TYPES or typ=='ignore' or not label:
                        raise ValueError('Jede Frage benötigt eine Bezeichnung und einen gültigen Typ.')
                    try:
                        order=int(f.get(f'sort_order_{i}',groups[key][0]['sort_order']))
                    except (ValueError,TypeError):
                        raise ValueError('Die Reihenfolge muss eine ganze Zahl sein.')
                    if not 0<=order<=1000000:
                        raise ValueError('Die Reihenfolge muss zwischen 0 und 1000000 liegen.')
                    text_parent=f.get(f'text_parent_{i}',groups[key][0]['text_parent']) if typ=='text' else ''
                    if text_parent and (text_parent not in groups or groups[text_parent][0]['type']=='text'):
                        raise ValueError('Die zugehörige Frage muss eine vorhandene quantitative Frage sein.')
                    same_wording = (typ == 'scale' and len(groups[key]) > 1 and
                                    (value('same_wording') == 'on' if value('wording_control')
                                     else all(q['same_wording'] for q in groups[key])))
                    pending.append(dict(same_wording=int(same_wording),canonical=key,label=label,type=typ,theme=value('theme').strip(),
                        minimum=lo,maximum=hi,top_from=top,missing=value('missing').strip(),
                        missing_override=int(value('missing_override')=='on'),options=value('options'),
                        include=int(value('include')=='on'),sort_order=order,text_parent=text_parent))
                selected=set(f.getlist('selected_group'))
                order_changed=any(q['sort_order']!=groups[q['canonical']][0]['sort_order'] or
                                  q['theme']!=groups[q['canonical']][0]['theme'] for q in pending)
                action=f.get('action','save')
                split_source=f.get('split_source','')
                if action=='link':
                    target=f.get('link_target','')
                    if target not in groups or not selected or not selected.issubset(groups):
                        raise ValueError('Bitte Fragen markieren und eine gemeinsame Zielfrage auswählen.')
                    all_keys=selected|{target}
                    source_ids=[q['source'] for key in all_keys for q in groups[key]]
                    placeholders=','.join('?' for _ in source_ids)
                    overlap=c.execute(f"""SELECT wave,feedback FROM answers WHERE project=? AND source IN ({placeholders})
                        GROUP BY wave,feedback HAVING COUNT(*)>1 LIMIT 1""",(pid,*source_ids)).fetchone()
                    if overlap:
                        raise ValueError('Eine Teilnahme enthält mehrere der ausgewählten Quellfragen. '
                                         'Die Verknüpfung würde Antworten doppelt zählen. Bitte diese Fragen getrennt lassen.')
                    chosen=next(q for q in pending if q['canonical']==target)
                    for q in pending:
                        if q['canonical'] in all_keys and q['type']!=chosen['type']:
                            raise ValueError('Für eine Verknüpfung müssen die Fragetypen übereinstimmen.')
                        if q['canonical'] in all_keys and q['type']=='scale' and (q['minimum'],q['maximum'],q['top_from'])!=(chosen['minimum'],chosen['maximum'],chosen['top_from']):
                            raise ValueError('Skala und Zustimmungsgrenze müssen für verknüpfte Fragen übereinstimmen.')
                    # Zielfrage bestimmt Berichtsname und Berechnung; Rohantworten bleiben erhalten.
                    # A new combination needs an explicit decision about all its sources.
                    chosen['same_wording'] = int(chosen['type']=='scale' and f.get('link_same_wording')=='on')
                    pending=[{**chosen,'old_key':q['canonical']} if q['canonical'] in all_keys else {**q,'old_key':q['canonical']} for q in pending]
                else:
                    pending=[{**q,'old_key':q['canonical']} for q in pending]
                if split_source and split_source not in {q['source'] for q in qs}:
                    raise ValueError('Die zu trennende Quellfrage wurde nicht gefunden.')
                types_after={q['canonical']:q['type'] for q in pending}
                for q in pending:
                    if action=='link' and q['text_parent'] in all_keys:
                        q['text_parent']=target
                    if q['text_parent'] and types_after.get(q['text_parent']) in (None,'text'):
                        raise ValueError('Die zugehörige Frage muss auch nach dem Speichern quantitativ sein.')
                if f.get('wave_settings_present')=='yes':
                    valid_pairs={(r['source'],r['wave']) for r in c.execute('SELECT DISTINCT source,wave FROM answers WHERE project=?',(pid,))}
                    excluded=set()
                    for encoded in f.getlist('excluded_wave'):
                        pair=tuple(json.loads(encoded))
                        if pair not in valid_pairs:
                            raise ValueError('Unbekannte Frage oder Welle beim Ausschluss.')
                        excluded.add(pair)
                    for source,wave in valid_pairs:
                        if (source,wave) in excluded:
                            c.execute('INSERT OR IGNORE INTO question_exclusions VALUES(?,?,?,?)',(pid,source,wave,'Manuell ausgeschlossen'))
                        else:
                            c.execute('DELETE FROM question_exclusions WHERE project=? AND source=? AND wave=?',(pid,source,wave))
                for q in pending:
                    c.execute("""UPDATE questions SET canonical=?,label=?,type=?,theme=?,minimum=?,maximum=?,
                      top_from=?,missing=?,options=?,include=?,missing_override=?,sort_order=?,text_parent=?,same_wording=? WHERE project=? AND canonical=?""",
                      (q['canonical'],q['label'],q['type'],q['theme'],q['minimum'],q['maximum'],q['top_from'],
                       q['missing'],q['options'],q['include'],q['missing_override'],q['sort_order'],q['text_parent'],q['same_wording'],pid,q['old_key']))
                if split_source:
                    c.execute('''UPDATE questions SET same_wording=0 WHERE project=? AND canonical=(
                        SELECT canonical FROM questions WHERE project=? AND source=?)''',(pid,pid,split_source))
                    c.execute('UPDATE questions SET canonical=? WHERE project=? AND source=?',
                              ('separate_'+secrets.token_hex(8),pid,split_source))
                c.execute('INSERT INTO question_settings VALUES(?,?) ON CONFLICT(project) DO UPDATE SET missing=excluded.missing',
                          (pid,common_missing))
                if request.accept_mimetypes.best=='application/json':
                    return jsonify(message='Alle Änderungen gespeichert.',reload=action=='link' or bool(split_source) or order_changed)
                flash('Alle Änderungen gespeichert.')
                return redirect(url_for('questions',pid=pid))
            wave_sources={}
            for r in c.execute('SELECT source,wave,COUNT(DISTINCT feedback) n FROM answers WHERE project=? GROUP BY source,wave ORDER BY wave',(pid,)):
                wave_sources.setdefault(r['source'],[]).append(dict(r))
            exclusions={(r['source'],r['wave']):r['reason'] for r in c.execute('SELECT * FROM question_exclusions WHERE project=?',(pid,))}
            for source, waves in wave_sources.items():
                for w in waves:
                    w['excluded']=(source,w['wave']) in exclusions
                    w['reason']=exclusions.get((source,w['wave']),'')
                    w['value']=json.dumps([source,w['wave']])
            originals={}
            for source,wording in c.execute("""SELECT DISTINCT source,json_extract(raw,'$.Question')
                    FROM answers WHERE project=?""",(pid,)):
                if wording:
                    originals.setdefault(source,set()).add(wording)
            cards=[]
            for key, members in groups.items():
                q=dict(members[0])
                q['members']=members
                q['source_waves']={m['source']:wave_sources.get(m['source'],[]) for m in members}
                q['originals']={m['source']:sorted(originals.get(m['source'],[])) for m in members}
                cards.append(q)
        return render_template('questions.html', p=p, types=TYPES, cards=cards, common_missing=common_missing,
                               parent_choices=[q for q in cards if q['type']!='text'],tab='questions')

    @app.route('/p/<int:pid>/segments', methods=['GET','POST'])
    def segments(pid):
        p = project(pid)
        with db() as c:
            if request.method == 'POST':
                f=request.form
                dim=f['dimension'].strip()
                if dim=='__custom__':
                    dim=f.get('custom_dimension','').strip()
                if not dim or dim=='__custom__':
                    raise ValueError('Bitte eine Merkmalsbezeichnung angeben.')
                if f['action']=='mapping':
                    c.execute('INSERT INTO mappings(project,wave,dimension,source) VALUES(?,?,?,?) ON CONFLICT(project,wave,dimension) DO UPDATE SET source=excluded.source',
                              (pid,f['wave'],dim,f['source']))
                else:
                    clear=f.get('clear')=='1'
                    target='' if clear else f.get('target','').strip()
                    if not clear and not target:
                        raise ValueError('Bitte einen Berichtsnamen eingeben oder den Wert weglassen.')
                    c.execute('INSERT INTO aliases(project,wave,dimension,source,target) VALUES(?,?,?,?,?) ON CONFLICT(project,wave,dimension,source) DO UPDATE SET target=excluded.target',
                              (pid,f['wave'],dim,f['source'],target))
                flash('Zuordnung gespeichert.')
                return redirect(url_for('segments',pid=pid,wave=f['wave'],dimension=dim,
                                        source=f['source'] if f['action']=='mapping' else ''))
            waves=[r[0] for r in c.execute('SELECT DISTINCT wave FROM answers WHERE project=? ORDER BY wave',(pid,))]
            mappings=c.execute('SELECT * FROM mappings WHERE project=?',(pid,)).fetchall()
            aliases=c.execute('SELECT * FROM aliases WHERE project=?',(pid,)).fetchall()
        scope=request.args.get('wave') or (waves[0] if waves else '*')
        selected_dimension=request.args.get('dimension','Bereich')
        dimension_options=list(dict.fromkeys([*DIMENSIONS,*[r['dimension'] for r in mappings],
                                              *[r['dimension'] for r in aliases],selected_dimension]))
        return render_template('segments.html', p=p, waves=waves, columns=segment_previews.column_names(pid), mappings=mappings,aliases=aliases,tab='segments',
                               scope=scope,selected_source=request.args.get('source',''),
                               selected_dimension=selected_dimension,dimension_options=dimension_options,
                               mapping_rules=[dict(r) for r in mappings])

    @app.get('/p/<int:pid>/segments/preview')
    def preview_segments(pid):
        project(pid)
        return jsonify(segment_previews.preview(pid, wave=request.args.get('wave','*'),
                       source=request.args.get('source',''),dimension=request.args.get('dimension',''),
                       original=request.args.get('original',''),target=request.args.get('target','').strip(),
                       clear=request.args.get('clear')=='1'))

    @app.post('/p/<int:pid>/rule/delete')
    def delete_rule(pid):
        project(pid)
        table=request.form['table']
        if table not in ('mappings','aliases'):
            abort(400)
        with db() as c:
            c.execute(f'DELETE FROM {table} WHERE id=? AND project=?',(request.form['id'],pid))
        return redirect(url_for('segments',pid=pid))

    @app.route('/p/<int:pid>/grounds', methods=['GET','POST'])
    def grounds(pid):
        p=project(pid)
        with db() as c:
            waves=[r[0] for r in c.execute('SELECT DISTINCT wave FROM answers WHERE project=? ORDER BY wave',(pid,))]
            if request.method=='POST':
                f=request.form
                action=f.get('action','save')
                if action not in ('save','update','delete'):
                    raise ValueError('Unbekannte Grundmengenaktion.')
                c.execute('BEGIN IMMEDIATE')  # Compare the submitted originals and write under one lock.
                original=None
                original_leaders=None
                if action in ('update','delete'):
                    original=tuple(f.get('original_'+field,'') for field in ('wave','dimension','unit'))
                    row=c.execute('SELECT total FROM grounds WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,*original)).fetchone()
                    if not row:
                        raise ValueError('Dieser Eintrag ist nicht mehr vorhanden. Bitte die Seite neu laden.')
                    if f.get('original_total') is not None and str(row['total'])!=f['original_total']:
                        raise ValueError('Der Eintrag wurde zwischenzeitlich geändert. Bitte die Seite neu laden.')
                    leader_row=c.execute('SELECT total FROM ground_leaders WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,*original)).fetchone()
                    original_leaders=leader_row[0] if leader_row else None
                    if 'original_leaders' in f and f['original_leaders']!=(str(original_leaders) if original_leaders is not None else ''):
                        raise ValueError('Der Leitungsanteil wurde zwischenzeitlich geändert. Bitte die Seite neu laden.')
                if action=='delete':
                    c.execute('DELETE FROM grounds WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,*original))
                    c.execute('DELETE FROM ground_leaders WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,*original))
                    flash('Grundmenge gelöscht. Die Rücklaufquote bleibt ohne hinterlegte Grundmenge offen.')
                else:
                    try:
                        total=int(f.get('total',''))
                    except ValueError:
                        raise ValueError('Bitte eine ganze Zahl für die eingeladenen Personen angeben.')
                    if total<0:
                        raise ValueError('Die Grundmenge darf nicht negativ sein.')
                    wave,dim,unit=(f.get(field,'').strip() for field in ('wave','dimension','unit'))
                    if wave not in waves and (not original or wave!=original[0]):
                        raise ValueError('Bitte eine vorhandene Erhebung auswählen.')
                    if bool(dim)!=bool(unit):
                        raise ValueError('Für eine Einheit sind Merkmal und Wert gemeinsam anzugeben.')
                    leader_total=original_leaders
                    if not original and 'leader_total' not in f:
                        existing_leaders=c.execute('SELECT total FROM ground_leaders WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,wave,dim,unit)).fetchone()
                        leader_total=existing_leaders[0] if existing_leaders else None
                    if 'leader_total' in f:
                        try:
                            leader_total=int(f['leader_total']) if f['leader_total'].strip() else None
                        except ValueError:
                            raise ValueError('Bitte eine ganze Zahl für die eingeladenen Leitungspersonen angeben.')
                    if leader_total is not None and not 0<=leader_total<=total:
                        raise ValueError('Der Leitungsanteil muss zwischen null und der Grundmenge liegen.')
                    if original and (wave,dim,unit)!=original:
                        if c.execute('SELECT 1 FROM grounds WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,wave,dim,unit)).fetchone():
                            raise ValueError('Für diese Erhebung und Einheit gibt es bereits eine Grundmenge. Bitte den bestehenden Eintrag bearbeiten.')
                        c.execute('DELETE FROM grounds WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,*original))
                        c.execute('DELETE FROM ground_leaders WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,*original))
                    c.execute('INSERT INTO grounds VALUES(?,?,?,?,?) ON CONFLICT(project,wave,dimension,unit) DO UPDATE SET total=excluded.total',
                              (pid,wave,dim,unit,total))
                    if leader_total is not None:
                        c.execute('INSERT INTO ground_leaders VALUES(?,?,?,?,?) ON CONFLICT(project,wave,dimension,unit) DO UPDATE SET total=excluded.total',(pid,wave,dim,unit,leader_total))
                    elif 'leader_total' in f:
                        c.execute('DELETE FROM ground_leaders WHERE project=? AND wave=? AND dimension=? AND unit=?',(pid,wave,dim,unit))
                    flash('Grundmenge gespeichert. Werte gelten jeweils inklusive Untereinheiten und werden nicht addiert.')
                return redirect(url_for('grounds',pid=pid))
            ground_query='''SELECT g.*,l.total AS leaders FROM grounds g
                            LEFT JOIN ground_leaders l USING(project,wave,dimension,unit)
                            WHERE g.project=?'''
            if 'edit_wave' in request.args:
                identity=(request.args['edit_wave'],request.args.get('dimension',''),request.args.get('unit',''))
                ground=c.execute(ground_query+' AND g.wave=? AND g.dimension=? AND g.unit=?',(pid,*identity)).fetchone()
                if ground is None:
                    raise ValueError('Dieser Eintrag ist nicht mehr vorhanden. Bitte die Grundmengenübersicht neu öffnen.')
                return render_template('ground_edit.html',p=p,g=ground,waves=waves,tab='grounds')
            grounds=c.execute(ground_query+' ORDER BY g.wave,g.dimension,g.unit',(pid,)).fetchall()
            direct_groups = []
            dates = dict(c.execute("SELECT wave,MIN(NULLIF(date,'')) FROM answers WHERE project=? GROUP BY wave",(pid,)))
            for wave in sorted({g['wave'] for g in grounds}):
                entries = organisation_entries(c, (dates.get(wave) or '')[:10])
                counts, issues = direct_invitations(c,pid,wave,entries)
                for path in sorted(counts.keys() | issues.keys()):
                    direct_groups.append(dict(wave=wave, label=' / '.join(name for _,name in path),
                                              invited=counts.get(path), issue=issues.get(path)))
            snapshots=[]
            for row in c.execute('SELECT * FROM population_snapshots WHERE project=? ORDER BY wave',(pid,)):
                snapshot=dict(row)
                snapshot['details']=json.loads(row['details'])
                snapshot['oes']=[dict(r) for r in c.execute('SELECT code,total FROM population_oe WHERE project=? AND wave=? ORDER BY code',(pid,row['wave']))]
                snapshots.append(snapshot)
        check_wave=request.args.get('check_wave','')
        if check_wave:
            direct_groups=[row for row in direct_groups if row['wave']==check_wave]
        return render_template('grounds.html',p=p,waves=waves,grounds=grounds,snapshots=snapshots,direct_groups=direct_groups,check_wave=check_wave,tab='grounds')

    @app.route('/organisation',methods=['GET','POST'])
    def organisation():
        from datetime import date
        with db() as c:
            if request.method=='POST':
                if request.form.get('action')=='entry':
                    row={k:request.form.get(k,'').strip() for k in ['OE_Kürzel','Amt','Bereich','RAV_Gruppe','Abteilung','RAV','Team']}
                    if not row['OE_Kürzel'] or not row['Amt']:
                        raise ValueError('OE-Kürzel und Amt sind erforderlich.')
                    entries={r['OE_Kürzel']:r for r in organisation_entries(c,request.form.get('valid_from',''))}
                    entries[row['OE_Kürzel']]=row
                    entries=list(entries.values())
                else:
                    f=request.files['file']
                    df=read_table(f.read(),f.filename)
                    if 'OE_Kürzel' not in df or 'Amt' not in df:
                        raise ValueError('Die OE-Liste benötigt OE_Kürzel und Amt.')
                    df=df.apply(lambda col:col.str.strip())
                    if df['OE_Kürzel'].eq('').any() or df['OE_Kürzel'].duplicated().any():
                        raise ValueError('OE-Kürzel müssen ausgefüllt und eindeutig sein.')
                    entries=df.to_dict('records')
                valid=request.form.get('valid_from','').strip()
                if not valid:
                    raise ValueError('Bitte den Gültigkeitsbeginn des Verzeichnisses angeben.')
                date.fromisoformat(valid)
                if not c.execute('SELECT 1 FROM organisation_history LIMIT 1').fetchone():
                    baseline=[json.loads(r[0]) for r in c.execute('SELECT attributes FROM organisation')]
                    c.execute('INSERT INTO organisation_history VALUES(?,?)',('',json.dumps(baseline,ensure_ascii=False)))
                c.execute('INSERT INTO organisation_history VALUES(?,?) ON CONFLICT(valid_from) DO UPDATE SET entries=excluded.entries',
                          (valid,json.dumps(entries,ensure_ascii=False)))
                # Gemeinsames aktuelles Lookup bleibt auch für bestehende Werkzeuge verfügbar.
                latest=organisation_entries(c)
                c.execute('DELETE FROM organisation')
                c.executemany('INSERT INTO organisation VALUES(?,?)',[(r['OE_Kürzel'],json.dumps(r,ensure_ascii=False)) for r in latest])
                flash('Organisationsstand gespeichert. Bestehende Antwortzuordnungen und Grundmengen bleiben erhalten.')
                return redirect(url_for('organisation'))
            entries=organisation_entries(c)
            versions=[r[0] for r in c.execute('SELECT valid_from FROM organisation_history ORDER BY valid_from DESC')]
        return render_template('organisation.html',entries=entries,nodes=tree(entries),versions=versions,today=date.today().isoformat())

    def report_tree(observed, date='', connection=None):
        with (nullcontext(connection) if connection is not None else closing(db())) as c:
            entries=organisation_entries(c,date)
        amts={d['Amt'] for d in observed.values() if d.get('Amt')}
        if amts:
            entries=[e for e in entries if e.get('Amt') in amts]
        # Historische Antwortpfade bleiben auswählbar, auch wenn sie nicht mehr im Lookup stehen.
        nodes=tree(entries,observed.values())
        return nodes,tree(entries) if entries else nodes

    def report_outline(pid,args,connection=None):
        p=project(pid,connection)
        with (nullcontext(connection) if connection is not None else closing(db())) as c:
            dated={r[0]:r[1] for r in c.execute('SELECT wave,MIN(NULLIF(date,\'\')) FROM answers WHERE project=? GROUP BY wave',(pid,))}
        available=sorted(dated,key=lambda w:(dated.get(w) or '9999',w))
        focus_wave=args.get('focus_wave','').strip()
        if focus_wave and focus_wave not in available:
            raise ValueError('Die ausgewählte Bezugswelle ist nicht vorhanden.')
        if focus_wave:
            selected=available[:available.index(focus_wave)+1]
        else:
            selected=args.getlist('wave') or available
            if any(w not in available for w in selected):
                raise ValueError('Eine ausgewählte Welle ist nicht vorhanden.')
        selected=[w for w in available if w in selected]
        reference_wave=focus_wave or (selected[-1] if selected else '')
        sources,dimensions=(load_sources(connection,pid,None,DEFAULT_MISSING)
                            if connection is not None else survey_snapshot(pid))
        nodes,reference_nodes=report_tree(dimensions,(dated.get(reference_wave) or '')[:10],connection)
        minimum=report_minimum()
        virtual_by_wave={}
        virtual_issues={}
        from core import heads_unit
        leaders_by_wave={}
        for r in sources[0]:
            if heads_unit(r['raw']):
                leaders_by_wave.setdefault(r['wave'],set()).add((r['wave'],r['feedback']))
        with (nullcontext(connection) if connection is not None else closing(db())) as c:
            for wave in selected:
                entries=organisation_entries(c,(dated.get(wave) or '')[:10])
                invitations,issues=direct_invitations(c,pid,wave,entries)
                wave_dims={k:d for k,d in dimensions.items() if k[0]==wave}
                virtual_by_wave[wave]=virtual_units(sources[0],wave_dims,wave,
                    tree(entries,wave_dims.values()),invitations,minimum,leaders_by_wave.get(wave,set()))
                virtual_issues[wave]=issues
        nodes += [n for n in virtual_by_wave.get(reference_wave,{}).values() if n['reportable']]
        return ReportOutline(p,available,focus_wave,selected,reference_wave,minimum,
                             sources,dimensions,nodes,reference_nodes,dated,virtual_by_wave,virtual_issues)

    def prepare_report_selection(pid,connection=None):
        outline=report_outline(pid,request.args,connection)
        selected,dimensions,dated=outline.selected,outline.dimensions,outline.dated
        records,_,_,_,grounds,_=outline.sources
        grounds=adjusted_grounds(pid,records,grounds,connection)
        eligible=set()
        if outline.focus_wave:
            # Die Bezugswelle bestimmt den Fragenumfang unabhängig von Segment und Fallzahl.
            # Globale und wellenspezifische Ausschlüsse gelten auch für die Fragenauswahl.
            with (nullcontext(connection) if connection is not None else closing(db())) as c:
                eligible={r[0] for r in c.execute('''SELECT DISTINCT q.canonical
                    FROM answers a JOIN questions q ON q.project=a.project AND q.source=a.source
                    LEFT JOIN question_exclusions e ON e.project=a.project AND e.source=a.source AND e.wave=a.wave
                    WHERE a.project=? AND a.wave=? AND q.include=1 AND e.source IS NULL''',(pid,outline.focus_wave))}
        # Grundmengen gehören zu einer Welle. Frühere Antwortpfade dürfen die
        # Zuordnung im aktuellen Organisationsstand nicht mehrdeutig machen.
        wave_nodes={w:report_tree({k:d for k,d in dimensions.items() if k[0]==w},(dated.get(w) or '')[:10],connection)[0] for w in selected}

        with (nullcontext(connection) if connection is not None else closing(db())) as c:
            participation_policies={(r['wave'],r['dimension'],r['unit']):dict(r)
                                    for r in c.execute('SELECT * FROM participation_policies WHERE project=?',(pid,))}
        selected_waves=set(selected)
        selected_records=[r for r in records if r['wave'] in selected_waves]
        return ReportSelection(**vars(outline),eligible=eligible,selected_records=selected_records,
                               grounds=grounds,wave_nodes=wave_nodes,participation_policies=participation_policies)

    def report_scope(nodes,args):
        dimension=args.get('dimension','').strip()
        unit=args.get('unit','').strip()
        if bool(dimension)!=bool(unit):
            raise ValueError('Merkmal und Einheit bitte gemeinsam auswählen oder beide leer lassen.')
        node_id=args.get('oe','')
        node=next((n for n in nodes if n['id']==node_id),None)
        if node_id and node is None:
            raise ValueError('Die ausgewählte Organisationseinheit ist nicht vorhanden.')
        if node:
            dimension,unit=node['dimension'],node['unit']
        return node,dimension,unit

    def report_data(pid, selection=None, connection=None):
        if selection is None:
            selection=prepare_report_selection(pid,connection)
        p=selection.project
        available,selected=selection.available,selection.selected
        focus_wave,reference_wave=selection.focus_wave,selection.reference_wave
        sources,dimensions=selection.sources,selection.dimensions
        records,questions,mappings,aliases,_,exclusions=sources
        grounds=selection.grounds
        nodes,reference_nodes=selection.nodes,selection.reference_nodes
        selected_records=selection.selected_records
        node,dimension,unit=report_scope(nodes,request.args)
        node_id=node['id'] if node else ''
        virtual=bool(node and node.get('virtual'))

        def ground_path_matches(wave, target):
            paths=[n['path'] for n in selection.wave_nodes[wave]
                   if n['dimension']==target['dimension'] and n['unit']==target['unit']]
            return paths==[target['path']]
        include_children=request.args.get('include_children','1')=='1'
        roots=[n for n in reference_nodes if not n['parent']]
        single_root=roots[0] if len(roots)==1 else None
        child_scope=node or (single_root if not dimension else None)
        child_parent=child_scope['id'] if child_scope else ''
        child_nodes=[]
        if reference_wave and not virtual and (node or not dimension):
            child_nodes=[n for n in reference_nodes if n['parent']==child_parent]

        def scoped_results(data, dimension='', unit='', path=()):
            return aggregate(data,questions,mappings,aliases,dimension,unit,exclusions,path,
                             exclude_leaders=True,dimensions=dimensions)

        def direct_results(group, data):
            members=group['members']
            return scoped_results([r for r in data if (r['wave'],r['feedback']) in members],path=group['path'])

        if virtual:
            # Historical points require a consistent, reportable cohort of their own.
            members=set().union(*(g['members'] for w in selected
                          if (g:=selection.virtual_by_wave[w].get(node_id)) and g['reportable']))
            rows,participation=direct_results(dict(members=members,path=node['path']),selected_records)
        else:
            rows,participation=scoped_results(selected_records,dimension,unit,node['path'] if node else ())

        def mark_complete_population(items, participants, population, target=None, dim='', name=''):
            # Use actual, leader-adjusted counts, never displayed historical rates.
            if target:
                dim,name=target['dimension'],target['unit']
            for row in items:
                if row['wave'] not in selected or row['type']!='scale':continue
                matches=[g for g in population if g['wave']==row['wave'] and g['dimension']==dim and g['unit']==name]
                unique=ground_path_matches(row['wave'],target) if target else (
                    not dim or len([n for n in selection.wave_nodes[row['wave']] if n['dimension']==dim and n['unit']==name])==1)
                ground=matches[0] if len(matches)==1 and unique else {}
                total=ground.get('total')
                row['complete_population']=bool(total and not ground.get('leader_basis_missing')
                                                and row['n']==total and participants.get(row['wave'])==total)
                if row['complete_population']:
                    row['mean_ci95']=row['top2_ci95']=None

        if virtual:
            for row in rows:
                group=selection.virtual_by_wave[row['wave']][node_id]
                total=group['invited']
                row['complete_population']=row['type']=='scale' and row['n']==total
                if row['complete_population']:
                    row['mean_ci95']=row['top2_ci95']=None
        else:
            mark_complete_population(rows,participation,grounds,node,dimension,unit)
        if focus_wave:
            rows=[r for r in rows if r['canonical'] in selection.eligible]
        rows=[r for r in rows if r['wave'] in selected]

        minimum=selection.minimum
        from participation import apply_participation_policy, protect_participation
        rates=[]
        for wave in available:
            n=participation.get(wave,0)
            if wave not in selected:
                continue
            if virtual:
                group=selection.virtual_by_wave[wave].get(node_id)
                valid=bool(group and group['reportable'])
                rates.append(dict(wave=wave,n=n if valid else None,total=group['invited'] if valid else None,
                                  rate=group['rate'] if valid else None,unavailable=not valid,rate_mode='',rate_note=''))
                continue
            matches=[g for g in grounds if g['wave']==wave and g['dimension']==dimension and g['unit']==unit]
            total=matches[0]['total'] if matches else None
            ambiguous=bool((node and not ground_path_matches(wave,node)) or
                           (not node and dimension and len([n for n in selection.wave_nodes[wave]
                           if n['dimension']==dimension and n['unit']==unit])!=1))
            if ambiguous:
                total=None  # Mehrdeutige Grundmengen dürfen nicht für Teilpfade verwendet werden.
            rates.append(apply_participation_policy(dict(wave=wave,n=n,total=total,rate=100*n/total if total else None,
                              ground_ambiguous=ambiguous,
                              leader_basis_missing=bool(matches and matches[0].get('leader_basis_missing')),
                              warning=total is not None and n>total),selection.participation_policies.get((wave,dimension,unit))))
        options=display_options(request.args)
        profile,print_mode=options['profile'],options['print_mode']
        grouped={}
        hidden=0
        for r in rows:
            if r['type']=='text':
                continue
            if r['n']<minimum:
                hidden+=1
                continue
            grouped.setdefault(r['canonical'],[]).append(r)
        for group in grouped.values():
            group.sort(key=lambda row:available.index(row['wave']))
        child_rates=[]
        child_results=[]
        leadership=None
        leadership_rate=None
        leadership_total=0
        leadership_basis_complete=True
        # A path may omit hierarchy levels. Bucket by the child's own dimension,
        # then apply the complete path to distinguish identical names in different branches.
        child_buckets={(child['dimension'],child['unit']):[] for child in child_nodes}
        child_dimensions={dim for dim,_ in child_buckets}
        for r in (selected_records if child_buckets else ()):
            if not include_children and r['wave']!=reference_wave:
                continue
            dims=dimensions[(r['wave'],r['feedback'])]
            for dim in child_dimensions:
                bucket=child_buckets.get((dim,dims.get(dim)))
                if bucket is not None:
                    bucket.append(r)
        for child in child_nodes:
            cr,cp=scoped_results(child_buckets[(child['dimension'],child['unit'])],path=child['path'])
            mark_complete_population(cr,cp,grounds,child)
            n=cp.get(reference_wave,0)
            visible=n>=minimum
            if visible and include_children:
                child_results.append((child,[r for r in cr if r['type']!='text']))
            child_ground=next((g for g in grounds if g['wave']==reference_wave and g['dimension']==child['dimension'] and g['unit']==child['unit']),{})
            unique_unit=ground_path_matches(reference_wave,child)
            if unique_unit and child_ground.get('inclusive_total')==0:
                continue
            leaders=child_ground.get('leaders')
            if (not unique_unit or leaders is None or leaders<0
                    or leaders>child_ground.get('inclusive_total',-1)):
                leadership_basis_complete=False
            else:
                leadership_total+=leaders
            total=child_ground.get('total') if unique_unit else None
            child_rates.append(apply_participation_policy(dict(unit=child['unit'],n=n if visible else None,total=total,
                                    ground_ambiguous=not unique_unit,
                                    rate=100*n/total if visible and total else None,
                                    leader_basis_missing=child_ground.get('leader_basis_missing',False)),
                                    selection.participation_policies.get((reference_wave,child['dimension'],child['unit'])),visible=visible))
        if child_nodes:
            from report_groups import leadership_team
            from organisation import EMBEDDED_LEADERS, embedded_leader_count
            parent_path=tuple(child_scope['path']) if child_scope else ()
            if EMBEDDED_LEADERS.get(parent_path) in {tuple(child['path']) for child in child_nodes}:
                overlap=embedded_leader_count(parent_path,{(g['dimension'],g['unit']):g['leaders']
                    for g in grounds if g['wave']==reference_wave})
                if overlap is None:
                    leadership_basis_complete=False
                else:
                    leadership_total-=overlap
            team,team_rows,_,team_n=leadership_team(
                sources,child_nodes,reference_wave,child_scope['path'] if child_scope else (),dimensions)
            team_total=leadership_total if leadership_basis_complete else None
            team_visible=team_n>=minimum
            if team_n or team_total:
                leadership_rate=dict(unit=team['unit'],n=team_n if team_visible else None,total=team_total,
                                     rate=100*team_n/team_total if team_visible and team_total else None,
                                     rate_mode='',rate_note='',leader_basis_missing=not leadership_basis_complete,
                                     warning=team_visible and team_total is not None and team_n>team_total)
                child_rates.append(leadership_rate)
            if team_visible and include_children:
                mark_complete_population(team_rows,{reference_wave:team_n},
                                         [dict(wave=reference_wave,dimension='',unit='',total=team_total)])
                leadership=True
                # Rebuild membership from each wave's children, including former teams.
                for wave in selected:
                    if wave == reference_wave:
                        continue
                    historical = [n for n in selection.wave_nodes[wave] if n['parent']==child_parent]
                    if historical:
                        _, past, _, participants = leadership_team(
                            sources, historical, wave, parent_path, dimensions)
                        if participants >= minimum:
                            team_rows.extend(past)
                child_results.append((team,[r for r in team_rows if r['type']!='text']))
        if child_scope and not virtual:
            direct=selection.virtual_by_wave.get(reference_wave,{}).get(child_scope['id']+'-direct')
            if direct:
                n=len(direct['members'])
                child_rates.append(dict(unit=direct['unit'],n=n if n>=minimum else None,
                    total=direct['invited'] if not direct['inconsistent'] else None,
                    rate=direct['rate'],warning=direct['inconsistent'],rate_mode='',rate_note=''))
                if direct['reportable'] and include_children:
                    groups_by_wave = {w:g for w in selected
                                      if (g:=selection.virtual_by_wave[w].get(direct['id'])) and g['reportable']}
                    members = set().union(*(g['members'] for g in groups_by_wave.values()))
                    dr,dp=direct_results(dict(members=members,path=direct['path']),selected_records)
                    for row in dr:
                        row['complete_population']=row['type']=='scale' and row['n']==groups_by_wave[row['wave']]['invited']
                        if row['complete_population']:
                            row['mean_ci95']=row['top2_ci95']=None
                    child_results.append((dict(direct,group_kind='direct'),[r for r in dr if r['type']!='text']))
        rates,child_rates=protect_participation(rates,child_rates,minimum)
        if leadership_rate:
            leadership_rate=next((r for r in child_rates if r['unit']=='Führungsteam'),None)
        parent=next((x for x in nodes if node and x['id']==node['parent']),None)
        comparisons=[]
        total_path=single_root['path'] if single_root else []
        candidates=[]
        if parent:
            # A direct child of the office has only one distinct reference.
            kind='total' if single_root and parent['id']==single_root['id'] else 'parent'
            candidates.append((kind,parent['unit'],parent['path']))
        if node and node['path']!=total_path and not any(path==total_path for _,_,path in candidates):
            candidates.append(('total',(single_root['unit'] if single_root else 'Alle Organisationseinheiten'),total_path))
        for kind,label,path in candidates:
            key=tuple(path)
            if key not in selection.comparison_rows:
                comp,comp_participation=scoped_results(selected_records,path=path)
                comp_node=next((n for n in nodes if n['path']==path and not n.get('virtual')),None)
                mark_complete_population(comp,comp_participation,grounds,comp_node)
                selection.comparison_rows[key]=[r for r in comp if r['n']>=minimum and r['type']!='text']
            comparisons.append(dict(kind=kind,label=label,rows=selection.comparison_rows[key]))
        display_unit=report_unit_name(node) if virtual else (unit or (single_root['unit'] if single_root else 'Alle Organisationseinheiten'))
        scope=node_id or (dimension+'|'+unit if dimension else '')
        root_scope=bool(single_root and ((not node and not dimension) or (node and node['id']==single_root['id'])))
        if root_scope:scope=single_root['id']
        with (nullcontext(connection) if connection is not None else closing(db())) as c:
            notes=editorial_values(c,pid,scope,reference_wave,root_scope)
        note_themes=list(dict.fromkeys(['Erkenntnisse auf einen Blick']+
            [group[0]['theme'] or 'Weitere Fragen' for group in grouped.values()]+['Nächste Schritte']))
        afa=any(r['raw'].get('Survey ID')=='2330' for r in records)
        return dict(p=p,grouped=grouped,rates=rates,minimum=minimum,hidden=hidden,
                    dimension=dimension,unit=unit,selected=selected,available=available,focus_wave=focus_wave,
                    nodes=nodes,node=node,node_id=node_id,display_unit=display_unit,single_root=single_root,child_rates=child_rates,child_results=child_results,
                    include_children=include_children,leadership=leadership,leadership_rate=leadership_rate,
                    batch_nodes=[n for n in nodes if in_report_branch(node,n)],
                    comparisons=comparisons,reference_wave=reference_wave,notes=notes,scope=scope,root_scope=root_scope,
                    afa=afa,
                    profile=profile,print_mode=print_mode,explicit_profile='profile' in request.args,
                    note_themes=note_themes)

    @app.route('/p/<int:pid>/report')
    def report(pid, selection=None, connection=None):
        if request.args.get('preparing')=='1':
            args=request.args.to_dict(flat=False)
            args.pop('preparing')
            destination=url_for('report',pid=pid)+'?'+urlencode(args,doseq=True)
            return render_template('preparing.html',destination=destination)
        if connection is None:
            with closing(db()) as c, c:
                c.execute('BEGIN')
                return report(pid,prepare_report_selection(pid,c),c)
        ctx=report_data(pid,selection=selection,connection=connection)
        cards=[]
        identical={r[0] for r in connection.execute('''SELECT canonical FROM questions
            WHERE project=? GROUP BY canonical HAVING COUNT(*)>1 AND MIN(same_wording)=1''',(pid,))}
        for canonical,rows in ctx['grouped'].items():
            children=[]
            for child,cr in ctx['child_results']:
                eligible=[r for r in cr if r['canonical']==canonical and r['n']>=ctx['minimum']]
                current=next((r for r in eligible if r['wave']==ctx['reference_wave']),None)
                if current is None:
                    continue
                item=dict(unit=child['unit'],group_kind=child.get('group_kind','oe'),**quantitative_row(current))
                if current['type']=='scale':
                    item['history']=[dict(wave=r['wave'],top2=r['top2'],wording=r['wording'])
                                     for r in eligible if r['wave']!=current['wave'] and
                                     all(r[k]==current[k] for k in ('type','minimum','maximum','top_from'))]
                children.append(item)
            comparisons=[dict(kind=comp['kind'],label=comp['label'],rows=[quantitative_row(r) for r in comp['rows'] if r['canonical']==canonical]) for comp in ctx['comparisons']]
            cards.append(dict(canonical=canonical,same_wording=canonical in identical,label=rows[-1]['label'],wording=rows[-1]['wording'],theme=rows[-1]['theme'] or 'Weitere Fragen',rows=[quantitative_row(r) for r in rows],children=children,comparisons=comparisons))
        from freetext_output import ReportRead, for_report
        wave=ctx['reference_wave']
        scope_id=freetext_unit(ctx['node'],ctx['dimension'],ctx['unit'],wave,
                               selection.dimensions,selection.wave_nodes.get(wave,[]))
        freitext=None
        if scope_id:
            if selection.freetext_read is None:
                selection.freetext_read=ReportRead(connection,pid,wave,DEFAULT_MISSING)
            scale_cards={card['canonical']:f'q{i+1}' for i,card in enumerate(cards)
                         if any(r['wave']==wave for r in card['rows'])}
            freitext=for_report(connection,pid,wave,scope_id,DEFAULT_MISSING,
                                read=selection.freetext_read,scale_cards=scale_cards)
        themes={}
        for index,card in enumerate(cards):
            themes.setdefault(card['theme'],[]).append(dict(card,index=index))
        from report_themes import AFA_THEMES
        from report_v5_data import participation_data
        theme_order={name:i for i,name in enumerate(AFA_THEMES)}
        themes=dict(sorted(themes.items(),key=lambda item:(theme_order.get(item[0],len(theme_order)),item[0])))
        payload=dict(include_children=ctx['include_children'],project=ctx['p']['name'],unit=ctx['display_unit'],
                     focus_wave=ctx['focus_wave'],cards=cards,
                     groups=[dict(name=theme,scale=[c['index'] for c in group if c['rows'][0]['type']=='scale'],
                                  mc=[c['index'] for c in group if c['rows'][0]['type']!='scale'])
                             for theme,group in themes.items()],
                     selected=ctx['selected'],reference_wave=ctx['reference_wave'],
                     filename=selection.filename(ctx['display_unit']),
                     participation=participation_data(ctx),freitext=freitext if freitext and freitext.get('faelle') else None)
        html=render_template('report.html',title=ctx['p']['name']+' · '+ctx['display_unit'],
                             report_icon=report_icon,payload=payload,
                             prototype_css=(ROOT/'static/report-prototype.css').read_text(encoding='utf-8'),
                             prototype_logic=(ROOT/'static/report-original-v5.js').read_text(encoding='utf-8'))
        return send_file(io.BytesIO(html.encode()),mimetype='text/html',as_attachment=bool(request.args.get('download')),
                         download_name=selection.filename(ctx['display_unit']))

    @app.post('/p/<int:pid>/reports.zip')
    def report_package(pid, connection=None):
        import zipfile
        if connection is None:
            with closing(db()) as c, c:
                c.execute('BEGIN')
                return report_package(pid,c)
        selection=prepare_report_selection(pid,connection)
        scope,_,_=report_scope(selection.nodes,request.args)
        selected=list(dict.fromkeys(request.form.getlist('report_oe')))
        path=scope['path'] if scope else []
        allowed={n['id']:n for n in selection.nodes if in_report_branch(scope,n)}
        if not selected or len(selected)>50 or any(node not in allowed for node in selected):
            raise ValueError('Bitte eine bis höchstens 50 OEs aus dem gewählten Organisationszweig auswählen.')
        params=request.args.to_dict(flat=False)
        for key in ('download','zip','oe','dimension','unit'):params.pop(key,None)
        params['download']=['1']
        base_url=request.url_root
        stream=io.BytesIO()
        names={node_id:selection.filename(report_unit_name(allowed[node_id])) for node_id in selected}
        counts=Counter(name.casefold() for name in names.values())
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as archive:
            for i,node_id in enumerate(selected,1):
                params['oe']=[node_id]
                with app.test_request_context('/p/'+str(pid)+'/report?'+urlencode(params,doseq=True),base_url=base_url):
                    response=report(pid,selection,connection)
                    response.direct_passthrough=False
                    html=response.get_data()
                    response.close()
                name=names[node_id]
                # Distinct folders retain the individual filenames even on Windows.
                archive.writestr(f'{i:02d}/{name}' if counts[name.casefold()]>1 else name,html)
        stream.seek(0)
        return send_file(stream,mimetype='application/zip',as_attachment=True,download_name=f'Berichtspaket_{pid}.zip')

    @app.post('/p/<int:pid>/report/themes')
    def report_themes(pid):
        from report_themes import AFA_THEMES
        ctx=report_data(pid)
        if not ctx['afa']:
            raise ValueError('Dieser Themenvorschlag gilt für Puls AFA.')
        with db() as c:
            for theme,labels in AFA_THEMES.items():
                for label in labels:
                    # Alle Quellfragen einer gemeinsamen Frage erhalten dieselbe Zuordnung.
                    c.execute("UPDATE questions SET theme=? WHERE project=? AND theme='' AND canonical IN (SELECT canonical FROM questions WHERE project=? AND label=?)",
                              (theme,pid,pid,label))
        flash('AFA-Themenvorschlag übernommen. Eigene Themen bleiben erhalten; Anpassungen sind unter «Fragen» möglich.')
        return redirect(url_for('view_results',pid=pid)+'?'+request.query_string.decode())

    @app.route('/p/<int:pid>/charts.zip')
    def charts(pid):
        # Alte Links führen zur V5-Berichtsvorschau ohne PNG-Export.
        return redirect(url_for('report',pid=pid)+'?'+request.query_string.decode())

    from freetext_routes import register as register_freetext
    register_freetext(app,db,project,DEFAULT_MISSING)
    from freetext_bu_routes import register as register_bottom_up
    register_bottom_up(app,db,project,DEFAULT_MISSING)
    from report_cockpit import register as register_cockpit
    register_cockpit(app,db,project,report_outline,report_scope,report_data)

    return app


if __name__=='__main__':
    import argparse
    import threading
    import webbrowser
    from waitress import serve
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=5051)
    parser.add_argument('--open-browser',action='store_true')
    args=parser.parse_args()
    app=create_app()
    url=f'http://127.0.0.1:{args.port}'
    print(f'Befragungsstudio läuft auf {url}. Fenster geöffnet lassen. Strg+C beendet die App.',flush=True)
    if args.open_browser:
        threading.Timer(1,lambda:webbrowser.open(url)).start()
    serve(app,host='127.0.0.1',port=args.port,threads=4)
