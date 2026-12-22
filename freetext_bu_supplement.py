"""Isolated follow-up for entire previously uncoded questions in format 5."""
import json
from freetext_bottom_up import check, coding_hash, digest, encode, verify


def subset(snapshot):
    manifest = snapshot['manifest']
    refs = set(snapshot['supplement']['refs'])
    sources = {k: manifest['quellen'][k] for k in refs}
    questions = {v['frage'] for v in sources.values()}
    check(refs and not any(v['frage'] in questions for k, v in manifest['quellen'].items()
                           if k not in refs), 'Ergänzung benötigt vollständige neue Fragen.')
    part = dict(manifest, bewertung=2, quellen=sources,
                fragen={q: manifest['fragen'][q] for q in questions})
    del part['fingerprint']
    part['fingerprint'] = digest(part)
    return dict(manifest=part, extension=True, sources={k: snapshot['sources'][k] for k in sorted(refs)})


def merge(c, job, snapshot, extra, totals):
    """Verify the partial job separately. Only the server supplies prior content."""
    part = subset(snapshot)['manifest']
    check(encode(verify(extra, part)) == encode(totals), 'Fallzahlen der Ergänzung stimmen nicht.')
    base = snapshot['supplement']['version']
    row = c.execute("""SELECT original FROM ft_versions
                       WHERE job=? AND id=? AND state='approved'""", (job['id'], base)).fetchone()
    check(row, 'Ergänzung gehört zu einer früheren Freigabe.')
    data = json.loads(row['original'])
    for ref in part['quellen']:
        check(ref in data['ausgelassen'], 'Quelle schon bearbeitet.')
        del data['ausgelassen'][ref]
    existing = data['aussagen'].keys() | data['synthesen'].keys()
    check(existing.isdisjoint(extra['aussagen']) and existing.isdisjoint(extra['synthesen']),
          'ID bereits vergeben. Neue IDs mit dem Präfix NEU verwenden.')
    for key in ('aussagen', 'ausgelassen', 'sensible_quellen', 'synthesen', 'abgleich'):
        check(data[key].keys().isdisjoint(extra[key]), 'Konflikt mit der bisherigen Analyse.')
        data[key].update(extra[key])
    for key in ('initial', 'final'):
        for case, view in extra[key].items():
            check(data[key].get(case) == [], 'Frage bereits besetzt.')
            data[key][case] = view
    data['muster'].extend(extra['muster'])
    data['codierung_hash'] = coding_hash(data)
    return data, base
