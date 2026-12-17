"""Gemeinsame Fachregeln für das Studio und das eigenständig ausführbare Prüfprogramm."""
from collections import defaultdict
from pathlib import Path
import json
import re
from zipfile import ZipFile, ZIP_DEFLATED

THRESHOLD = 17
VERSION = 4
KINDS = ('Rückmeldung', 'Wunsch', 'Vorschlag')


def check(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, names, where):
    check(type(value) is dict and set(value) == set(names.split()),
          f'{where} benötigt genau diese Felder: {names}.')


def string(value, where, optional=False):
    check(type(value) is str and len(value) <= 8000 and (optional or value.strip()),
          f'{where}: Text fehlt oder ist zu lang.')


def unique(items, where, minimum=0):
    check(type(items) is list and len(items) >= minimum and
          all(type(x) is str and x for x in items) and len(set(items)) == len(items),
          f'{where}: fehlende, ungültige oder doppelte Kennungen.')


def validate_statements(data, manifest):
    fields(data, 'version auftrag themen aussagen ausgelassen sensible_quellen zusammenfassungen',
           'Analyse')
    check(type(data['version']) is int and data['version'] == VERSION and
          data['auftrag'] == manifest['auftrag'], 'Formatversion oder Auftrag passt nicht.')
    sources = manifest['quellen']
    targets = set(manifest['fragen'])
    for name in ('themen', 'aussagen', 'ausgelassen', 'sensible_quellen'):
        check(type(data[name]) is dict, name + ' muss ein Objekt sein.')
    for item in ('themen', 'aussagen'):
        for key in data[item]:
            check(re.fullmatch('[A-Za-z0-9_-]{1,64}', key), f'Ungültige Kennung in {item}: {key}')
    for key, topic in data['themen'].items():
        fields(topic, 'titel ziel', key)
        string(topic['titel'], key)
        string(topic['ziel'], key, True)
        check(key not in targets, f'{key}: Thema kollidiert mit einer Frage.')
        if not topic['ziel']:
            targets.add(key)
    for key, topic in data['themen'].items():
        if topic['ziel']:
            check(topic['ziel'] in targets, f'{key}: Unterthema ohne gültiges Ziel.')
    for name in ('ausgelassen', 'sensible_quellen'):
        for ref, reason in data[name].items():
            check(ref in sources, f'{name}: unbekannte Quelle {ref}.')
            string(reason, ref)
    used = set()
    questions = defaultdict(set)
    for key, item in data['aussagen'].items():
        fields(item, 'text art ziel unterthema fuehrung quellen pruefung grund', key)
        for field in ('text','ziel','art','unterthema','fuehrung','pruefung','grund'):
            string(item[field], f'{key} · {field}', field not in ('text','ziel','art'))
        check(item['art'] in KINDS, f'{key}: unbekannte Aussageart.')
        check(item['pruefung'] in ('', 'empfohlen', 'erforderlich', 'sensibel') and
              bool(item['pruefung']) == bool(item['grund'].strip()), f'{key}: Prüfgrund kontrollieren.')
        target = item['ziel']
        check(target in targets, f'{key}: unbekanntes Ziel {target}.')
        sub = item['unterthema']
        if sub:
            check(data['themen'].get(sub, {}).get('ziel') == target, f'{key}: falsches Unterthema {sub}.')
        unique(item['quellen'], key, 1)
        for ref in item['quellen']:
            check(ref in sources, f'{key}: unbekannte Quelle {ref}.')
            check(ref not in data['ausgelassen'], f'{key}: ausgelassene Quelle {ref}.')
            questions[target].add(sources[ref]['frage'])
            used.add(ref)
    missing = set(sources) - used - data['ausgelassen'].keys()
    check(not missing, 'Nicht bearbeitete Quellen: ' + ', '.join(sorted(missing)[:10]))
    for target in targets - manifest['fragen'].keys():
        check(len(questions[target]) >= 2, f'{target}: eigenes Thema braucht mehrere Ursprungsfragen.')


def project(data, sources, hidden=()):
    """Private Belegmengen je Fall. Zuerst Quellen filtern, dann Personen zählen."""
    cases = {}
    blocked = data['sensible_quellen']
    for key, statement in data['aussagen'].items():
        if key in hidden or statement['pruefung'] in ('sensibel', 'erforderlich'):
            continue
        for ref in statement['quellen']:
            if ref in blocked:
                continue
            source = sources[ref]
            for scope in source['berichte']:
                case = cases.setdefault((scope, statement['ziel']), {})
                case.setdefault(key, set()).add(ref)
    return cases


