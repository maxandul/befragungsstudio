"""Recipient-safe format-5 projection. Called only by freetext_output."""
from collections import defaultdict
import json
from core import MINIMUM
from freetext_bu_review import load
from freetext_bottom_up import VERSION


def active(c,pid,wave,office,group):
    row=c.execute('''SELECT v.id,j.snapshot FROM ft_active a
                     JOIN ft_versions v ON v.id=a.version AND v.state='approved'
                     JOIN ft_jobs j ON j.id=v.job AND j.project=a.project
                          AND j.wave=a.wave AND j.office=a.office
                     WHERE a.project=? AND a.wave=? AND a.office=? AND j.format=?
                       AND j.content_hash=? AND j.scope_hash=?''',
                  (pid,wave,office,VERSION,group['content_hash'],group['bottom_up_scope_hash'])).fetchone()
    if not row:
        return None
    snapshot=json.loads(row['snapshot'])
    manifest=snapshot['manifest']
    current={tuple(r['key']):r for r in group['sources'] if r['allowed']}
    if set(snapshot['scopes'])!=set(group['reports']) or len(current)!=len(snapshot['sources']):
        return None
    for ref,entry in snapshot['sources'].items():
        live=current.get(tuple(entry['key']))
        if not live or live['allowed']!=entry['origins'] or live['parent']!=entry['parent']:
            return None
        if manifest['quellen'][ref]['berichte']!={snapshot['scopes'][k]:v for k,v in live['allowed'].items()}:
            return None
    try:
        rev=load(c,row['id'],snapshot)
        rev.validate_budgets()
        # Labels are presentation settings and may be updated after approval.
        labels = defaultdict(set)
        placement = {source:(theme or 'Weitere Fragen',order) for source,theme,order in
                     c.execute('SELECT source,theme,sort_order FROM questions WHERE project=?',(pid,))}
        positions = defaultdict(set)
        for ref,entry in snapshot['sources'].items():
            source = entry['key'][2]
            if source in placement:
                positions[manifest['quellen'][ref]['frage']].add(placement[source])
            label = current[tuple(entry['key'])].get('label','').strip()
            if label:
                labels[manifest['quellen'][ref]['frage']].add(label)
        rev.positions = {q:next(iter(values)) for q,values in positions.items() if len(values)==1}
        rev.question_labels = {q:next(iter(values)) for q,values in labels.items() if len(values)==1}
        return rev
    except (ValueError,KeyError,TypeError):
        return None


def project(review,unit,scale_cards=None):
    scope=review.snapshot['scopes'].get(unit)
    if not scope:
        return None
    graph=review.graph
    result=[]
    for case in graph.order():
        oe,q=case.split('/')
        if oe!=scope:
            continue
        permissible=review.visible_statements(case)
        main=review.visible_view(case)
        if not permissible and not main:
            continue
        ordered=sorted(permissible,key=lambda sid:(review.body(sid).casefold(),sid))
        links={sid:f'A{i+1}' for i,sid in enumerate(ordered)}
        statements=[]
        for sid in ordered:
            row=graph.statements[sid]
            origin=graph.sources[row['quelle']]['berichte'][scope]
            item=dict(id=links[sid],text=review.body(sid),art=row['art'])
            if row['fuehrung']:
                item['fuehrung']=row['fuehrung']
            if origin:
                item['herkunft']=[origin]
            # Single-source statement never carries a person count.
            if rating:=review.rating(sid):
                item['bewertung']=rating
            statements.append(item)
        thoughts=[]
        main_view=[]
        assigned=set()
        for sid in main:
            if sid in links:
                main_view.append(dict(art='Aussage',id=links[sid]))
            elif sid in graph.syntheses:
                relevant=graph.leaves[sid]&permissible
                refs=[links[k] for k in ordered if k in relevant]
                thought=dict(id=f'S{len(thoughts)+1}',text=review.body(sid),aussagen=refs)
                if relevant==graph.leaves[sid]:
                    groups=defaultdict(set)
                    for ref in graph.refs[sid]:
                        source=graph.sources[ref]
                        groups[source['berichte'][scope]].add(source['person'])
                    if groups and all(len(people)>=MINIMUM for people in groups.values()):
                        thought['personen']=len(set().union(*groups.values()))
                    # Every contributing statement already discloses this report-level
                    # origin. Never infer origins for hidden or unlabelled statements.
                    if groups and all(groups):
                        thought['herkunft']=sorted(groups)
                if rating:=review.rating(sid):
                    thought['bewertung']=rating
                thoughts.append(thought)
                main_view.append(dict(art='Synthese',id=thought['id']))
                assigned.update(refs)
        title=graph.questions[q]
        item=dict(typ='Frage',titel=title,ansicht='Bottom-up',aussagen=statements,
                  gedanken=thoughts,hauptansicht=main_view,
                  weitere=[links[sid] for sid in ordered if links[sid] not in assigned])
        if q in getattr(review, 'positions', {}):
            item['abschnitt'],item['reihenfolge']=review.positions[q]
        if q in getattr(review, 'question_labels', {}):
            item['bezeichnung'] = review.question_labels[q]
        if title.startswith('Zugehörige Skalenfrage:\n'):
            parent,sep,question=title.partition('\n\nFreitextfrage:\n')
            if sep:
                item.update(titel=question,skalenfrage=parent.split('\n',1)[1])
        parents={entry['parent'] for ref,entry in review.snapshot['sources'].items()
                 if graph.sources[ref]['frage']==q}
        if scale_cards and len(parents)==1:
            card=scale_cards.get(next(iter(parents)))
            if card:
                item['skalenkarte']=card
        result.append(item)
    result.sort(key=lambda r:r['titel'].casefold())
    return dict(format=5,einheit=review.snapshot['reports'][unit]['label'],
                faelle=[dict(id=f'F{i+1}',**item) for i,item in enumerate(result)])
