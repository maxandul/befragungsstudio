from copy import deepcopy
import unittest
from freetext_bottom_up import Graph, blank, coding_hash, digest, verify


def fixture(n=12, words=4):
    tree = {
        'office': dict(parent='',label='Amt',reportable=True,virtual=False),
        'area': dict(parent='office',label='Bereich',reportable=True,virtual=False),
        'team': dict(parent='area',label='Team',reportable=True,virtual=False),
        'direct': dict(parent='area',label='Direkt',reportable=False,virtual=True),
    }
    m = dict(version=5,auftrag='test',basis='synthetisch',fragen={'q':'Frage'},baum=tree,quellen={
        'r'+str(i):dict(person='p'+str(i),frage='q',berichte={'office':'Bereich','area':'Team','team':''})
        for i in range(n)})
    m['fingerprint'] = digest(m)
    d = blank(m)
    d['aussagen'] = {'s'+str(i):dict(quelle='r'+str(i),text=' '.join(['Wort']*words),
        art='Rückmeldung',fuehrung='',pruefung='',grund='') for i in range(n)}
    d['codierung_hash'] = coding_hash(d)
    return m,d


def initial(m,d):
    g = Graph(m,d)
    for case in g.order():
        d['initial'][case] = g.candidates(case,d['initial'])
    return g


def finish(m,d):
    g = Graph(m,d)
    d['abgleich'] = {sid:dict(faelle=cases,notiz='Geprüft') for sid,cases in g.initial().items()}
    d['final'] = deepcopy(d['initial'])
    d['qualitaet'] = dict(quellen=True,sprache=True,schutz=True,synthese=True)
    return verify(d,m)


