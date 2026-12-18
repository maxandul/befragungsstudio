"""Only this projection may cross from the HR workspace to a report."""
import json
from collections import defaultdict

from core import MINIMUM
from freetext_review import Review
from freetext_rules import THRESHOLD, VERSION, check
from freetext_scope import build, wave_input
from text_analysis import digest


def bundles(c, pid, wave, missing):
    sources, entries, invitations, issues = wave_input(c, pid, wave, missing)
    return {digest(office): group for office, group in
            build(sources, wave, entries, invitations, issues).items()}


def active_review(c, pid, wave, office, group):
    row = c.execute('''SELECT v.id, j.snapshot FROM ft_active a
                       JOIN ft_versions v ON v.id=a.version AND v.state='approved'
                       JOIN ft_jobs j ON j.id=v.job AND j.project=a.project
                            AND j.wave=a.wave AND j.office=a.office
                       WHERE a.project=? AND a.wave=? AND a.office=? AND j.format=?
                         AND j.content_hash=? AND j.scope_hash=?''',
                    (pid,wave,office,VERSION,group['content_hash'],group['scope_hash'])).fetchone()
    if not row:
        return None
    snapshot = json.loads(row['snapshot'])
    # Check the stored export map against today's original-question eligibility.
    current = {tuple(r['key']):r['allowed'] for r in group['sources'] if r['allowed']}
    if set(snapshot['scopes']) != set(group['reports']) or len(current)!=len(snapshot['sources']):
        return None
    for key, entry in snapshot['sources'].items():
        origins = current.get(tuple(entry['key']))
        if not origins or entry['origins'] != origins:
            return None
        expected = {snapshot['scopes'][unit] for unit in origins}
        if set(snapshot['manifest']['quellen'][key]['berichte']) != expected:
            return None
    return Review(c,row['id'],snapshot)


def _metadata(review, unit, refs):
    # Each label has already passed the whole-cohort rule. Never disclose a
    # breakdown of small contributions across origins or a partial origin list.
    groups = defaultdict(set)
    for ref in refs:
        origin = review.snapshot['sources'][ref]['origins'][unit]
        groups[origin].add(review.sources[ref]['person'])
    people = set().union(*groups.values())
    if len(groups)>1 and any(len(g)<MINIMUM for g in groups.values()):
        return {} if len(people)<MINIMUM else {'personen':len(people)}
    result = {'personen':len(people)}
    if all(groups):
        result['herkunft'] = sorted(groups, key=lambda label:(label.casefold(),label))
    return result


def _statement(review, unit, key, refs):
    row = review.statements[key]
    item = dict(text=row['body'],art=row['kind'],**_metadata(review,unit,refs))
    if row['subtopic']:
        item['unterthema'] = review.topics[row['subtopic']]['label']
    if row['leadership']:
        item['fuehrung'] = row['leadership']
    return item


def _case(review, unit, case, members):
    target = case[1]
    title = review.targets[target]
    result = dict(typ='Thema' if target in review.topics else 'Frage',titel=title)
    if result['typ']=='Frage' and title.startswith('Zugehörige Skalenfrage:\n'):
        parent, separator, question = title.partition('\n\nFreitextfrage:\n')
        if separator:
            result.update(skalenfrage=parent.split('\n',1)[1],titel=question)

    entries = {sid:_statement(review,unit,sid,refs) for sid,refs in members.items()}
    # Sort only by public fields. Local links are numbered AFTER exclusion.
    order = sorted(entries, key=lambda sid:(entries[sid]['text'].casefold(),
                                           json.dumps(entries[sid],sort_keys=True)))
    links = {sid:'A'+str(i) for i,sid in enumerate(order,1)}
    result.update(anzahl=len(entries),ansicht='Liste',
                  aussagen=[dict(id=links[sid],**entries[sid]) for sid in order])
    totals = _metadata(review,unit,set().union(*members.values()))
    if 'personen' in totals and all('personen' in s for s in entries.values()):
        result['personen'] = totals['personen']
    if len(members)>=THRESHOLD:
        summary = review.summaries[case]
        result.update(ansicht='Zusammenfassung',
            gedanken=[dict(text=t['text'],aussagen=[links[s] for s in t['aussagen']])
                      for t in summary['gedanken']],
            beispiele=[links[s] for s in summary['beispiele']])
    return result


def _project(review, unit):
    scope = review.snapshot['scopes'].get(unit)
    if scope not in review.ready:
        return None
    cases = [_case(review,unit,case,members) for case,members in review.cases.items()
             if case[0]==scope and members]
    cases.sort(key=lambda case:(case['typ'],case['titel'].casefold()))
    return dict(einheit=review.reports[scope],faelle=[dict(id='F'+str(i),**case) for i,case in enumerate(cases,1)])


def for_report(c, pid, wave, unit, missing):
    """Read a single local OE id within one consistent SQLite snapshot.

    None means no valid release. A valid, empty report has an empty case list.
    No HR state, source IDs or fallback content are returned in either case.
    """
    check(c.in_transaction,'Die Berichtsdaten benötigen eine gemeinsame Lesetransaktion.')
    matches = [(office, group) for office,group in bundles(c,pid,wave,missing).items()
               if unit in group['reports']]
    if len(matches)!=1:
        return None
    office, group = matches[0]
    review = active_review(c,pid,wave,office,group)
    return _project(review,unit) if review else None
