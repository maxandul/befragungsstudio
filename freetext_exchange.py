"""Version 4. Only explicit, pseudonymous fields enter the offline archive."""
import io
import json
from pathlib import Path
import secrets
import zipfile
import zlib

import freetext_rules as rules
from text_analysis import digest, redact
from wave_analysis import batches


def token():
    return secrets.token_hex(12)


def prepare(bundle):
    scopes = {scope: token() for scope in bundle['reports']}
    questions, persons, sources, local = {}, {}, {}, {}
    for r in bundle['sources']:
        if not r['allowed']:
            continue
        ref = token()
        person = persons.setdefault(r['key'][1], token())
        question = questions.setdefault(r['canonical'], token())
        sources[ref] = dict(person=person, frage=question,
                            berichte=sorted(scopes[s] for s in r['allowed']))
        local[ref] = dict(key=r['key'], parent=r['parent'], text=redact(r['text']),
                          wording=redact(r['wording']), origins=r['allowed'])
    if not local:
        raise ValueError('Keine zulässigen Antworten für diesen Auftrag.')
    return dict(sources=local, questions=questions, scopes=scopes, reports=bundle['reports'],
                manifest=dict(version=rules.VERSION, auftrag=token(), quellen=sources,
                              fragen={v:'' for v in questions.values()}))


def export(snapshot, size='standard'):
    manifest = snapshot['manifest']
    inputs = []
    for ref, source in snapshot['sources'].items():
        q = manifest['quellen'][ref]['frage']
        manifest['fragen'][q] = source['wording']
        inputs.append(dict(id=ref, canonical=q, export_text=source['text']))
    data = dict(version=rules.VERSION, auftrag=manifest['auftrag'], themen={}, aussagen={},
                ausgelassen={}, sensible_quellen={}, zusammenfassungen={})
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('auftrag.json', rules.encode(manifest))
        archive.writestr('analyse.json', rules.encode(data))
        archive.write(Path(__file__).with_name('freetext_rules.py'), 'pruefen.py')
        archive.write(Path(__file__).with_name('FREITEXT_AUFTRAG.md'), 'ANLEITUNG.md')
        archive.write(Path(__file__).with_name('FREITEXT_SPRACHE.md'), 'SPRACHREGELN.md')
        for index, (question, items) in enumerate(batches(inputs, size), 1):
            records = {i['id']: dict(text=i['export_text'],
                                     frage=snapshot['sources'][i['id']]['wording']) for i in items}
            archive.writestr(f'pakete/Teil_{index:03}.json',
                             rules.encode(dict(ziel=question, antworten=records)))
    return stream.getvalue()


def unpack(payload):
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            if sorted(archive.namelist()) != ['analyse.json', 'zahlen.json']:
                raise ValueError('Nur das vollständige Ergebnis-ZIP mit analyse.json und zahlen.json hochladen.')
            if sum(i.file_size for i in archive.infolist()) > 50 * 1024**2:
                raise ValueError('Entpackte Rückgabe überschreitet 50 MB.')
            if any(i.compress_type not in (0, 8) or i.flag_bits & 1 for i in archive.infolist()):
                raise ValueError('Ungültige ZIP-Kompression oder Verschlüsselung.')
            return rules.read_json(archive.read('analyse.json')), rules.read_json(archive.read('zahlen.json'))
    except (zipfile.BadZipFile, EOFError, RuntimeError, zlib.error, NotImplementedError) as exc:
        raise ValueError('Ergebnis-ZIP ist beschädigt oder nicht lesbar.') from exc


def import_version(c, job, bundle, payload):
    """Caller holds BEGIN IMMEDIATE from reloading the wave to commit."""
    if not c.in_transaction:
        raise RuntimeError('Import benötigt eine Transaktion.')
    if not bundle or any(job[k] != bundle[k] for k in ('content_hash','scope_hash')):
        raise ValueError('Antworten oder zulässige Berichtseinheiten haben sich geändert. Auftrag erneuern.')
    snapshot = json.loads(job['snapshot'])
    manifest = snapshot['manifest']
    data, totals = unpack(payload)
    computed, _ = rules.verify(data, manifest)
    if rules.encode(computed) != rules.encode(totals):
        raise ValueError('Fallzahlen oder Aussagegewichte stimmen nicht mit der lokalen Berechnung überein.')
    fingerprint = digest(data)
    prior = c.execute('SELECT id FROM ft_versions WHERE job=? AND digest=?',
                      (job['id'], fingerprint)).fetchone()
    if prior:
        return prior[0], False
    version = token()
    c.execute("INSERT INTO ft_versions(id,job,digest,original,state) VALUES(?,?,?,?,'review')",
              (version, job['id'], fingerprint, json.dumps(data, ensure_ascii=False)))
    for key, topic in data['themen'].items():
        c.execute('INSERT INTO ft_topics VALUES(?,?,?,?)', (version,key,topic['titel'],topic['ziel']))
    for key, row in data['aussagen'].items():
        c.execute('''INSERT INTO ft_statements(version,id,body,target,subtopic,leadership,kind,sensitive)
                     VALUES(?,?,?,?,?,?,?,?)''', (version,key,row['text'],row['ziel'],row['unterthema'],
                                                  row['fuehrung'],row['art'],row['pruefung']=='sensibel'))
        c.executemany('INSERT INTO ft_sources VALUES(?,?,?)',
                      [(version,key,ref) for ref in row['quellen']])
        if row['pruefung']:
            c.execute("INSERT INTO ft_reviews VALUES(?,'statement',?,?,?,0)",
                      (version,key,row['grund'],row['pruefung']!='empfohlen'))
    for key, reason in data['sensible_quellen'].items():
        c.execute("INSERT INTO ft_reviews VALUES(?,'source',?,?,1,0)", (version,key,reason))
    cases = rules.project(data, manifest['quellen'])
    for name, summary in data['zusammenfassungen'].items():
        scope, target = name.split('/')
        basis = digest({k:sorted(refs) for k,refs in cases[scope,target].items()})
        c.execute('INSERT INTO ft_summaries VALUES(?,?,?,?,?,?)',
                  (version,scope,target,basis,json.dumps(summary['gedanken']),json.dumps(summary['beispiele'])))
    return version, True
