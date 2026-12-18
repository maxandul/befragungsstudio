"""HR-only working copy. All analysis edits keep the import and source links intact."""
from collections import defaultdict
import json

from freetext_rules import KINDS, THRESHOLD, check, check_summary, people, project, string
from text_analysis import digest


def basis(case):
    return digest({key: sorted(refs) for key, refs in case.items()})


def linked(summary, key):
    return [i for i, thought in enumerate(summary['gedanken'], 1) if key in thought['aussagen']]


def summary_key(case):
    return '/'.join(case)


class Review:
    def __init__(self, c, version, snapshot):
        self.version = version
        self.snapshot = snapshot
        self.sources = snapshot['manifest']['quellen']
        self.reports = {token: snapshot['reports'][local]['label']
                        for local, token in snapshot['scopes'].items()}
        self.local = {v:k for k,v in snapshot['scopes'].items()}
        self.targets = dict(snapshot['manifest']['fragen'])

        def rows(table):
            return c.execute(f'SELECT * FROM {table} WHERE version=?', (version,))

        self.topics = {r['id']:dict(r) for r in rows('ft_topics')}
        self.targets.update({k:r['label'] for k,r in self.topics.items() if not r['parent']})
        self.flags = {(r['object_type'],r['object_id']):dict(r) for r in rows('ft_reviews')}
        self.statements = {r['id']:dict(r, refs=[]) for r in rows('ft_statements')}
        self.by_source = defaultdict(list)
        for r in rows('ft_sources'):
            self.statements[r['statement']]['refs'].append(r['source'])
            self.by_source[r['source']].append(r['statement'])
        self.summaries = {}
        self.bases = {}
        for r in rows('ft_summaries'):
            case = (r['scope'], r['target'])
            self.bases[case] = r['basis']
            self.summaries[case] = dict(gedanken=json.loads(r['thoughts']),
                                        beispiele=json.loads(r['examples']))
        # 0 = awaiting a decision, 1 = cleared, 2 = explicitly excluded.
        blocked = {key for (kind,key),flag in self.flags.items()
                   if kind=='source' and flag['resolved'] != 1}
        items = {}
        for key, row in self.statements.items():
            flag = self.flags.get(('statement', key))
            if row['hidden'] or (flag and flag['required'] and flag['resolved'] != 1):
                continue
            items[key] = dict(quellen=row['refs'], ziel=row['target'], pruefung='')
        self.cases = project(dict(aussagen=items, sensible_quellen=blocked), self.sources)
        self.pending = {}
        for case, members in self.cases.items():
            if len(members) < THRESHOLD:
                continue
            issue = self.flags.get(('summary',summary_key(case)))
            if case not in self.summaries:
                self.pending[case] = 'Zusammenfassung und Beispiele fehlen'
            elif issue and not issue['resolved']:
                self.pending[case] = ('Die berücksichtigten Antworten haben sich geändert. Prüfe Text, Zahlen und Beispiele.'
                                      if issue['reason']=='Belege oder Gewichtung geändert' else issue['reason'].replace('Geänderte Aussage in Gedanken ', 'Geänderte Aussage in Abschnitt '))
            elif self.bases[case] != basis(members):
                self.pending[case] = 'Zusammensetzung der Aussagen hat sich geändert'
            else:
                try:
                    check_summary(summary_key(case), self.summaries[case], members)
                except ValueError:
                    self.pending[case] = 'Einzelne Aussagen oder Beispiele sind weggefallen. Prüfe die Auswahl.'
        self.held = {case[0] for case in self.pending}
        self.ready = set(self.reports) - self.held

    def affected(self, kind, key):
        if kind == 'statement':
            return {key}
        if kind == 'source':
            return set(self.by_source[key])
        if kind == 'topic':
            return {k for k,s in self.statements.items() if key in (s['target'],s['subtopic'])}
        return set()

    def scopes(self, refs):
        return {scope for ref in refs for scope in self.sources[ref]['berichte']}

    def tasks(self):
        for key,row in self.statements.items():
            yield self.task('statement', key, row['body'], row['target'], self.scopes(row['refs']))
        for kind, key in self.flags:
            if kind == 'source':
                yield self.task(kind, key, self.snapshot['sources'][key]['text'],
                                self.sources[key]['frage'], self.scopes([key]))
        for case,members in self.cases.items():
            if len(members) >= THRESHOLD:
                scope, target = case
                yield self.task('summary', summary_key(case),
                                self.reports[scope], target, {scope}, self.pending.get(case))
        for key,topic in self.topics.items():
            refs = {ref for sid in self.affected('topic',key) for ref in self.statements[sid]['refs']}
            yield self.task('topic',key,topic['label'],topic['parent'] or key,self.scopes(refs))

    def task(self, kind, key, text, target, scopes, pending=None):
        flag = self.flags.get((kind,key))
        status, reason = 'ready', ''
        waiting = []
        if kind == 'summary':
            if pending:
                status, reason = 'required', pending
        elif flag and not flag['resolved']:
            status = 'required' if flag['required'] else 'recommended'
            reason = flag['reason']
        elif (kind == 'statement' and self.statements[key]['hidden']) or (flag and flag['resolved']==2):
            status = 'excluded'
            reason = 'HR hat diese Antwort für alle Aussagen ausgeschlossen.' if kind=='source' else 'HR hat diese Aussage ausgeblendet.'
        row = self.statements.get(key,{}) if kind == 'statement' else {}
        if kind == 'statement' and status != 'excluded':
            blocked = {ref:self.flags['source',ref] for ref in row['refs']
                       if ('source',ref) in self.flags and self.flags['source',ref]['resolved']!=1}
            waiting = [ref for ref,f in blocked.items() if not f['resolved']]
            if len(blocked)==len(row['refs']):
                if waiting:
                    note = 'Erst über die zugehörige Originalantwort entscheiden.'
                    if status != 'required':
                        status = 'waiting'
                else:
                    note = 'HR hat alle zugehörigen Originalantworten ausgeschlossen.'
                    if status != 'required':
                        status = 'excluded'
                reason = (note + ' ' + reason).strip()
            elif blocked:
                reason = (reason + ' Ein Teil der Originalantworten wird aktuell nicht mitgezählt.').strip()
        return dict(kind=kind,key=key,text=text,target=target,scopes=scopes,status=status,waiting=waiting,
                    reason=reason,art=row.get('kind',''),leadership=row.get('leadership',''),
                    sub=self.topics.get(row.get('subtopic'),{}).get('label',''))

    def metrics(self, case, relevant):
        scope,target = case
        entries = self.cases.get(case,{})
        refs = {ref for sources in entries.values() for ref in sources}
        selected = {ref for k in relevant for ref in entries.get(k,())}
        origins = {self.snapshot['sources'][r]['origins'].get(self.local[scope]) for r in selected}
        return dict(count=len(entries), persons=len(people(refs,self.sources)),
                    origins=', '.join(sorted(filter(None,origins))) or '–',
                    weight=len(people(selected,self.sources)), target=self.targets[target])


