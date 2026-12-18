"""AFM's shared office code must not be mistaken for a subordinate head."""
import json
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app, DEFAULT_MISSING
from core import respondent_dimensions
from freetext_scope import build, wave_input
from organisation import tree
from population import direct_invitations


class AfmLeadershipTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.client = create_app(self.root).test_client()
        self.entries = [dict(OE_Kürzel='520AL', Amt='AFM', Abteilung='AFM AL')]
        self.entries += [dict(OE_Kürzel=f'D{i}', Amt='AFM', Abteilung=f'D{i}') for i in range(6)]
        self.nodes = tree(self.entries)
        self.db = sqlite3.connect(self.root/'studio.sqlite3')
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        with self.db as c:
            c.execute("INSERT INTO projects(id,name,kind) VALUES(1,'Puls AFM','other')")
            for dim in ('Amt','Abteilung'):
                c.execute("INSERT INTO mappings(project,wave,dimension,source) VALUES(1,'*',?,?)",(dim,dim))
            for e in self.entries:
                c.execute('INSERT INTO organisation VALUES(?,?)',(e['OE_Kürzel'],json.dumps(e)))
                c.execute("INSERT INTO population_oe VALUES(1,'W',?,?)",(e['OE_Kürzel'],2 if e['OE_Kürzel']=='520AL' else 7))
            for dim,unit,total,heads in [('', '',44,1),('Amt','AFM',44,1),('Abteilung','AFM AL',2,1)]+[
                    ('Abteilung',f'D{i}',7,1) for i in range(6)]:
                c.execute("INSERT INTO grounds VALUES(1,'W',?,?,?)",(dim,unit,total))
                c.execute("INSERT INTO ground_leaders VALUES(1,'W',?,?,?)",(dim,unit,heads))
            c.execute("INSERT INTO questions(project,source,canonical,label,type,theme,missing) VALUES(1,'q','q','Q','scale','Thema','')")
            c.execute("INSERT INTO questions(project,source,canonical,label,type,theme,missing) VALUES(1,'t','t','T','text','Thema','')")
            self.add_person('head','AFM AL','1000','1')
            self.add_person('assistant','AFM AL','1010','4')
            for i in range(6):
                self.add_person(f'd{i}-head',f'D{i}','100','4')
                for j in range(6):
                    self.add_person(f'd{i}-{j}',f'D{i}','','4')

    def add_person(self, person, unit, role, value):
        raw = json.dumps(dict(Amt='AFM', Abteilung=unit, Kadertyp=role))
        for q, answer in [('q',value),('t','Rückmeldung')]:
            self.db.execute("INSERT INTO answers VALUES(1,'W',?,?,?,'2026-11-01',?)",(person,q,answer,raw))

    def test_head_excluded_from_office_and_team_but_assistant_stays(self):
        root = next(n for n in self.nodes if n['unit']=='AFM')
        page = self.client.get('/p/1/report?focus_wave=W&oe='+root['id'])
        self.assertEqual(page.status_code,200)
        payload=json.loads(re.search(rb'<script id="chart-data" type="application/json">(.*?)</script>',page.data,re.S)[1])
        card=payload['cards'][0]
        self.assertEqual(card['rows'][0]['n'],43)
        self.assertEqual(card['rows'][0]['mean'],4)
        team=next(r for r in card['children'] if r['unit']=='Führungsteam')
        self.assertEqual(team['n'],6)
        self.assertEqual(team['mean'],4)
        self.assertIn('43',page.text)
        sources, entries, invited, issues=wave_input(self.db,1,'W',DEFAULT_MISSING)
        self.assertEqual(issues,{})
        self.assertEqual(invited,{})
        office=next(iter(build(sources,'W',entries,invited,issues).values()))
        self.assertEqual(office['reports'][root['id']]['participants'],43)
        by_person={r['key'][1]:r['allowed'] for r in office['sources']}
        self.assertNotIn(root['id'],by_person['head'])
        # The assistant counts quantitatively but is a singleton text cohort.
        self.assertNotIn(root['id'],by_person['assistant'])

    def test_disagreeing_head_ground_is_not_silently_accepted(self):
        with self.db as c:
            c.execute("UPDATE ground_leaders SET total=0 WHERE unit='AFM AL'")
        _,issues=direct_invitations(self.db,1,'W',self.entries)
        self.assertIn((('Amt','AFM'),),issues)
        page=self.client.get('/p/1/results?focus_wave=W')
        self.assertIn('Leitungsanteile von Amt und Amtsleitungs-OE müssen übereinstimmen',page.text)
        self.assertIn('check_wave=W#direct-groups',page.text)

    def test_non_leadership_shared_path_is_not_reassigned(self):
        raw=dict(Amt='AFM',Abteilung='AFM AL')
        records=[dict(wave='W',feedback=str(i),raw=dict(raw,Kadertyp=role)) for i,role in enumerate(('1000','1010',''))]
        mappings=[dict(wave='*',dimension=d,source=d) for d in raw]
        dims=respondent_dimensions(records,mappings,[])
        self.assertEqual(dims['W','0'],{'Amt':'AFM'})
        self.assertEqual(dims['W','1'],raw)
        self.assertEqual(dims['W','2'],raw)