def people(refs, sources):
    return {sources[r]['person'] for r in refs}


def counts(cases, sources):
    rows = {}
    for (scope, target), case in sorted(cases.items()):
        rows[scope + '/' + target] = dict(
            personen=len(people(set().union(*case.values()), sources)),
            aussagen={key: len(people(refs, sources)) for key, refs in sorted(case.items())})
    return rows


def check_summary(name, summary, ids):
    fields(summary, 'gedanken beispiele', name)
    examples = summary['beispiele']
    unique(examples, name, 3)
    check(len(examples) <= 5, f'{name}: höchstens fünf Beispiele.')
    check(type(summary['gedanken']) is list and summary['gedanken'], f'{name}: Gedanken fehlen.')
    for ref in examples:
        check(ref in ids, f'{name}: unzulässiges Beispiel {ref}.')
    for i, thought in enumerate(summary['gedanken'], 1):
        where = f'{name}, Gedanke {i}'
        fields(thought, 'text aussagen', where)
        string(thought['text'], where)
        unique(thought['aussagen'], where, 1)
        for ref in thought['aussagen']:
            check(ref in ids, f'{where}: unzulässige Aussage {ref}.')


def verify(data, manifest, complete=True):
    validate_statements(data, manifest)
    cases = project(data, manifest['quellen'])
    totals = counts(cases, manifest['quellen'])
    required = {name for name, row in totals.items() if len(row['aussagen']) >= THRESHOLD}
    summaries = data['zusammenfassungen']
    check(type(summaries) is dict, 'Zusammenfassungen müssen ein Objekt sein.')
    for name, summary in summaries.items():
        check(name in required, f'{name}: unzulässige Zusammenfassung.')
        check_summary(name, summary, totals[name]['aussagen'])
    pending = sorted(required - summaries.keys())
    if complete and pending:
        raise ValueError(f'{len(pending)} Zusammenfassungen fehlen, zuerst {pending[0]}.')
    return totals, pending


def read_json(raw):
    def obj(pairs):
        result = dict(pairs)
        check(len(result) == len(pairs), 'Doppelter JSON-Schlüssel.')
        return result
    try:
        value = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=obj)
        encode(value)
        return value
    except (RecursionError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('Ungültige UTF-8-JSON-Datei.') from exc


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2).encode()


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('aktion', choices=['faelle','zwischenstand','abschliessen'])
    parser.add_argument('--weiter')
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    if args.aktion == 'zwischenstand':
        check(args.weiter and args.weiter.strip(), 'Nächste Aufgabe mit --weiter angeben.')
        with ZipFile(folder / 'Zwischenstand.zip', 'w', ZIP_DEFLATED) as archive:
            for pattern in ('*.json','*.md','pruefen.py','pakete/*.json','arbeit/*.json','faelle/*.json'):
                for path in folder.glob(pattern):
                    if path.is_file() and not path.is_symlink():
                        archive.write(path, path.relative_to(folder))
            archive.writestr('WEITER.txt', args.weiter)
        return
    data = read_json((folder / 'analyse.json').read_bytes())
    manifest = read_json((folder / 'auftrag.json').read_bytes())
    totals, pending = verify(data, manifest, args.aktion == 'abschliessen')
    if args.aktion == 'faelle':
        directory = folder / 'faelle'
        directory.mkdir(exist_ok=True)
        (directory / 'offen.json').write_bytes(encode(pending))
        for i, name in enumerate(pending, 1):
            items = totals[name]['aussagen']
            rows = {k: dict(text=data['aussagen'][k]['text'], art=data['aussagen'][k]['art'],
                            personen=n) for k,n in items.items()}
            target = name.split('/')[1]
            title = manifest['fragen'].get(target) or data['themen'][target]['titel']
            (directory / f'Fall_{i:04}.json').write_bytes(encode(dict(fall=name, ziel=title, aussagen=rows)))
        print(len(pending), 'offene Zusammenfassungen')
    else:
        with ZipFile(folder / 'Ergebnis.zip', 'w', ZIP_DEFLATED) as archive:
            archive.writestr('analyse.json', encode(data))
            archive.writestr('zahlen.json', encode(totals))
        print('Ergebnis.zip erstellt.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