def edit(c, before, kind, key, change):
    """Apply only a validated, whitelisted edit in the caller's transaction."""
    v = before.version
    if kind == 'statement':
        row = before.statements[key]
        for field in ('body','target','kind','leadership','subtopic'):
            string(change[field],field,field in ('leadership','subtopic'))
        check(change['target'] in before.targets, 'Unbekanntes Ziel.')
        check(change['kind'] in KINDS, 'Unbekannte Aussageart.')
        sub = change['subtopic']
        check(not sub or before.topics.get(sub,{}).get('parent') == change['target'],
              'Das Unterthema gehört nicht zum gewählten Ziel.')
        check(change['visibility'] in ('show','hide'), 'Ungültige Sichtbarkeit.')
        hidden = change['visibility']=='hide'
        flag = before.flags.get((kind,key))
        if flag and (hidden or change['reviewed']):
            c.execute("""UPDATE ft_reviews SET resolved=? WHERE version=? AND object_type='statement'
                         AND object_id=?""",(2 if hidden else 1,v,key))
        if flag and flag['resolved']==2 and not hidden:
            check(change['reviewed'], 'Bitte die erneute Freigabe ausdrücklich bestätigen.')
        if change['body'] != row['body']:
            check(change['supported'], 'Du hast den Wortlaut geändert. Vergleiche ihn mit den Originalantworten und bestätige das Kästchen unter dem Text.')
        c.execute('''UPDATE ft_statements SET body=?, target=?, subtopic=?, kind=?, leadership=?, hidden=?
                     WHERE version=? AND id=?''',
                  (change['body'],change['target'],sub,change['kind'],change['leadership'],hidden,v,key))
    elif kind == 'source':
        check(change['decision'] in ('clear','exclude'), 'Bitte entscheide, ob diese Originalantwort berücksichtigt werden soll.')
        c.execute("""UPDATE ft_reviews SET resolved=? WHERE version=? AND object_type='source'
                     AND object_id=?""",(1 if change['decision']=='clear' else 2,v,key))
    elif kind == 'topic':
        string(change['label'],'Bezeichnung')
        c.execute('UPDATE ft_topics SET label=? WHERE version=? AND id=?',(change['label'],v,key))
    elif kind == 'summary':
        case = tuple(key.split('/'))
        members = before.cases[case]
        check(len(members)>=THRESHOLD,'Für diesen Fall ist keine Zusammenfassung erforderlich.')
        check_summary(key,change,members)
        c.execute('''INSERT INTO ft_summaries VALUES(?,?,?,?,?,?)
                     ON CONFLICT(version,scope,target) DO UPDATE SET basis=excluded.basis,
                     thoughts=excluded.thoughts,examples=excluded.examples''',
                  (v,*case,basis(members),json.dumps(change['gedanken']),json.dumps(change['beispiele'])))
        c.execute("DELETE FROM ft_reviews WHERE version=? AND object_type='summary' AND object_id=?",(v,key))
    else:
        raise ValueError('Unbekannte Bearbeitung.')


