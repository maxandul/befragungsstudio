import io
import json
import re
import zipfile
from unittest import TestCase

import test_freetext as fixture
from participation import protect_participation
from organisation import tree


class VirtualReportTests(TestCase):
    setUp = fixture.AnalysisTests.setUp
    add = fixture.AnalysisTests.add
    add_invitations = fixture.AnalysisTests.add_invitations
    bundle = fixture.AnalysisTests.bundle

    def setup_scale(self):
        self.add_invitations()
        with self.db as c:
            c.execute("""INSERT INTO questions(project,source,canonical,label,type,missing)
                         VALUES(1,'scale','scale','Skala','scale','')""")
            c.execute("""INSERT INTO answers SELECT project,wave,feedback,'scale',
                         CASE WHEN json_extract(raw,'$.Team')='' THEN '5' ELSE '1' END,date,raw
                         FROM answers WHERE source='a'""")
        areas={r['label']:u for u,r in self.bundle()['reports'].items()}
        return areas['Office / A'],areas['Office / A / Direkt unterstellte Mitarbeitende']

    def report(self,unit):
        page=self.client.get('/p/1/report',query_string=dict(focus_wave='W',oe=unit,download=1))
        self.assertEqual(page.status_code,200)
        data=json.loads(re.search(r'<script id="chart-data" type="application/json">(.*?)</script>',page.text,re.S)[1])
        return page,data

    def test_direct_scope_and_package_are_exact_and_separate(self):
        area,direct=self.setup_scale()
        page, data=self.report(direct)
        row=data['cards'][0]['rows'][-1]
        self.assertEqual((row['n'],row['mean']),(5,5))
        self.assertEqual(data['cards'][0]['children'],[])
        self.assertEqual(data['participation']['current'],['5','6','83.3 %'])
        self.assertEqual(data['participation']['children'],[])
        self.assertEqual(data['cards'][0]['comparisons'][0]['rows'][-1]['n'],11)
        self.assertIn(direct,self.client.get('/p/1/results?focus_wave=W').text)
        response=self.client.post('/p/1/reports.zip?focus_wave=W&oe='+area,
                              data={'csrf':self.csrf,'report_oe':[direct]})
        self.assertEqual(response.status_code,200)
        with zipfile.ZipFile(io.BytesIO(response.data)) as z:
            name,=z.namelist()
            self.assertIn('A – Direkt unterstellte Mitarbeitende',name)
            self.assertEqual(z.read(name),page.data)
        self.assertEqual(self.client.post('/p/1/reports.zip?focus_wave=W&oe='+direct,
                     data={'csrf':self.csrf,'report_oe':[area]}).status_code,400)

    def test_no_direct_export_for_four_or_inconsistent_or_empty(self):
        area,direct=self.setup_scale()
        with self.db as c:
            c.execute("DELETE FROM answers WHERE feedback='A--0-'")
        self.assertNotIn(direct,self.client.get('/p/1/results?focus_wave=W').text)
        self.assertEqual(self.client.get('/p/1/report?focus_wave=W&oe='+direct).status_code,400)
        page,data=self.report(area)
        self.assertTrue(any(r[:2]==['Direkt unterstellte Mitarbeitende','Unter 5'] for r in data['participation']['children']))
        with self.db as c:
            c.execute("DELETE FROM answers WHERE feedback LIKE 'A--_-'")
        self.assertEqual(self.client.get('/p/1/report?focus_wave=W&oe='+direct).status_code,400)

    def test_incomplete_migrated_population_does_not_fallback(self):
        area,direct=self.setup_scale()
        with self.db as c:
            c.execute("DELETE FROM population_oe WHERE code='dept'")
            c.execute("INSERT INTO population_snapshots(project,wave,source,source_hash,details) VALUES(1,'W','fixture','x',?)",
                      (json.dumps({'total':13}),))
        self.assertNotIn(direct,self.client.get('/p/1/results?focus_wave=W').text)
        self.assertEqual(self.client.get('/p/1/report?focus_wave=W&oe='+direct).status_code,400)


class ParticipationProtectionTests(TestCase):
    def test_single_small_residual_needs_complementary_suppression(self):
        parent=[dict(wave='W',n=13,total=18,rate=100*13/18)]
        children=[dict(unit='A',n=7,total=8,rate=87.5),
                  dict(unit='B',n=5,total=7,rate=500/7),
                  dict(unit='Direct',n=None,total=3,rate=None)]
        rates,rows,hidden=protect_participation(parent,children,'W',5)
        self.assertEqual(hidden,{'B'})
        self.assertTrue(rows[1]['complementary'])
        self.assertIsNone(rows[1]['n'])
        self.assertIsNone(rows[1]['total'])
        self.assertIsNone(rows[1]['rate'])
        self.assertIsNone(rows[2]['total'])
        self.assertEqual(rates[0]['n'],13)
