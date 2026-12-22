from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from app import create_app, DEFAULT_MISSING
from core import heads_unit, oe_leaders
from freetext_scope import build, wave_input
from freetext_exchange import prepare
from freetext_rules import verify, encode


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.client = create_app(self.root).test_client()
        self.csrf = self.client.get('/session/csrf').json['csrf']
        self.db = self.enterContext(closing(sqlite3.connect(self.root/'studio.sqlite3')))
        self.db.row_factory = sqlite3.Row
        with self.db as c:
            c.execute("INSERT INTO projects(id,name,kind,min_n) VALUES(1,'Projekt','other',1)")
            for dim in ['Amt','Bereich','Team']:
                c.execute("INSERT INTO mappings(project,wave,dimension,source) VALUES(1,'*',?,?)",(dim,dim))
            for q in ['a','b','c']:
                c.execute("""INSERT INTO questions(project,source,canonical,label,type,missing)
                             VALUES(1,?,?,?,'text','')""",(q,q,q))
            self.add(5, 'A','T')
            self.add(5, 'A','')
            self.add(4, 'B','T')
            self.add(1, 'B','S')
            self.add(1, 'A','','1000')
            self.add(1, 'A','T','100')
            c.execute("UPDATE answers SET answer='' WHERE source='c' AND feedback='A-T-0-'")

    def add(self, n, area, team, role=''):
        for i in range(n):
            raw = dict(Amt='Office', Bereich=area, Team=team, Kadertyp=role, Question='Kommentar?')
            for q in 'abc':
                self.db.execute("INSERT INTO answers VALUES(1,'W',?,?,?,'2026-01-01',?)",
                                (f'{area}-{team}-{i}-{role}',q,'Text mail@example.org',json.dumps(raw)))

    def bundle(self):
        src, entries, invitations, issues = wave_input(self.db,1,'W',DEFAULT_MISSING)
        return next(iter(build(src,'W',entries,invitations,issues).values()))

    def test_migration_and_restore(self):
        with self.db as c:
            c.execute("""CREATE TABLE text_jobs(id,project,scope,wave,state,selection,fingerprint,records)""")
            c.execute("""INSERT INTO text_jobs(id,project,scope,wave,state,selection,fingerprint,records)
                         VALUES('old',1,'','W','approved','{}','ok','[]')""")
            c.execute('DROP TABLE ft_schema')
            for name, in c.execute("SELECT name FROM sqlite_master WHERE name LIKE 'ft_%' AND type='trigger'").fetchall():
                c.execute('DROP TRIGGER '+name)
            for name, in c.execute("SELECT name FROM sqlite_master WHERE name LIKE 'ft_%' AND type='table'").fetchall():
                c.execute('DROP TABLE '+name)
        create_app(self.root)
        create_app(self.root)
        backup, = (self.root/'backups').glob('vor-freitext*')
        with closing(sqlite3.connect(backup)) as prior:
            self.assertEqual(prior.execute('SELECT count(*) FROM answers').fetchone()[0],51)
            self.assertEqual(prior.execute("SELECT state FROM text_jobs").fetchone()[0],'approved')
        self.assertEqual(self.db.execute('SELECT state FROM text_jobs').fetchone()[0],'approved')
        self.assertEqual(self.db.execute('SELECT count(*) FROM ft_jobs').fetchone()[0],0)

    def test_project_reuse_does_not_inherit_job(self):
        with self.db as c:
            c.execute("INSERT INTO ft_jobs VALUES('a',1,'W','O',4,'a','b','{}','now')")
            c.execute('DELETE FROM projects')
            c.execute("INSERT INTO projects(id,name,kind) VALUES(1,'Neu','other')")
            self.assertIsNone(c.execute('SELECT project FROM ft_jobs').fetchone()[0])

    def test_fixed_production_threshold(self):
        page = self.client.get('/p/1/results?min_n=2')
        self.assertNotIn('name="min_n"', page.text)
        self.assertIn('Mindestfallzahl von 5',page.text)
        for arg in ['1','10','bad','']:
            response = self.client.get('/p/1/report?focus_wave=W&min_n='+arg)
            self.assertEqual(response.status_code,200)
            self.assertIn('Unter 5', response.text)

    def add_invitations(self):
        # A has six direct invitees, its own head and a team including the team head.
        with self.db as c:
            for code, team, n in [('dept','',7), ('team','T',6)]:
                row = dict(OE_Kürzel=code, Amt='Office', Bereich='A', Team=team)
                c.execute('INSERT INTO organisation VALUES(?,?)',(code,json.dumps(row)))
                c.execute("INSERT INTO population_oe VALUES(1,'W',?,?)",(code,n))
            c.execute("INSERT INTO grounds VALUES(1,'W','Bereich','A',13)")
            c.execute("INSERT INTO grounds VALUES(1,'W','Team','T',6)")
            c.execute("INSERT INTO ground_leaders VALUES(1,'W','Bereich','A',1)")
            c.execute("INSERT INTO ground_leaders VALUES(1,'W','Team','T',1)")

    def test_exact_paths_direct_support_and_original_question(self):
        self.add_invitations()
        group = self.bundle()
        units = {u['label']:k for k,u in group['reports'].items()}
        area = units['Office / A']
        virtual = units['Office / A / Direkt unterstellte Mitarbeitende']
        team = units['Office / A / T']
        self.assertEqual(group['reports'][virtual]['participants'],5)
        self.assertEqual(group['reports'][area]['participants'],11)
        self.assertEqual(group['reports'][team]['participants'],5)
        self.assertNotIn('Office / B / T',units)
        rows = {(r['key'][1],r['key'][2]):r['allowed'] for r in group['sources']}
        self.assertIn(virtual,rows['A--0-','a'])
        self.assertNotIn(virtual,rows['A-T-1-','a'])
        self.assertNotIn(area,rows['A--0-1000','a'])
        self.assertNotIn(team,rows['A-T-0-100','a'])
        self.assertIn(team,rows['A-T-1-','a'])
        self.assertIn(team,rows['A-T-1-','c'])
        self.assertIn(area,rows['A-T-1-','c'])
        self.assertEqual(rows['B-T-0-','a'][units['Office / B']],'ad hoc')

    def test_pool_moves_as_one_group_and_restricted_audience_counts_empty_slots(self):
        def origins():
            group=self.bundle()
            units={key:u['label'] for key,u in group['reports'].items()}
            return [{units[k]:o for k,o in row['allowed'].items()} for row in group['sources']
                    if row['canonical']=='b' and row['key'][1].startswith('B-')]
        all_rows=origins()
        self.assertEqual(len(all_rows),5)
        self.assertTrue(all(row['Office / B']=='ad hoc' and row['Office']=='B' for row in all_rows))
        self.db.execute("UPDATE answers SET answer='' WHERE source='b' AND feedback LIKE 'B-%' AND feedback!='B-T-0-'")
        self.assertEqual(origins()[0]['Office'],'B')
        self.db.execute("DELETE FROM answers WHERE source='b' AND feedback='B-S-0-'")
        self.assertEqual(origins()[0]['Office'],'ad hoc')

    def test_one_text_is_enough_for_five_participants_including_direct_groups(self):
        from freetext_bu_exchange import prepare as prepare_v5
        self.add_invitations()
        self.db.execute("""UPDATE answers SET answer='' WHERE source='c'
                           AND feedback NOT IN ('A-T-1-', 'A--0-', 'B-T-0-')""")
        group = self.bundle()
        snapshot = prepare_v5(group)
        self.assertEqual(snapshot['manifest']['min_personen'], 2)
        scopes = snapshot['scopes']
        units = {u['label']: scopes[k] for k, u in group['reports'].items()}
        origins = {row['key'][1]: snapshot['manifest']['quellen'][ref]['berichte']
                   for ref, row in snapshot['sources'].items() if row['key'][2] == 'c'}
        self.assertEqual(set(origins), {'A-T-1-', 'A--0-', 'B-T-0-'})
        direct = units['Office / A / Direkt unterstellte Mitarbeitende']
        team = units['Office / A / T']
        self.assertIn(direct, origins['A--0-'])
        self.assertNotIn(team, origins['A--0-'])
        self.assertIn(team, origins['A-T-1-'])
        self.assertNotIn(direct, origins['A-T-1-'])
        self.assertNotIn('Office / B / T', units)
        self.assertEqual(origins['B-T-0-'][units['Office / B']], 'ad hoc')

    def test_virtual_group_exists_before_any_response_and_is_never_an_export_scope_below_five(self):
        before = self.bundle()
        self.assertFalse(before['direct_groups'])
        self.assertFalse(any(row['virtual'] for row in before['reports'].values()))
        self.add_invitations()
        group = self.bundle()
        self.assertNotEqual(group['scope_hash'],before['scope_hash'])
        direct, = group['direct_groups']
        self.assertEqual((direct['invited'],direct['participants']),(6,5))
        self.assertAlmostEqual(direct['rate'],500/6)
        self.assertIn(direct['id'],group['reports'])
        self.assertIn('83 %', self.client.get('/p/1/freitext').text)
        for remaining in (4,0):
            with self.db as c:
                c.execute("DELETE FROM answers WHERE feedback LIKE 'A--_-' AND substr(feedback,4,1)>=?",
                          (str(remaining),))
            small = self.bundle()
            entry, = small['direct_groups']
            self.assertEqual(entry['invited'],6)
            self.assertIsNone(entry['participants'])
            self.assertIsNone(entry['rate'])
            self.assertNotIn(entry['id'],small['reports'])
            self.assertNotIn(entry['id'],prepare(small)['scopes'])
            page = self.client.get('/p/1/freitext')
            self.assertEqual(page.status_code,200)
            self.assertIn('n &lt; 5',page.text)
            self.assertNotIn('83 %',page.text)
        with self.db as c:
            c.execute('DELETE FROM answers')
        page = self.client.get('/p/1/grounds')
        self.assertIn('Office / A</td><td>6</td>',page.text)

    def test_manual_grounds_use_children_including_heads_and_fail_closed(self):
        self.add_invitations()
        with self.db as c:
            c.execute('DELETE FROM population_oe')
            c.execute("INSERT INTO grounds VALUES(1,'Other','Bereich','A',99)")
        entry, = self.bundle()['direct_groups']
        self.assertEqual(entry['invited'],6)
        with self.db as c:
            c.execute("DELETE FROM grounds WHERE dimension='Team'")
        self.assertFalse(self.bundle()['direct_groups'])
        self.assertTrue(self.bundle()['issues'])

    def test_missing_own_heads_and_overfull_groups_have_no_rate(self):
        self.add_invitations()
        with self.db as c:
            c.execute("DELETE FROM ground_leaders WHERE dimension='Bereich'")
        missing = self.bundle()
        self.assertFalse(missing['direct_groups'])
        self.assertTrue(missing['issues'])
        with self.db as c:
            c.execute("INSERT INTO ground_leaders VALUES(1,'W','Bereich','A',3)")
        group = self.bundle()
        entry, = group['direct_groups']
        self.assertTrue(entry['inconsistent'])
        self.assertIsNone(entry['rate'])
        self.assertNotIn(entry['id'],group['reports'])

    def test_conflicting_population_and_leadership_is_flagged(self):
        self.add_invitations()
        with self.db as c:
            c.execute("UPDATE population_oe SET total=0 WHERE code='dept'")
            c.execute("UPDATE grounds SET total=6 WHERE dimension='Bereich'")
        group = self.bundle()
        self.assertFalse(group['direct_groups'])
        self.assertIn('Leitungsanteil',group['issues'][0][1])

    def test_support_with_own_path_does_not_create_second_group(self):
        self.add_invitations()
        with self.db as c:
            c.execute("INSERT INTO organisation VALUES('support',?)",
                      (json.dumps(dict(OE_Kürzel='support',Amt='Office',Bereich='A',Team='Support')),))
            c.execute("UPDATE population_oe SET total=1 WHERE code='dept'")
            c.execute("INSERT INTO population_oe VALUES(1,'W','support',6)")
            c.execute("INSERT INTO grounds VALUES(1,'W','Team','Support',6)")
            c.execute("UPDATE answers SET raw=json_set(raw,'$.Team','Support') WHERE feedback LIKE 'A--_-'")
        group = self.bundle()
        self.assertFalse(group['direct_groups'])
        self.assertEqual(sum(u['label'].endswith(' / Support') for u in group['reports'].values()),1)

    def test_cadre_normalization(self):
        for field in ['Kadertyp','Kadertyp (subject)']:
            for code in ['100','1000','110','120','1010','']:
                raw = {field:code, 'Kaderstufe (subject)':'1000','Amt':'O'}
                row = dict(raw=raw,wave='W',feedback='P')
                expected = code in ('100','1000')
                self.assertEqual(heads_unit(raw),expected)
                self.assertEqual(bool(oe_leaders([row],[dict(wave='*',dimension='Amt',source='Amt')],
                                                  path=[('Amt','O')])),expected)
                self.assertEqual(raw[field],code)

    def test_typed_cases_block_sensitive_and_count_people(self):
        snapshot = prepare(self.bundle())
        m = snapshot['manifest']
        refs = [ref for ref,r in snapshot['sources'].items() if r['key'][1]=='A-T-1-']
        target = snapshot['questions']['a']
        item = dict(art='Wunsch',text='Weniger Kontrolle',ziel=target,unterthema='',
                    fuehrung='',quellen=refs,pruefung='',grund='')
        data = dict(version=4,auftrag=m['auftrag'],ausgelassen={k:'leer' for k in m['quellen'] if k not in refs},
                    sensible_quellen={},themen={},aussagen={'X':item},zusammenfassungen={})
        totals,_ = verify(data,m)
        for row in totals.values():
            self.assertEqual(row,dict(personen=1,aussagen={'X':1}))
        data['sensible_quellen'] = {ref:'sensibel' for ref in refs}
        self.assertEqual(verify(data,m)[0],{})
        data['sensible_quellen'] = {}
        item.update(pruefung='sensibel',grund='Risiko')
        self.assertEqual(verify(data,m)[0],{})

    def test_cross_question_threshold_and_distinct_people(self):
        manifest = dict(auftrag='job', fragen={'a':'Frage A','b':'Frage B'}, quellen={
            'q1':dict(person='same',frage='a',berichte=['top','team']),
            'q2':dict(person='same',frage='b',berichte=['top']),
            'q3':dict(person='other',frage='b',berichte=['top'])})
        data = dict(version=4,auftrag='job',ausgelassen={},sensible_quellen={},
                    themen={'T':dict(titel='Neu',ziel=''), 'U':dict(titel='Gruppe',ziel='T')},
                    aussagen={},zusammenfassungen={})
        for n in range(17):
            refs = ['q1','q2'] if n==0 else ['q1'] if n < 16 else ['q3']
            data['aussagen'][str(n)] = dict(text=f'Gedanke {n}',art='Rückmeldung',
                    unterthema='U' if n<7 else '',ziel='T',fuehrung='',quellen=refs,pruefung='',grund='')
        totals, pending = verify(data,manifest,False)
        self.assertEqual(pending,['top/T'])
        self.assertEqual(totals['top/T']['personen'],2)
        self.assertEqual(totals['top/T']['aussagen']['0'],1)
        self.assertEqual(len(totals['team/T']['aussagen']),16)
        with self.assertRaisesRegex(ValueError,'fehlen'):
            verify(data,manifest)
        summary = dict(gedanken=[dict(text='Überblick',aussagen=list(data['aussagen'])[:6])],
                       beispiele=['0','9','16'])
        data['zusammenfassungen']['top/T'] = summary
        verify(data,manifest)
        summary['gedanken'][0]['aussagen'].append('unknown')
        with self.assertRaisesRegex(ValueError,'unzulässige Aussage'):
            verify(data,manifest)
        summary['gedanken'][0]['aussagen'].pop()
        data['sensible_quellen']['q3']='gesperrt'
        with self.assertRaisesRegex(ValueError,'unzulässige Zusammenfassung'):
            verify(data,manifest)
        data['zusammenfassungen'].clear()
        totals,pending = verify(data,manifest)
        self.assertEqual(pending,[])
        self.assertEqual(totals['top/T'],totals['team/T'])

    def test_real_zip_cli_and_atomic_import(self):
        url = '/p/1/freitext?focus_wave=W'
        page = self.client.get(url)
        self.assertEqual(page.status_code,200)
        from text_analysis import digest
        office = digest((('Amt','Office'),))
        # Historical format-4 fixture: no new legacy job via the UI.
        group = self.bundle()
        snapshot = prepare(group)
        snapshot.update(size='standard',frozen=False)
        jid=snapshot['manifest']['auftrag']
        with self.db as c:
            c.execute('INSERT INTO ft_jobs(id,project,wave,office,format,content_hash,scope_hash,snapshot) VALUES(?,1,?,?,?,?,?,?)',
                      (jid,'W',office,4,group['content_hash'],group['scope_hash'],json.dumps(snapshot)))
        job_url = '/p/1/freitext/'+jid
        page = self.client.get(job_url)
        form = dict(re.findall(r'<textarea name="(.*?)" rows="\d+">(.*?)</textarea>',page.text))
        form.update(csrf=self.csrf,action='download',revision=re.search('name="revision" value="(.*?)"',page.text)[1])
        response = self.client.post(job_url,data=form)
        self.assertEqual(response.status_code,200)
        folder = self.root/'offline'
        with ZipFile(BytesIO(response.data)) as archive:
            for name in archive.namelist():
                if name.endswith('.json'):
                    content = archive.read(name).decode()
                    for secret in ['Office','A-T-','mail@example.org','Kadertyp']:
                        self.assertNotIn(secret,content)
            archive.extractall(folder)
        frozen = self.client.get(job_url)
        self.assertIn('SPRACHREGELN.md', frozen.text)
        revision = re.search('name="revision" value="(.*?)"',frozen.text)[1]
        again = self.client.post(job_url,data=dict(csrf=self.csrf,action='download',revision=revision))
        self.assertEqual(again.status_code,200)
        with ZipFile(BytesIO(again.data)) as archive:
            self.assertEqual(archive.read('auftrag.json'),(folder/'auftrag.json').read_bytes())
            self.assertIn('SPRACHREGELN.md',archive.namelist())
        def run(*args):
            subprocess.run([sys.executable,'pruefen.py',*args],cwd=folder,check=True,capture_output=True)
        run('zwischenstand','--weiter','Teil 2')
        with ZipFile(folder/'Zwischenstand.zip') as archive:
            self.assertEqual(archive.read('WEITER.txt'),b'Teil 2')
        data = json.loads((folder/'analyse.json').read_bytes())
        m = json.loads((folder/'auftrag.json').read_bytes())
        refs = list(m['quellen'])
        target = next(iter(m['fragen']))
        data['aussagen'] = {str(i):dict(art='Vorschlag',text=f'Idee {i}',ziel=target,
                           unterthema='',fuehrung='',quellen=[ref],pruefung='',grund='')
                           for i, ref in enumerate(refs)}
        def write():
            (folder/'analyse.json').write_bytes(encode(data))
        write()
        run('faelle')
        pending = json.loads((folder/'faelle/offen.json').read_bytes())
        self.assertTrue(pending)
        for name in pending:
            scope = name.split('/')[0]
            keys = [str(i) for i,r in enumerate(refs) if scope in m['quellen'][r]['berichte']]
            data['zusammenfassungen'][name] = dict(beispiele=keys[:3],
                                     gedanken=[dict(text='Ideen',aussagen=keys[:6])])
        write()
        run('abschliessen')
        archive = (folder/'Ergebnis.zip').read_bytes()
        def upload(raw):
            return self.client.post(job_url,data=dict(csrf=self.csrf,action='import',
                                    file=(BytesIO(raw),'Ergebnis.zip')))
        self.assertIn('Auswertung importiert', self._follow(upload(archive)))
        with self.db as c:
            c.execute("UPDATE ft_statements SET body='HR' WHERE id='0'")
        self.assertIn('Diese Auswertung ist bereits vorhanden',self._follow(upload(archive)))
        self.assertEqual(self.db.execute("SELECT body FROM ft_statements WHERE id='0'").fetchone()[0],'HR')
        self.assertEqual(upload(b'bad').status_code,400)
        def corrupt():
            buf = BytesIO()
            with ZipFile(buf,'w') as z:
                z.writestr('analyse.json',encode(data))
                z.writestr('zahlen.json','{}')
            return upload(buf.getvalue())
        self.assertIn('Fallzahlen',corrupt().text)
        data['aussagen']['0']['quellen'].append('unknown')
        self.assertIn('unbekannte Quelle unknown',corrupt().text)
        self.assertEqual(self.db.execute('SELECT count(*) FROM ft_versions').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM ft_active').fetchone()[0],0)
        with self.db as c:
            c.execute("UPDATE answers SET raw=json_set(raw,'$.Bereich','B') WHERE feedback='A-T-0-'")
        self.assertIn('Veraltete Zuordnung', upload(archive).text)

    def _follow(self,response):
        self.assertEqual(response.status_code,302,response.text[:250])
        return self.client.get(response.location).text