def simulate(c, before, kind, key, change):
    edit(c,before,kind,key,change)
    after = Review(c,before.version,before.snapshot)
    affected = before.affected(kind,key)
    effects = []
    all_cases = set(before.cases) | set(after.cases)
    for case in sorted(all_cases,key=lambda pair:(before.reports[pair[0]],before.targets[pair[1]],pair)):
        old = before.cases.get(case,{})
        new = after.cases.get(case,{})
        name = summary_key(case)
        if kind == 'summary':
            if key != name:
                continue
        elif old == new and not (affected.intersection(old) and kind in ('statement','topic')):
            continue
        summary = before.summaries.get(case,{})
        reason = ''
        if len(new) < THRESHOLD:
            action = 'Zusammenfassung entfällt' if len(old)>=THRESHOLD else 'Liste' if new else 'Entfällt'
        elif kind == 'summary':
            action = 'Zusammenfassung bestätigt'
        elif len(old)<THRESHOLD:
            reason = 'Ab 17 Aussagen braucht es eine Zusammenfassung mit Beispielen.'
        elif old != new:
            if old.keys() != new.keys():
                reason = 'Aussagen sind hinzugekommen oder weggefallen. Prüfe den Text und die Beispiele.'
            else:
                reason = 'Andere Antworten zählen jetzt mit. Prüfe, ob der Text und die Personenzahlen noch stimmen.'
        elif kind == 'statement' and summary:
            prior = before.statements[key]
            classification_changed = any(prior[k] != change[k] for k in ('kind','leadership'))
            meaning = classification_changed and change['meaning']
            content = prior['body'] != change['body'] or meaning
            positions = linked(summary,key)
            if content and positions:
                reason = 'Geänderte Aussage in Abschnitt ' + ', '.join(map(str,positions))
            # Examples reference the live wording. Editing that wording alone
            # requires no new decision about an unrelated thought.
            if meaning and key in summary['beispiele']:
                reason = (reason + ' · ' if reason else '') + 'Beispiel geändert'
        if kind != 'summary':
            if len(new)<THRESHOLD:
                c.execute("DELETE FROM ft_reviews WHERE version=? AND object_type='summary' AND object_id=?",
                          (before.version,name))
                if len(old)>=THRESHOLD:
                    c.execute("UPDATE ft_summaries SET basis='' WHERE version=? AND scope=? AND target=?",
                              (before.version,*case))
            else:
                if reason:
                    c.execute("DELETE FROM ft_reviews WHERE version=? AND object_type='summary' AND object_id=?",
                              (before.version,name))
                    c.execute("INSERT INTO ft_reviews VALUES(?,'summary',?,?,1,0)",(before.version,name,reason))
                action = reason or after.pending.get(case) or 'Zusammenfassung bleibt gültig'
        effects.append(dict(scope=before.reports[case[0]],old=before.metrics(case,affected),
                            new=after.metrics(case,affected),action=action))
    return effects
