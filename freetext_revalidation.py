"""Rebind an existing analysis only when its entire offline input is equivalent."""
import json
from datetime import datetime, timezone

from freetext_rules import VERSION
from text_analysis import digest


def equivalent(job, group, snapshot):
    """Allow a changed scope hash, never changed sources, identities or permissions.

    Participants in a reporting unit may change without affecting any text.
    All other report metadata and the complete immutable offline map must match.
    Deliberately fail closed on incomplete or older schemas.
    """
    if (not group or job['format'] != VERSION or
            job['content_hash'] != group['content_hash'] or
            job['scope_hash'] == group['scope_hash'] or not snapshot.get('frozen')):
        return False
    try:
        current = {tuple(r['key']): r for r in group['sources'] if r['allowed']}
        stored = snapshot['sources']
        scopes = snapshot['scopes']
        manifest = snapshot['manifest']
        questions = snapshot['questions']
        reports = snapshot['reports']
        if (len(current) != len(stored) or
                {tuple(r['key']) for r in stored.values()} != set(current) or
                set(scopes) != set(reports) or set(scopes) != set(group['reports']) or
                len(set(scopes.values())) != len(scopes) or
                set(manifest['quellen']) != set(stored) or
                manifest['auftrag'] != job['id'] or manifest['version'] != VERSION or
                set(questions) != {r['canonical'] for r in current.values()} or
                len(set(questions.values())) != len(questions) or
                set(manifest['fragen']) != set(questions.values())):
            return False
        # Canonical serialization normalizes JSON lists vs Python tuples.
        def identity(r):
            return digest({k: v for k, v in r.items() if k != 'participants'})
        if any(identity(reports[k]) != identity(group['reports'][k]) for k in scopes):
            return False
        persons = {}
        for ref, entry in stored.items():
            row = current[tuple(entry['key'])]
            exported = manifest['quellen'][ref]
            if (entry['origins'] != row['allowed'] or entry['parent'] != row['parent'] or
                    exported['frage'] != questions[row['canonical']] or
                    sorted(exported['berichte']) != sorted(scopes[u] for u in row['allowed'])):
                return False
            person = tuple(entry['key'][:2])
            if persons.setdefault(person, exported['person']) != exported['person']:
                return False
        return len(set(persons.values())) == len(persons)
    except (KeyError, TypeError, ValueError):
        return False


def revalidate(c, job, group, snapshot):
    """Caller holds BEGIN IMMEDIATE. Never change imported content or auto-release."""
    if not c.in_transaction or not equivalent(job, group, snapshot):
        raise ValueError('Freitextgrundlage geändert. Bitte einen neuen Gesamtauftrag vorbereiten.')
    versions = c.execute('SELECT id,revision,state FROM ft_versions WHERE job=? ORDER BY rowid DESC',
                         (job['id'],)).fetchall()
    if not versions:
        raise ValueError('Keine importierte Auswertung zum Wiederverwenden vorhanden.')
    active = c.execute('''SELECT a.version FROM ft_active a JOIN ft_versions v ON v.id=a.version
                          WHERE v.job=?''', (job['id'],)).fetchone()
    target = active['version'] if active else versions[0]['id']
    change = dict(previous_scope=job['scope_hash'], current_scope=group['scope_hash'],
                  previous_participants={k:r['participants'] for k,r in snapshot['reports'].items()},
                  current_participants={k:r['participants'] for k,r in group['reports'].items()},
                  at=datetime.now(timezone.utc).isoformat())
    # Preserve the manifest/IDs and all HR corrections. Invalidate old form signatures.
    snapshot['reports'] = group['reports']
    snapshot.setdefault('revalidations', []).append(change)
    c.execute('UPDATE ft_jobs SET scope_hash=?,snapshot=? WHERE id=?',
              (group['scope_hash'], json.dumps(snapshot), job['id']))
    if active:
        c.execute('DELETE FROM ft_active WHERE version=?', (target,))
    for row in versions:
        state = 'review' if row['id']==target or row['state']=='approved' else row['state']
        revision = row['revision']+1
        c.execute('UPDATE ft_versions SET state=?,revision=? WHERE id=?', (state,revision,row['id']))
        c.execute('INSERT INTO ft_changes(version,revision,changes) VALUES(?,?,?)',
                  (row['id'],revision,json.dumps(dict(kind='revalidate',key='',change=change))))
    return target
