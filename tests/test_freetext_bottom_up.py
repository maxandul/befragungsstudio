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
        d['synthesen']['x']=dict(fall='office/q',text=' '.join(['Wort']*23),kinder=['s0','s1'])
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
        d['synthesen']['x']=dict(fall='office/q',text='Kurz.',kinder=['s0','s1','s2'])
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
        d['synthesen']['x']=dict(fall='office/q',text='Kurz.',kinder=['s0','s1','s2'])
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
        d['synthesen']['x']=dict(fall='office/q',text='Kurz.',kinder=['s0','s1'])
        with self.assertRaisesRegex(ValueError,'gesperrte'): Graph(m,d)


class ExchangeTests(unittest.TestCase):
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
        payload = exchange.export(snapshot)
        with tempfile.TemporaryDirectory() as root, ZipFile(BytesIO(payload)) as archive:
            root = Path(root)
            self.assertNotIn(b'PRIVATE_PERSON',archive.read('auftrag.json'))
            archive.extractall(root)
            manifest = read_json((root/'auftrag.json').read_bytes())
            ref, = manifest['quellen']
            scope, = manifest['baum']
            q, = manifest['fragen']
            data=read_json((root/'analyse.json').read_bytes())
            data['aussagen']['A']=dict(quelle=ref,text='Gut.',art='Rückmeldung',fuehrung='',pruefung='',grund='')
            (root/'analyse.json').write_bytes(encode(data))
            def cli(*args):
                subprocess.run([sys.executable,str(root/'pruefen.py'),*args],check=True,capture_output=True)
            cli('einfrieren'); cli('faelle')
            cli('zwischenstand','--weiter','Fall bearbeiten')
            with ZipFile(root/'Zwischenstand.zip') as interim:
                self.assertIn('WEITER.txt',interim.namelist())
                self.assertEqual(interim.read('analyse.json'),(root/'analyse.json').read_bytes())
            data=read_json((root/'analyse.json').read_bytes())
            data['initial']={scope+'/'+q:['A']}
            (root/'analyse.json').write_bytes(encode(data))
            cli('abgleich')
            data['final']=deepcopy(data['initial'])
            data['qualitaet']=dict(quellen=True,sprache=True,schutz=True,synthese=True)
            (root/'analyse.json').write_bytes(encode(data))
            cli('kontrollieren'); cli('abschliessen')
            result=(root/'Ergebnis.zip').read_bytes()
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