class BottomUpTests(unittest.TestCase):
    def test_new_jobs_require_distinct_people_even_with_different_source_ids(self):
        m,d=fixture(n=2)
        m['quellen']['r1']['person']='p0'
        d['synthesen']['Z']=dict(fall='office/q',phase='initial',vorgaenger=[],
                                 text='Kurz.',kinder=['s0','s1'])
        def refresh():
            m['fingerprint']=digest({k:v for k,v in m.items() if k!='fingerprint'})
            d['fingerprint']=m['fingerprint']
        refresh()
        Graph(m,d)  # Existing frozen job.
        m['min_personen']=2
        refresh()
        with self.assertRaisesRegex(ValueError,'zwei unterschiedliche Personen'):
            Graph(m,d)
        m['quellen']['r1']['person']='p1'
        refresh()
        self.assertEqual(Graph(m,d).persons('Z'),{'p0','p1'})

    def test_summary_origin_uses_only_visible_sources_and_counts_distinct_people(self):
        from types import SimpleNamespace
        from freetext_bu_output import project
        m,d=fixture(n=6)
        d['synthesen']['summary']=dict(fall='office/q',phase='initial',vorgaenger=[],
                                       text='Kurz.',kinder=list(d['aussagen']))
        m['quellen']['r0']['berichte']['office']='ad hoc'
        m['fingerprint']=digest({k:v for k,v in m.items() if k!='fingerprint'})
        d['fingerprint']=m['fingerprint']
        graph=Graph(m,d)
        visible=set(graph.statements)
        snapshot=dict(scopes={'key':'office'},reports={'key':{'label':'Amt'}},
                      sources={ref:{'parent':''} for ref in graph.sources})
        review=SimpleNamespace(snapshot=snapshot,graph=graph,visible_statements=lambda case:visible,
                               visible_view=lambda case:['summary'],body=graph.texts.get,rating=lambda sid:'')
        def summary():
            return project(review,'key')['faelle'][0]['gedanken'][0]
        self.assertEqual(summary()['herkunft'],['Bereich','ad hoc'])
        self.assertNotIn('personen',summary())
        visible.remove('s0')
        self.assertNotIn('herkunft',summary())
        self.assertNotIn('personen',summary())
        visible.add('s0')
        graph.sources['r0']['berichte']['office']='Andere OE'
        self.assertEqual(summary()['personen'],6)
        graph.sources['r0']['berichte']['office']='Bereich'
        graph.sources['r0']['person']=graph.sources['r1']['person']
        self.assertEqual(summary()['personen'],5)

    def test_rating_values_and_legacy_compatibility(self):
        m,d=fixture()
        row=next(iter(d['aussagen'].values()))
        for value in ('Positiv','Kritisch','Neutral',''):
            row['bewertung']=value
            d['codierung_hash']=coding_hash(d)
            Graph(m,d)
        m['bewertung']=2
        m['fingerprint']=digest({k:v for k,v in m.items() if k!='fingerprint'})
        d['fingerprint']=m['fingerprint']
        with self.assertRaisesRegex(ValueError,'Bewertung'):
            Graph(m,d)
        for r in d['aussagen'].values():
            r['bewertung']='Differenziert'
        d['codierung_hash']=coding_hash(d)
        Graph(m,d)
        for kind,value in [('Rückmeldung','Kritisch + Wunsch'),('Wunsch','Kritisch'),('Vorschlag','Positiv'),('Rückmeldung','Gemischt')]:
            row.update(art=kind,bewertung=value)
            d['codierung_hash']=coding_hash(d)
            with self.assertRaisesRegex(ValueError,'Bewertung'):
                Graph(m,d)

    def test_summary_categories(self):
        from freetext_bottom_up import rated_fields
        for value in ['Wunsch','Vorschlag','Kritisch + Wunsch','Differenziert + Wunsch + Vorschlag']:
            rated_fields(dict(text='Absatz',bewertung=value),'text','S1',True)
        for value in ['', 'Offen', 'Positiv + Kritisch', 'Neutral + Wunsch', 'Wunsch + Wunsch']:
            with self.assertRaisesRegex(ValueError,'Bewertung'):
                rated_fields(dict(text='Absatz',bewertung=value),'text','S1',True)

    def test_lower_levels_complete_and_both_limits(self):
        m,d=fixture(24,14)
        g=initial(m,d)
        self.assertEqual(g.height,{'team':0,'direct':0,'area':1,'office':2})
        self.assertEqual(len(d['initial']['area/q']),24)
        self.assertFalse(g.fits(d['initial']['office/q']))
        with self.assertRaises(ValueError): finish(m,d)
        d['initial']['office/q'] = d['initial']['office/q'][:10]
        totals=finish(m,d)
        self.assertEqual(totals['area/q']['elemente'],24)
        self.assertEqual(totals['office/q']['woerter'],140)

    def test_exact_bounds_and_immutable_candidates(self):
        m,d=fixture(10,25)
        initial(m,d)
        self.assertEqual(finish(m,d)['office/q']['woerter'],250)
        d['initial']['office/q'].pop()
        with self.assertRaisesRegex(ValueError,'unverändert'): finish(m,d)

    def test_word_limit_and_real_shortening(self):
        m,d=fixture(9,30)
        initial(m,d)
        d['synthesen']['x']=dict(fall='office/q',phase='initial',vorgaenger=[],text=' '.join(['Wort']*23),kinder=['s0','s1'])
        d['initial']['office/q']=['x']+['s'+str(i) for i in range(2,9)]
        self.assertEqual(finish(m,d)['office/q']['woerter'],233)
        d['synthesen']['x']['text']=' '.join(['Wort']*60)
        with self.assertRaisesRegex(ValueError,'Textverkürzung'): Graph(m,d)

    def test_person_union_and_cycle(self):
        m,d=fixture()
        m['quellen']['r1']['person']='p0'
        m['fingerprint']=digest({k:v for k,v in m.items() if k!='fingerprint'})
        d['fingerprint']=m['fingerprint']
        initial(m,d)
        d['synthesen']['x']=dict(fall='office/q',phase='initial',vorgaenger=[],text='Kurz.',kinder=['s0','s1','s2'])
        d['initial']['office/q']=['x']+['s'+str(i) for i in range(3,12)]
        self.assertEqual(finish(m,d)['office/q']['gewichte']['x'],2)
        for children in (['s0'],['s0','s0'],['x','s0']):
            d['synthesen']['x']['kinder']=children
            with self.assertRaises(ValueError): Graph(m,d)

    def test_partial_inheritance_and_new_permission(self):
        m,d=fixture()
        m['baum']['root']=dict(parent='',label='Root',reportable=True,virtual=False)
        m['baum']['office']['parent']='root'
        for ref,row in m['quellen'].items():
            if ref!='r1': row['berichte']['root']='Office'
        del m['quellen']['r11']['berichte']['area']
        del m['quellen']['r11']['berichte']['team']
        m['fingerprint']=digest({k:v for k,v in m.items() if k!='fingerprint'})
        d['fingerprint']=m['fingerprint']
        initial(m,d)
        d['synthesen']['x']=dict(fall='office/q',phase='initial',vorgaenger=[],text='Kurz.',kinder=['s0','s1','s2'])
        d['initial']['office/q']=['x']+['s'+str(i) for i in range(3,12)]
        g=Graph(m,d)
        candidates=g.candidates('root/q',d['initial'])
        self.assertIn('s0',candidates)
        self.assertNotIn('x',candidates)
        self.assertNotIn('s1',candidates)
        self.assertIn('s11',candidates)

    def test_hash_and_protection(self):
        m,d=fixture()
        d['aussagen']['s0'].update(pruefung='sensibel',grund='Konkretes Risiko')
        with self.assertRaisesRegex(ValueError,'eingefroren'): Graph(m,d)
        d['codierung_hash']=coding_hash(d)
        g=initial(m,d)
        self.assertNotIn('s0',g.cases['office/q'])
        d['synthesen']['x']=dict(fall='office/q',phase='initial',vorgaenger=[],text='Kurz.',kinder=['s0','s1'])
        with self.assertRaisesRegex(ValueError,'gesperrte'): Graph(m,d)


