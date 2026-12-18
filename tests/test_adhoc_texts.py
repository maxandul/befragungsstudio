import json
import sqlite3
import unittest

import test_oe_reports as report_fixture
from report_text_privacy import TextDisclosure


class AdHocTextTests(unittest.TestCase):
    setUp=report_fixture.OrganisationReportTests.setUp
    db=report_fixture.OrganisationReportTests.db
    payload=report_fixture.OrganisationReportTests.payload
    node=report_fixture.OrganisationReportTests.node

    def sources(self):
        with self.db() as c:
            c.row_factory=sqlite3.Row
            records=[dict(r) for r in c.execute('SELECT * FROM answers')]
            for r in records:r['raw']=json.loads(r['raw'])
            questions={r['source']:dict(r) for r in c.execute('SELECT * FROM questions')}
            mappings=[dict(r) for r in c.execute('SELECT * FROM mappings')]
        return records,questions,mappings,[],[],set()

    def test_raw_cohort_never_appears_in_quantitative_reports(self):
        before,payload_before=self.payload('min_n=5')
        self.assertNotIn('<td>ad hoc (Freitext)</td>',before.text)
        for suffix in ('','&include_children=0','&download=1&print_mode=full'):
            report,payload=self.payload('min_n=5&include_texts=1'+suffix)
            self.assertEqual(payload['cards'],payload_before['cards'])
            self.assertNotIn('Vertraulicher Text',report.text)
            self.assertNotIn('<summary>A <span',report.text)
            self.assertNotIn('<summary>B <span',report.text)
            for card in payload['cards']:
                self.assertNotIn('ad hoc',[r['unit'] for r in card['children']])
        # A scope below the threshold must not inherit the parent's larger cohort.
        report,_=self.payload('min_n=5&include_texts=1&oe='+self.node('Bereich','A')['id'])
        self.assertNotIn('<td>ad hoc (Freitext)</td>',report.text)
        self.assertNotIn('Vertraulicher Text',report.text)

    def test_participation_basis_includes_non_writers_and_never_crosses_waves(self):
        with self.db() as c:
            # C is a sufficiently large ordinary unit, outside the ad hoc cohort.
            c.execute('INSERT INTO organisation VALUES(?,?)',('c',json.dumps(dict(OE_Kürzel='c',Amt='AFA',Bereich='C'))))
            for i in range(5):
                raw=json.dumps(dict(Amt='AFA',Bereich='C'))
                for source,answer in [('q','3'),('txt','Grosse Einheit '+str(i))]:
                    c.execute("INSERT INTO answers VALUES(1,'2026',?,?,?,'2026-10-01',?)",('C'+str(i),source,answer,raw))
            c.execute("UPDATE answers SET answer='' WHERE wave='2026' AND source='txt' AND feedback IN ('1','2','3','4')")
        def size():
            disclosure=TextDisclosure(self.sources(),'2026',5,[],True,scope=[('Amt','AFA')])
            return len(disclosure.adhoc_people)
        self.assertEqual(size(),5)
        with self.db() as c:
            c.execute("UPDATE answers SET answer='' WHERE wave='2026' AND source='txt' AND feedback='0'")
        self.assertEqual(size(),5)
        report,_=self.payload('min_n=5&include_texts=1')
        self.assertNotIn('Vertraulicher Text',report.text)
        self.assertNotIn('<td>ad hoc (Freitext)</td>',report.text)
        with self.db() as c:
            c.execute("DELETE FROM answers WHERE wave='2026' AND feedback='4'")
        report,_=self.payload('min_n=5&include_texts=1')
        self.assertNotIn('Vertraulicher Text',report.text)
        self.assertEqual(size(),0)
        self.assertNotIn('<td>ad hoc (Freitext)</td>',report.text)

    def test_direct_parent_residual_joins_the_same_fixed_cohort(self):
        with self.db() as c:
            raw=json.dumps(dict(Amt='AFA'))
            for source,answer in [('q','3'),('txt','Privater Resthinweis')]:
                c.execute("INSERT INTO answers VALUES(1,'2026','direct',?,?,'2026-10-01',?)",(source,answer,raw))
        report,_=self.payload('min_n=5&include_texts=1')
        self.assertNotIn('Vertraulicher Text',report.text)
        self.assertNotIn('Privater Resthinweis',report.text)
        disclosure=TextDisclosure(self.sources(),'2026',5,[],True,scope=[('Amt','AFA')])
        self.assertEqual(disclosure.summarise({('2026','direct')}),dict(origins=['ad hoc']))
        combined=disclosure.summarise(disclosure.adhoc_people|{('2026','direct')},bundled=True)
        self.assertEqual(combined,dict(origins=['ad hoc']))
        for area in ('A','B'):
            lower,_=self.payload('min_n=5&include_texts=1&oe='+self.node('Bereich',area)['id'])
            self.assertNotIn('Privater Resthinweis',lower.text)
            self.assertNotIn('Vertraulicher Text',lower.text)
