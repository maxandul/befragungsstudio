import io
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import unittest
import zipfile

from app import create_app
from report_themes import topic_overviews


class OverviewGroupTests(unittest.TestCase):
    def test_groups_preserve_scale_boundaries_and_unassigned_questions(self):
        def card(key, maximum=5):
            return dict(canonical=key, theme='Kultur', rows=[dict(type='scale', minimum=1, maximum=maximum)])
        cards=[card('team'),card('feedback'),card('exchange'),card('errors'),
               card('external'),card('integrity'),card('other'),card('team10',10)]
        definitions=[dict(theme='Kultur',title='Zusammenarbeit',questions=['team','exchange','external','team10']),
                     dict(theme='Kultur',title='Umgang',questions=['feedback','errors','integrity'])]
        groups=topic_overviews(cards,'2026',overview_groups=definitions)
        self.assertEqual([g['indices'] for g in groups],[[0,2,4],[1,3,5],[6],[7]])
        self.assertEqual([g['title'] for g in groups],['Zusammenarbeit','Umgang','','Zusammenarbeit'])
        self.assertEqual(sorted(i for g in groups for i in g['indices']),list(range(8)))
        self.assertEqual([g['indices'] for g in topic_overviews(cards,'2026')],[[0,1,2,3,4],[5,6],[7]])

    def test_html_download_and_package_include_groups_and_multiple_choice(self):
        from small_samples import small_samples
        small_samples(self, 5)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);client=create_app(root).test_client()
            groups=[dict(theme='01 Zusammenarbeit und Kultur',title='Zusammenarbeit und Vernetzung',questions=['team','exchange','external']),
                    dict(theme='01 Zusammenarbeit und Kultur',title='Kultur und Umgang',questions=['feedback','errors','integrity'])]
            with sqlite3.connect(root/'studio.sqlite3') as c:
                c.execute('INSERT INTO projects(id,name,kind,config) VALUES(1,?,?,?)',('Test','echonovum',json.dumps(dict(overview_groups=groups))))
                for index,key in enumerate(['team','feedback','errors','integrity','exchange','external']):
                    c.execute('INSERT INTO questions(project,source,canonical,label,type,theme,sort_order) VALUES(1,?,?,?,?,?,?)',
                              (key,key,key,'scale','01 Zusammenarbeit und Kultur',index*10))
                for key,include in [('old',0),('strength',1),('improve',1)]:
                    c.execute('INSERT INTO questions(project,source,canonical,label,type,theme,options,include) VALUES(1,?,?,?,?,?,?,?)',
                              (key,key,key,'choice_multiple','02 Führung','Vertrauen\nKlarheit, Ziele und Erwartungen',include))
                for person in range(6):
                    for key in ['team','feedback','errors','integrity','exchange','external','improve','old' if person<3 else 'strength']:
                        answer='4' if key not in ['improve','old','strength'] else 'Vertrauen, Klarheit, Ziele und Erwartungen'
                        c.execute('INSERT INTO answers VALUES(1,?,?,?,?,?,?)',('2026',str(person),key,answer,'2026-11-01',json.dumps({'Amt (subject)':'Testamt'})))
                c.execute("INSERT INTO mappings(project,wave,dimension,source) VALUES(1,'2026','Amt','Amt (subject)')")
            response=client.get('/p/1/report?focus_wave=2026&min_n=1&download=1')
            self.assertEqual(response.status_code,200)
            payload=json.loads(re.search(rb'<script id="chart-data" type="application/json">(.*?)</script>',response.data,re.S).group(1))
            by_key={card['canonical']:card for card in payload['cards']}
            self.assertNotIn('old',by_key)
            self.assertEqual(by_key['strength']['rows'][0]['n'],3)
            self.assertEqual(by_key['improve']['rows'][0]['n'],6)
            self.assertEqual(by_key['strength']['rows'][0]['counts']['Klarheit, Ziele und Erwartungen'],3)
            self.assertEqual(by_key['strength']['rows'][0]['invalid'],0)
            self.assertEqual([o['title'] for o in payload['overviews']],['Zusammenarbeit und Vernetzung','Kultur und Umgang'])
            self.assertEqual([len(o['indices']) for o in payload['overviews']],[3,3])
            for title in ['Zusammenarbeit und Vernetzung','Kultur und Umgang']:
                self.assertIn(('<h3>'+title+'</h3>').encode(),response.data)
            self.assertNotIn(b'Teil 2/2',response.data)
            # The same report builder supplies bulk HTML downloads.
            from organisation import tree
            node=next(n for n in tree([{'Amt':'Testamt'}]) if n['dimension']=='Amt')
            client.get('/p/1/')
            with client.session_transaction() as session:token=session['csrf']
            package=client.post('/p/1/reports.zip?focus_wave=2026&min_n=1',data={'csrf':token,'report_oe':node['id']})
            self.assertEqual(package.status_code,200)
            with zipfile.ZipFile(io.BytesIO(package.data)) as archive:
                self.assertEqual(len(archive.namelist()),1)
                html=archive.read(archive.namelist()[0])
                self.assertIn(b'<h3>Zusammenarbeit und Vernetzung</h3>',html)
                self.assertIn(b'Klarheit, Ziele und Erwartungen',html)
