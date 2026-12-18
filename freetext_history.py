"""Reconstruct the evidence at the last HR confirmation, also for existing imports."""
import json

from freetext_review import linked, summary_key
from freetext_rules import people, project


def summary_changes(c, review, case, original):
    """Replay only to the last confirmation of THIS question in THIS unit."""
    name = summary_key(case)
    saved = c.execute('SELECT changes FROM ft_changes WHERE version=? ORDER BY revision',
                      (review.version,))
    events = [json.loads(row[0]) for row in saved]
    until = max((i+1 for i,e in enumerate(events)
                 if e['kind']=='summary' and e['key']==name), default=0)
    items = original['aussagen']
    blocked = set(original['sensible_quellen'])
    hidden = set()
    for event in events[:until]:
        kind, key, change = event['kind'], event['key'], event['change']
        if kind == 'source':
            (blocked.discard if change['decision']=='clear' else blocked.add)(key)
        elif kind == 'statement':
            item = items[key]
            item.update(text=change['body'], ziel=change['target'], art=change['kind'],
                        fuehrung=change['leadership'])
            (hidden.add if change['visibility']=='hide' else hidden.discard)(key)
            if change['reviewed']:
                item['pruefung'] = ''
    old = project(dict(aussagen=items,sensible_quellen=blocked),review.sources,hidden).get(case,{})
    new = review.cases[case]
    summary = review.summaries.get(case,dict(gedanken=[],beispiele=[]))
    changes = []
    for sid in sorted(old.keys() | new.keys()):
        row = review.statements[sid]
        prior = items[sid]
        before, after = old.get(sid,set()), new.get(sid,set())
        notes = []
        if not before:
            if prior['ziel'] != case[1]:
                notes.append('Neu dieser Frage oder diesem Thema zugeordnet')
            elif sid in hidden or prior['pruefung'] in ('sensibel','erforderlich'):
                notes.append('Aussage wieder berücksichtigt')
            else:
                notes.append('Durch Freigabe einer Antwort neu dabei')
        elif not after:
            if row['target'] != case[1]:
                notes.append('Jetzt einer anderen Frage oder einem anderen Thema zugeordnet')
            elif row['hidden']:
                notes.append('Von HR ausgeblendet')
            else:
                notes.append('Keine zugehörige Antwort mehr verfügbar')
        elif before != after:
            if after-before:
                n = len(after-before)
                notes.append('Eine weitere Antwort zählt mit' if n==1 else f'{n} weitere Antworten zählen mit')
            if before-after:
                n = len(before-after)
                notes.append('Eine Antwort fällt weg' if n==1 else f'{n} Antworten fallen weg')
        if prior['text'] != row['body']:
            notes.append('Wortlaut geändert')
        for field, current in [('art','kind'),('fuehrung','leadership')]:
            if prior[field] != row[current]:
                notes.append((prior[field] or 'ohne Angabe')+' → '+(row[current] or 'ohne Angabe'))
        if notes:
            changes.append(dict(id=sid, body=row['body'], previous=prior['text'] if prior['text']!=row['body'] else '',
                                notes=' · '.join(notes), old=len(people(before,review.sources)),
                                new=len(people(after,review.sources)), positions=linked(summary,sid),
                                example=sid in summary['beispiele'], available=bool(after)))
    return dict(confirmed=bool(until), changes=changes, count=len(old))