class ExchangeTests(unittest.TestCase):
    def test_progress_and_portable_checkpoint(self):
        from io import BytesIO
        from pathlib import Path
        from zipfile import ZipFile
        import json, os, subprocess, sys, tempfile
        import freetext_bu_exchange as exchange
        from freetext_bottom_up import encode
        bundle = dict(tree={'o':dict(parent='', label='Amt', reportable=True, virtual=False)},
                      reports={'o':dict(label='Amt')}, bottom_up_scope_hash='scope',
                      sources=[dict(key=['W', str(i), 'q'], canonical='q', parent='', text='Gut.',
                                    wording='Wie geht es?', allowed={'o':''}) for i in range(27)])
        snapshot = exchange.prepare(bundle)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'start'
            with ZipFile(BytesIO(exchange.export(snapshot))) as archive:
                self.assertIn('Neuer Gesamtauftrag', archive.read('START.md').decode())
                archive.extractall(root)

            def cli(*args, ok=True):
                result = subprocess.run([sys.executable, str(root/'pruefen.py'), *args],
                                        capture_output=True, encoding='utf-8',
                                        env=dict(os.environ, PYTHONUTF8='1'))
                self.assertEqual(result.returncode == 0, ok, result.stderr)
                return result.stdout

            def status():
                return json.loads(cli('status', '--kurz'))

            self.assertEqual(status()['pakete']['gesamt'], 2)
            data = json.loads((root/'analyse.json').read_bytes())
            keys = [k for f in sorted((root/'pakete').glob('*.json'))
                    for k in json.loads(f.read_bytes())['antworten']]
            for i, ref in enumerate(keys[:-1]):
                data['aussagen']['A'+str(i)] = dict(quelle=ref, text='Gut.', art='Rückmeldung', bewertung='Positiv',
                                                       fuehrung='', pruefung='', grund='')
            (root/'analyse.json').write_bytes(encode(data))
            expected = status()
            self.assertEqual(expected['pakete'], dict(gesamt=2, vollstaendig=1, teilweise=1,
                                                       erstes_offenes='Teil_002.json'))
            self.assertEqual(expected['quellen'], dict(erfasst=26, gesamt=27))
            self.assertNotIn('offene_quellen', expected)
            self.assertEqual(json.loads(cli('status'))['offene_quellen'], [keys[-1]])
            (root/'arbeit').mkdir()
            (root/'arbeit'/'notiz.json').write_text('{"paket":2}')
            cli('zwischenstand','--weiter','Letzte Quelle prüfen','--chat','neu',ok=False)
            result = json.loads(cli('zwischenstand','--weiter','Letzte Quelle prüfen',
                                    '--chat','neu','--grund','Auf Wunsch'))
            self.assertEqual(result['empfehlung'], 'In einem neuen Chat fortsetzen.')
            with ZipFile(root/'Zwischenstand.zip') as archive:
                self.assertIn('Zwischenstand fortsetzen', archive.read('START.md').decode())
                self.assertEqual(json.loads(archive.read('fortschritt.json')), result)
                self.assertIn('Letzte Quelle prüfen', archive.read('WEITER.txt').decode())
                root = Path(tmp)/'weiter'
                archive.extractall(root)
            self.assertEqual(json.loads((root/'arbeit'/'notiz.json').read_bytes()), {'paket':2})
            self.assertEqual(status(), expected)
            data['ausgelassen'][keys[-1]] = 'Kein Zusatz'
            (root/'analyse.json').write_bytes(encode(data))
            self.assertEqual(status()['pakete']['vollstaendig'], 2)
            cli('einfrieren')
            self.assertEqual(status()['initiale_faelle']['offen'], 1)
            frozen = json.loads((root/'analyse.json').read_bytes())
            with ZipFile(BytesIO(exchange.export(snapshot, frozen))) as repeated:
                self.assertIn('Nur Synthese wiederholen', repeated.read('START.md').decode())
                self.assertEqual(json.loads(repeated.read('analyse.json'))['aussagen'], data['aussagen'])
            cli('zwischenstand','--weiter','Fall prüfen')
            with ZipFile(root/'Zwischenstand.zip') as archive:
                self.assertIn('Im selben Chat fortsetzen.', archive.read('WEITER.txt').decode())
            saved = (root/'Zwischenstand.zip').read_bytes()
            (root/'schema.json').unlink()
            cli('zwischenstand','--weiter','Fall prüfen',ok=False)
            self.assertEqual((root/'Zwischenstand.zip').read_bytes(), saved)
            (root/'pakete'/'Teil_002.json').unlink()
            cli('status',ok=False)

    def test_offline_roundtrip_and_import(self):
        from io import BytesIO
        from pathlib import Path
        from zipfile import ZipFile
        import tempfile, subprocess, sys, json, sqlite3
        import freetext_bu_exchange as exchange
        from freetext_store import install
        from freetext_bottom_up import read_json, encode
        bundle = dict(tree={'local':dict(parent='',label='Amt',reportable=True,virtual=False)},
                      reports={'local':dict(label='Amt')},bottom_up_scope_hash='scope',content_hash='content',
                      sources=[dict(key=['W','PRIVATE_PERSON','raw_q'],canonical='raw_q',parent='',text='Gut.',
                                    wording='Wie geht es?',allowed={'local':''})])
        snapshot = exchange.prepare(bundle)
        payload = exchange.export(snapshot, label='2026_10_Puls_AFA')
        prefix = '2026_10_Puls_AFA_Freitext_'
        suffix = '_' + snapshot['manifest']['auftrag'][:8] + '.zip'
        with tempfile.TemporaryDirectory() as root, ZipFile(BytesIO(payload)) as archive:
            root = Path(root)
            self.assertNotIn(b'PRIVATE_PERSON',archive.read('auftrag.json'))
            for source, target in [('FREITEXT_BOTTOM_UP_AUFTRAG.md', 'ANLEITUNG.md'),
                                   ('FREITEXT_BOTTOM_UP_SPRACHE.md', 'SPRACHREGELN.md'),
                                   ('freetext_bu_example.json', 'beispiel.json')]:
                self.assertEqual(archive.read(target), (Path(__file__).resolve().parents[1] / source).read_bytes())
            example = read_json(archive.read('beispiel.json'))
            analysis = example['analyse']
            verify(analysis, example['auftrag'])
            syntheses = analysis['synthesen']
            self.assertTrue(any(child in syntheses for ids in analysis['final'].values()
                                for sid in ids if sid in syntheses for child in syntheses[sid]['kinder']))
            archive.extractall(root)
            manifest = read_json((root/'auftrag.json').read_bytes())
            ref, = manifest['quellen']
            scope, = manifest['baum']
            q, = manifest['fragen']
            data=read_json((root/'analyse.json').read_bytes())
            data['aussagen']['A']=dict(quelle=ref,text='Gut.',art='Rückmeldung',bewertung='Positiv',fuehrung='',pruefung='',grund='')
            (root/'analyse.json').write_bytes(encode(data))
            def cli(*args):
                subprocess.run([sys.executable,str(root/'pruefen.py'),*args],check=True,capture_output=True)
            cli('einfrieren'); cli('faelle')
            cli('zwischenstand','--weiter','Fall bearbeiten')
            with ZipFile(root/(prefix+'Zwischenstand'+suffix)) as interim:
                self.assertIn('WEITER.txt',interim.namelist())
                self.assertEqual(interim.read('bezeichnung.txt'), b'2026_10_Puls_AFA')
                self.assertEqual(json.loads(interim.read('fortschritt.json'))['datei'],
                                 prefix+'Zwischenstand'+suffix)
                self.assertEqual(interim.read('analyse.json'),(root/'analyse.json').read_bytes())
            data=read_json((root/'analyse.json').read_bytes())
            data['initial']={scope+'/'+q:['A']}
            (root/'analyse.json').write_bytes(encode(data))
            cli('abgleich')
            data['final']=deepcopy(data['initial'])
            data['qualitaet']=dict(quellen=True,sprache=True,schutz=True,synthese=True)
            (root/'analyse.json').write_bytes(encode(data))
            cli('kontrollieren'); cli('abschliessen')
            from freetext_bottom_up import progress
            report = progress(root, Graph(manifest, data))
            self.assertEqual(report['technische_pruefung'], 'bestanden')
            self.assertEqual(report['schlussabgleich'], dict(gesamt=0, dokumentiert=0))
            result=(root/(prefix+'Ergebnis'+suffix)).read_bytes()
            cli('synthese-neu')
            reset=read_json((root/'analyse.json').read_bytes())
            self.assertEqual(reset['codierung_hash'],data['codierung_hash'])
            self.assertEqual(reset['aussagen'],data['aussagen'])
            self.assertFalse(reset['initial'])
        c=sqlite3.connect(':memory:')
        c.row_factory=sqlite3.Row
        with c:
            c.execute('CREATE TABLE projects(id INTEGER PRIMARY KEY)')
            c.execute('INSERT INTO projects VALUES(1)')
            install(c)
            jid=manifest['auftrag']
            c.execute('INSERT INTO ft_jobs(id,project,wave,office,format,content_hash,scope_hash,snapshot) VALUES(?,1,?,?,?,?,?,?)',
                      (jid,'W','office',5,'content','scope',json.dumps(snapshot)))
            job=c.execute('SELECT * FROM ft_jobs').fetchone()
            vid,created=exchange.import_version(c,job,bundle,result)
            self.assertTrue(created)
            self.assertEqual(exchange.import_version(c,job,bundle,result),(vid,False))
            self.assertFalse(c.execute('SELECT * FROM ft_active').fetchall())
            self.assertEqual(c.execute('SELECT state FROM ft_versions').fetchone()[0],'review')
        c.close()


