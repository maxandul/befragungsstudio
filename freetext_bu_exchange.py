"""Format-5 export/import; raw mappings never enter the exchange ZIP."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
import json
from zipfile import ZipFile, ZIP_DEFLATED

import freetext_bottom_up as rules
from freetext_exchange import token
from text_analysis import redact


def prepare(bundle):
    # One pseudonymous ID per actual node, independent of path/name equality.
    nodes = {k:token() for k in bundle['tree']}
    scopes = {k:nodes[k] for k in bundle['reports']}
    questions, persons, local, sources = {}, {}, {}, {}
    for row in bundle['sources']:
        if not row['allowed']:
            continue
        ref = token()
        q = questions.setdefault(row['canonical'],token())
        person = persons.setdefault(row['key'][1],token())
        sources[ref] = dict(person=person,frage=q,
                            berichte={scopes[k]:v for k,v in row['allowed'].items()})
        local[ref] = dict(key=row['key'],parent=row['parent'],text=redact(row['text']),
                          wording=redact(row['wording']),origins=row['allowed'])
    rules.check(local,'Keine zulässigen Antworten für diesen Auftrag.')
    manifest = dict(version=rules.VERSION,auftrag=token(),fragen={},bewertung=2,min_personen=2,
                    quellen=sources,baum={nodes[k]:dict(v,parent=nodes[v['parent']] if v['parent'] else '')
                                         for k,v in bundle['tree'].items()})
    return dict(manifest=manifest,sources=local,questions=questions,scopes=scopes,
                reports=bundle['reports'],tree=bundle['tree'],basis=bundle['bottom_up_scope_hash'])


def freeze(snapshot):
    manifest = snapshot['manifest']
    if 'fingerprint' not in manifest:
        # The hash binds export wording and original answer text, not only
        # pseudonymous assignments. The digest itself reveals no plaintext.
        for ref,row in snapshot['sources'].items():
            manifest['fragen'][manifest['quellen'][ref]['frage']] = row['wording']
        manifest['basis'] = rules.digest([snapshot['sources'],snapshot['basis']])
        manifest['fingerprint'] = rules.digest(manifest)
    return manifest


def export(snapshot, coding=None, *, label=None):
    manifest = freeze(snapshot)
    data = rules.blank(manifest)
    if coding is not None:
        for key in ('aussagen','ausgelassen','sensible_quellen','codierung_hash'):
            data[key] = coding[key]
        rules.Graph(manifest,data)
    stream = BytesIO()
    folder = Path(__file__).parent
    with ZipFile(stream,'w',ZIP_DEFLATED) as archive:
        for path,name in [('freetext_bottom_up.py','pruefen.py'),
                          ('FREITEXT_BOTTOM_UP_AUFTRAG.md','ANLEITUNG.md'),
                          ('FREITEXT_BOTTOM_UP_SPRACHE.md','SPRACHREGELN.md'),
                          ('FREITEXT_BOTTOM_UP_FACHKONZEPT.md','FACHKONZEPT.md'),
                          ('freetext_bu_schema.json','schema.json'),
                          ('freetext_bu_example.json','beispiel.json')]:
            archive.write(folder/path,name)
        if label:
            archive.writestr('bezeichnung.txt',label)
        start = rules.start_text('neu' if coding is None else 'synthese')
        if snapshot.get('extension'):
            start = ('Ergänzungsauftrag für bislang fehlende Fragen. Bearbeite nur die Quellen '
                     'in diesem ZIP. Verwende für neue Aussagen und Zusammenfassungen eindeutige '
                     'IDs mit dem Präfix NEU. Die App ergänzt die bisherige Analyse beim Import.\n\n' + start)
        archive.writestr('START.md',start)
        archive.writestr('auftrag.json',rules.encode(manifest))
        archive.writestr('analyse.json',rules.encode(data))
        grouped = defaultdict(list)
        for ref,row in snapshot['sources'].items():
            grouped[manifest['quellen'][ref]['frage']].append((ref,row))
        i = 0
        for q,rows in grouped.items():
            for start in range(0,len(rows),25):
                i += 1
                archive.writestr(f'pakete/Teil_{i:03}.json',rules.encode(dict(frage=q,antworten={
                    ref:dict(text=row['text'],frage=row['wording']) for ref,row in rows[start:start+25]})))
    return stream.getvalue()


def import_version(c, job, bundle, payload):
    """Atomic checked import. No automatic activation."""
    from freetext_exchange import unpack
    rules.check(c.in_transaction,'Import benötigt eine Transaktion.')
    rules.check(job['format'] == rules.VERSION and bundle and
                job['content_hash'] == bundle['content_hash'] and
                job['scope_hash'] == bundle['bottom_up_scope_hash'],'Auftragsgrundlage verändert.')
    snapshot = json.loads(job['snapshot'])
    manifest = snapshot['manifest']
    data, totals = unpack(payload)
    supplement_base = None
    try:
        if 'supplement' in snapshot and isinstance(data, dict) and data.get('fingerprint') != manifest['fingerprint']:
            from freetext_bu_supplement import merge
            data, supplement_base = merge(c, job, snapshot, data, totals)
        computed = rules.verify(data,manifest)
    except (KeyError,TypeError,RecursionError) as error:
        raise ValueError("Ungültige Struktur des Format-5-Ergebnisses.") from error
    if not supplement_base:
        rules.check(rules.encode(computed) == rules.encode(totals),'Berechnete Fallzahlen stimmen nicht.')
    fingerprint = rules.digest(data)
    existing = c.execute('SELECT id FROM ft_versions WHERE job=? AND digest=?',(job['id'],fingerprint)).fetchone()
    if existing:
        return existing[0],False
    vid = token()
    c.execute("INSERT INTO ft_versions(id,job,digest,original,state) VALUES(?,?,?,?,'review')",
              (vid,job['id'],fingerprint,json.dumps(data,ensure_ascii=False)))
    if supplement_base:
        # The isolated extension cannot replace any existing item or view.
        c.execute("""INSERT INTO ft_bu_edits(version,object_type,object_id,body,hidden,protected,reviewed)
                     SELECT ?,object_type,object_id,body,hidden,protected,reviewed
                     FROM ft_bu_edits WHERE version=?""", (vid, supplement_base))
        c.execute("""INSERT INTO ft_bu_ratings(version,object_id,body_hash,rating)
                     SELECT ?,object_id,body_hash,rating FROM ft_bu_ratings WHERE version=?""",
                  (vid, supplement_base))
        return vid, True
    # An explicitly repeated synthesis with the identical frozen coding must
    # not undo editorial changes or protection decisions on the source layer.
    prior=c.execute('SELECT id,original FROM ft_versions WHERE job=? AND id<>? ORDER BY rowid DESC',(job['id'],vid)).fetchall()
    for previous in prior:
        old=json.loads(previous['original'])
        if old.get('codierung_hash')==data['codierung_hash']:
            c.execute('''INSERT INTO ft_bu_edits(version,object_type,object_id,body,hidden,protected,reviewed)
                         SELECT ?,object_type,object_id,body,hidden,protected,reviewed FROM ft_bu_edits
                         WHERE version=? AND object_type IN ('statement','source')''',(vid,previous['id']))
            # Carry supplementary labels only for unchanged items. A changed
            # editorial body also invalidates them when the review is read.
            ratings=c.execute('SELECT object_id,body_hash,rating FROM ft_bu_ratings WHERE version=?',
                              (previous['id'],)).fetchall()
            c.executemany('INSERT INTO ft_bu_ratings(version,object_id,body_hash,rating) VALUES(?,?,?,?)',
                          [(vid,sid,key,value) for sid,key,value in ratings
                           if sid in data['aussagen'] or (sid in data['synthesen'] and
                              data['synthesen'][sid]==old['synthesen'].get(sid))])
            # Retain a synthesis correction only if the exact graph node and
            # (for report visibility) the exact case usage survive unchanged.
            for edit in c.execute("SELECT * FROM ft_bu_edits WHERE version=? AND object_type='synthesis'",(previous['id'],)).fetchall():
                key=edit['object_id']
                sid=key.rsplit('/',1)[-1]
                same=old.get('synthesen',{}).get(sid)==data['synthesen'].get(sid) and sid in data['synthesen']
                if '/' in key:
                    case=key.rsplit('/',1)[0]
                    same=same and sid in data['final'].get(case,[])
                if same:
                    c.execute('INSERT INTO ft_bu_edits VALUES(?,?,?,?,?,?,?)',
                              (vid,'synthesis',key,edit['body'],edit['hidden'],edit['protected'],edit['reviewed']))
            break
    return vid,True
