"""Format-5 HR overlays. Immutable graph, separate visibility and protection."""
import json
from freetext_bottom_up import Graph, check, MAX_ELEMENTS, MAX_WORDS, BLOCKED, digest


class Review:
    def __init__(self,c,version,snapshot,data):
        self.version,self.snapshot,self.data=version,snapshot,data
        self.graph=Graph(snapshot['manifest'],data)
        self.edits={(r['object_type'],r['object_id']):dict(r) for r in c.execute(
            'SELECT * FROM ft_bu_edits WHERE version=?',(version,))}
        self.scope_to_unit={v:k for k,v in snapshot['scopes'].items()}

        self.ratings={sid:(key,value) for sid,key,value in c.execute(
            'SELECT object_id,body_hash,rating FROM ft_bu_ratings WHERE version=?',(version,))}

    def rating(self,sid):
        body=self.body(sid)
        if sid in self.ratings:
            key,value=self.ratings[sid]
            return value if key==digest(body) else ''
        if body!=self.graph.texts[sid]:
            return ''
        row=self.graph.statements.get(sid) or self.graph.syntheses[sid]
        return row.get('bewertung','')

    def edit(self,kind,key):
        return self.edits.get((kind,key),{})

    def body(self,sid):
        kind='statement' if sid in self.graph.statements else 'synthesis'
        return self.edit(kind,sid).get('body') or self.graph.texts[sid]

    def protected(self,sid):
        for leaf in self.graph.leaves[sid]:
            row=self.graph.statements[leaf]
            ref=row['quelle']
            source=self.edit('source',ref)
            edit=self.edit('statement',leaf)
            if (source.get('protected') or edit.get('protected') or
                    (ref in self.data['sensible_quellen'] and not source.get('reviewed')) or
                    (row['pruefung'] in BLOCKED and not edit.get('reviewed'))):
                return True
        return False

    def visible_statements(self,case):
        return {sid for sid in self.graph.allowed[case] if not self.protected(sid)
                and not self.edit('statement',sid).get('hidden')}

    def visible_view(self,case):
        allowed=self.visible_statements(case)
        oe=case.split('/')[0]
        if self.graph.height[oe]<=1:
            return [sid for sid in self.data['final'][case] if sid in allowed] + sorted(allowed-set(self.data['final'][case]))
        return [sid for sid in self.data['final'][case] if not self.protected(sid)
                and (sid in allowed if sid in self.graph.statements else
                     not self.edit('synthesis',case+'/'+sid).get('hidden'))]

    def validate_budgets(self):
        for case in self.graph.cases:
            if self.graph.height[case.split('/')[0]]>=2:
                view=self.visible_view(case)
                check(len(view)<=MAX_ELEMENTS and sum(len(self.body(sid).split()) for sid in view)<=MAX_WORDS,
                      case+': Budget überschritten. Bitte kürzen oder Elemente ausblenden.')

    def tasks(self):
        for sid,row in self.graph.statements.items():
            yield dict(kind='statement',key=sid,text=self.body(sid),reason=row['grund'],
                       protected=self.protected(sid),hidden=bool(self.edit('statement',sid).get('hidden')),
                       reviewed=bool(self.edit('statement',sid).get('reviewed')),
                       question=self.graph.questions_by_id[sid],refs=[row['quelle']],art=row['art'])
        for ref in self.graph.sources:
            reason=self.data['sensible_quellen'].get(ref,'')
            yield dict(kind='source',key=ref,text=self.snapshot['sources'][ref]['text'],reason=reason,
                       protected=(ref in self.data['sensible_quellen'] and not self.edit('source',ref).get('reviewed')) or bool(self.edit('source',ref).get('protected')),
                       hidden=False,reviewed=bool(self.edit('source',ref).get('reviewed')),
                       question=self.graph.sources[ref]['frage'],refs=[ref],art='')
        for case,view in self.data['final'].items():
            for sid in view:
                if sid in self.graph.syntheses:
                    yield dict(kind='synthesis',key=case+'/'+sid,text=self.body(sid),reason='',
                               protected=self.protected(sid),hidden=bool(self.edit('synthesis',case+'/'+sid).get('hidden')),
                               reviewed=False,question=case.split('/')[1],refs=sorted(self.graph.refs[sid]),art='',
                               case=case,sid=sid)

    def apply(self,c,kind,key,body,visibility,decision):
        task=next((t for t in self.tasks() if t['kind']==kind and t['key']==key),None)
        check(task is not None,'Unbekanntes Element.')
        check(visibility in ('show','hide') and decision in ('unchanged','protect','clear'),'Ungültige Aktion.')
        if kind=='source':
            check(not body and visibility=='show','Quellen sind unveränderlich.')
        else:
            check(bool(body.strip()) and len(body)<=8000,'Text fehlt oder ist zu lang.')
        if kind=='synthesis':
            check(decision=='unchanged','Schutzentscheid an Aussage oder Quelle treffen.')
            self._write(c,kind,task['sid'],body,0,0,0)
            self._write(c,kind,key,None,int(visibility=='hide'),0,0)
        else:
            previous=self.edit(kind,key)
            protected=previous.get('protected',0) if decision=='unchanged' else int(decision=='protect')
            reviewed=previous.get('reviewed',0) if decision=='unchanged' else 1
            self._write(c,kind,key,body or None,int(visibility=='hide'),protected,reviewed)
        self.validate_budgets()

    def _write(self,c,kind,key,body,hidden,protected,reviewed):
        c.execute('''INSERT INTO ft_bu_edits(version,object_type,object_id,body,hidden,protected,reviewed)
                     VALUES(?,?,?,?,?,?,?) ON CONFLICT(version,object_type,object_id)
                     DO UPDATE SET body=excluded.body,hidden=excluded.hidden,protected=excluded.protected,reviewed=excluded.reviewed''',
                  (self.version,kind,key,body,hidden,protected,reviewed))
        self.edits[(kind,key)]=dict(body=body,hidden=hidden,protected=protected,reviewed=reviewed)


def load(c,version,snapshot):
    row=c.execute('SELECT original FROM ft_versions WHERE id=?',(version,)).fetchone()
    return Review(c,version,snapshot,json.loads(row['original']))