class ReviewRouteTests(unittest.TestCase):
    from test_freetext import AnalysisTests
    setUp=AnalysisTests.setUp
    add=AnalysisTests.add
    bundle=AnalysisTests.bundle

    def test_job_review_and_protection(self):
        from io import BytesIO
        import re, json
        from zipfile import ZipFile
        from freetext_bottom_up import encode, read_json
        home='/p/1/freitext-bottom-up?focus_wave=W'
        page=self.client.get(home)
        self.assertEqual(page.status_code,200)
        office=re.search('name="office" value="(.*?)"',page.text)[1]
        job=self.client.post(home,data=dict(office=office,csrf=self.csrf)).location
        page=self.client.get(job)
        def revision(page):return re.search('name="revision" value="(.*?)"',page.text)[1]
        form=dict(re.findall(r'<textarea name="(.*?)" rows="\d+">(.*?)</textarea>',page.text))
        form.update(action='download',revision=revision(page),csrf=self.csrf)
        res=self.client.post(job,data=form)
        self.assertEqual(res.status_code,200)
        self.assertIn('2026_01_Puls_Office_Freitext_Gesamtauftrag_',res.headers['Content-Disposition'])
        with ZipFile(BytesIO(res.data)) as archive:
            m=read_json(archive.read('auftrag.json'))
            d=read_json(archive.read('analyse.json'))
        d['aussagen']={'s'+str(i):dict(quelle=ref,text='Das ist sehr gut.',art='Rückmeldung',bewertung='Positiv',
                                      fuehrung='',pruefung='',grund='') for i,ref in enumerate(m['quellen'])}
        d['codierung_hash']=coding_hash(d)
        g=Graph(m,d)
        for i,case in enumerate(g.order()):
            candidates=g.candidates(case,d['initial'])
            if g.height[case.split('/')[0]]>=2 and not g.fits(candidates):
                sid='x'+str(i)
                d['synthesen'][sid]=dict(fall=case,phase='initial',vorgaenger=[],text='Das läuft gut.',bewertung='Positiv',kinder=candidates)
                g=Graph(m,d)
                candidates=[sid]
            d['initial'][case]=candidates
        totals=finish(m,d)
        payload=BytesIO()
        with ZipFile(payload,'w') as z:
            z.writestr('analyse.json',encode(d));z.writestr('zahlen.json',encode(totals))
        payload.seek(0)
        res=self.client.post(job,data=dict(action='import',csrf=self.csrf,revision=revision(self.client.get(job)),
                                           file=(payload,'Ergebnis.zip')))
        self.assertEqual(res.status_code,303,res.text)
        review=res.location
        page=self.client.get(review)
        self.assertEqual(page.status_code,200,page.text)
        self.assertIn('HR-Prüfung',page.text)
        self.assertEqual(self.client.post(review,data=dict(action='release',csrf=self.csrf,revision=revision(page))).status_code,303)
        page=self.client.get(review)
        self.assertIn('Aktiv freigegeben',page.text)
        from v5_helpers import payload as report_payload
        report=self.client.get('/p/1/report?wave=W')
        self.assertEqual(report.status_code,200)
        self.public_html=report.data
        public=report_payload(report.text)['freitext']
        self.assertEqual(public['format'],5)
        self.assertEqual({x['bezeichnung'] for x in public['faelle']}, {'a','b','c'})
        with self.db as c:
            c.execute("UPDATE questions SET label='Kurzname' WHERE source='a'")
        changed=report_payload(self.client.get('/p/1/report?wave=W').text)['freitext']
        self.assertIn('Kurzname', {x['bezeichnung'] for x in changed['faelle']})
        self.assertTrue(public['faelle'])
        self.assertTrue(any(f['gedanken'] for f in public['faelle']))
        raw=json.dumps(public,ensure_ascii=False)
        for secret in (m['auftrag'],*m['quellen'],*m['baum'],*m['fragen']):
            self.assertNotIn(secret,raw)
        for f in public['faelle']:
            self.assertNotIn('beispiele',f)
            self.assertTrue(all('personen' not in a for a in f['aussagen']))
        result=self.client.post('/p/1/reports.zip?wave=W',data=dict(csrf=self.csrf,report_oe=next(k for k,r in self.bundle()['reports'].items() if r['label']=='Office')))
        self.assertEqual(result.status_code,200)
        with ZipFile(BytesIO(result.data)) as z:
            self.assertTrue(any(b'"format": 5' in z.read(n) for n in z.namelist()))
        from freetext_bu_review import load
        vid=review.split('/')[-1]
        self.assertTrue(all(x['bewertung']=='Positiv' for f in public['faelle']
                            for x in f['aussagen']+f['gedanken']))
        job_page=self.client.get(job)
        fields=dict(csrf=self.csrf,version=vid,revision=revision(job_page),
                    version_revision=re.search('name="version_revision" value="(.*?)"',job_page.text)[1])
        download=self.client.post(job,data=dict(fields,action='ratings_export'))
        self.assertEqual(download.status_code,200)
        with ZipFile(BytesIO(download.data)) as archive:
            task=read_json(archive.read('auftrag.json'))
            values=dict(task['uebernehmen'])
            self.assertTrue(values and set(values.values())=={'Positiv'})
            for name in task['pakete']:
                for key,row in read_json(archive.read('pakete/'+name)).items():
                    self.assertEqual(set(row),{'art','text'})
                    self.assertEqual(row['art'],'Zusammenfassung')
                    values[key]='Differenziert + Wunsch'
        def send(token,items):
            payload=BytesIO(encode(dict(kennung=token,bewertungen=items)))
            return self.client.post(job,data=dict(fields,action='ratings_import',file=(payload,'result.json')))
        for token,items in [('wrong',values),(task['kennung'],{}),(task['kennung'],dict.fromkeys(values,'Falsch'))]:
            self.assertEqual(send(token,items).status_code,400)
        self.assertEqual(send(task['kennung'],values).status_code,303)
        rated=report_payload(self.client.get('/p/1/report?wave=W').text)['freitext']
        self.assertTrue(all(x['bewertung']=='Positiv' for f in rated['faelle'] for x in f['aussagen']))
        self.assertTrue(all(x['bewertung']=='Differenziert + Wunsch' for f in rated['faelle'] for x in f['gedanken']))
        self.assertEqual(send(task['kennung'],values).status_code,400)
        with self.db as c:
            snap=json.loads(c.execute('SELECT snapshot FROM ft_jobs WHERE id=?',(m['auftrag'],)).fetchone()[0])
            rev=load(c,vid,snap)
            synthesis=next(iter(d['synthesen']))
            leaf=next(iter(rev.graph.leaves[synthesis]))
        for visibility,decision,expect in [('hide','unchanged',False),('show','protect',True)]:
            page=self.client.get(review)
            self.assertEqual(self.client.post(review,data=dict(action='edit',csrf=self.csrf,revision=revision(page),
                kind='statement',key=leaf,body='SCHUTZMARKER_SYNTHETISCH.',visibility=visibility,decision=decision)).status_code,303)
            with self.db as c:
                rev=load(c,vid,snap)
                self.assertEqual(rev.protected(synthesis),expect)
                self.assertEqual(rev.rating(leaf),'')
                from freetext_ratings import selection
                ids,rows,_=selection(rev)
                self.assertNotIn(leaf,ids.values())
                if expect:
                    self.assertNotIn(synthesis,ids.values())
                self.assertEqual(rev.body(synthesis),d['synthesen'][synthesis]['text'])
        report=self.client.get('/p/1/report?wave=W')
        self.assertNotIn('SCHUTZMARKER_SYNTHETISCH',report.text)
        self.assertIn('Prüfübersicht öffnen',self.client.get(job).text)


class ReconciliationTests(unittest.TestCase):
    def test_partial_reconciliation_progress(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from freetext_bottom_up import encode, progress
        m,d = fixture(12)
        initial(m,d)
        d['initial']['office/q'] = d['initial']['office/q'][:10]
        graph = Graph(m,d)
        first, second = graph.initial().items()
        d['abgleich'][first[0]] = dict(faelle=first[1],notiz='Einzelhinweis')
        d['abgleich'][second[0]] = dict(faelle=[],notiz='Offen')
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'pakete').mkdir()
            (folder/'pakete/Teil_001.json').write_bytes(encode(dict(frage='q',antworten=m['quellen'])))
            report = progress(folder,graph)
            self.assertEqual(report['schlussabgleich'],dict(gesamt=2,dokumentiert=1))
            self.assertEqual(report['technische_pruefung'],'ausstehend')

    def test_restoration_revision_and_deepest_common_scope(self):
        m,d=fixture(12,5)
        initial(m,d)
        d['initial']['office/q']=d['initial']['office/q'][:10]
        g=Graph(m,d)
        dropped=g.initial()
        self.assertEqual(len(dropped),2)
        omitted=sorted(dropped)
        self.assertEqual(g.deepest(omitted),['team'])
        d['abgleich']={sid:dict(faelle=cases,notiz='Wiederkehrendes Muster geprüft.')
                      for sid,cases in dropped.items()}
        d['muster']=[dict(aussagen=omitted,tiefste=g.deepest(omitted),notiz='Gemeinsamer Gedanke')]
        d['synthesen']['revision']=dict(fall='office/q',text='Gemeinsamer Gedanke.',kinder=omitted,
                                         phase='abgleich',vorgaenger=[])
        d['final']=deepcopy(d['initial'])
        d['final']['office/q']=d['final']['office/q'][:-1]+['revision']
        d['qualitaet']=dict(quellen=True,sprache=True,schutz=True,synthese=True)
        self.assertEqual(verify(d,m)['office/q']['gewichte']['revision'],2)
        d['muster'][0]['tiefste']=['office']
        with self.assertRaisesRegex(ValueError,'tiefste gemeinsame OE'):verify(d,m)

    def test_no_unnecessary_final_rewrite(self):
        m,d=fixture(4,5)
        initial(m,d)
        d['final']=deepcopy(d['initial'])
        d['synthesen']['new']=dict(fall='office/q',text='Neu.',kinder=['s0','s1'],
                                   phase='abgleich',vorgaenger=[])
        d['final']['office/q']=['new','s2','s3']
        d['qualitaet']=dict(quellen=True,sprache=True,schutz=True,synthese=True)
        with self.assertRaisesRegex(ValueError,'unbegründete Revision'):verify(d,m)
