import io
import json
import re
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import shutil
import subprocess
from pathlib import Path

from app import create_app, DEFAULT_MISSING
from core import aggregate
from organisation import tree
from report_themes import topic_overviews


class OrganisationReportTests(unittest.TestCase):
    def setUp(self):
        from small_samples import small_samples
        small_samples(self, 2)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.client=create_app(self.root).test_client()
        self.entries=[dict(OE_Kürzel='a',Amt='AFA',Bereich='A',Team='Gleich'),
                      dict(OE_Kürzel='b',Amt='AFA',Bereich='B',Team='Gleich')]
        self.nodes=tree(self.entries)
        with self.db() as c:
            c.execute("INSERT INTO projects(id,name,kind,min_n) VALUES(1,'Puls AFA','echonovum',2)")
            for e in self.entries:
                c.execute('INSERT INTO organisation VALUES(?,?)',(e['OE_Kürzel'],json.dumps(e)))
            for dimension in ['Amt','Bereich','Team']:
                c.execute("INSERT INTO mappings(project,wave,dimension,source) VALUES(1,'*',?,?)",(dimension,dimension))
            for source,typ in [('q','scale'),('txt','text')]:
                c.execute('INSERT INTO questions(project,source,canonical,label,type,theme,missing) VALUES(1,?,?,?,?,?,?)',
                          (source,source,source,typ,'Thema',DEFAULT_MISSING))
            for wave in ['2024','2026']:
                for i,(area,value) in enumerate([('A','1'),('A','1'),('B','5'),('B','5'),('B','5')]):
                    raw=dict(Amt='AFA',Bereich=area,Team='Gleich',Question='Vollständiger Fragewortlaut',**{'Survey ID':'2330'})
                    for source,answer in [('q',value),('txt','Vertraulicher Text '+str(i))]:
                        c.execute('INSERT INTO answers VALUES(1,?,?,?,?,?,?)',
                                  (wave,str(i),source,answer,wave+'-10-01',json.dumps(raw)))
                for d,u,total in [('', '',5),('Amt','AFA',5),('Bereich','A',2),('Bereich','B',3),('Team','Gleich',5)]:
                    c.execute('INSERT INTO grounds VALUES(1,?,?,?,?)',(wave,d,u,total))
        self.csrf=self.client.get('/session/csrf').json['csrf']

    def db(self):
        return sqlite3.connect(self.root/'studio.sqlite3')

    def node(self,dimension,unit,parent=None):
        return next(n for n in self.nodes if n['dimension']==dimension and n['unit']==unit and (not parent or ('Bereich',parent) in n['path']))

    def payload(self,query=''):
        r=self.client.get('/p/1/report?focus_wave=2026&'+query)
        self.assertEqual(r.status_code,200,r.data[:1000])
        payload=json.loads(re.search(rb'<script id="chart-data" type="application/json">(.*?)</script>',r.data,re.S)[1])
        return r,payload

    def test_path_filter_separates_identical_team_names_and_ambiguous_denominators(self):
        team=self.node('Team','Gleich','A')
        response,payload=self.payload('oe='+team['id'])
        self.assertEqual(payload['cards'][0]['rows'][-1]['n'],2)
        self.assertEqual(payload['cards'][0]['rows'][-1]['mean'],1)
        self.assertIn(b'Zuordnung nicht eindeutig',response.data)
        self.assertEqual(self.client.get('/p/1/report?oe=unknown').status_code,400)

    def test_cockpit_skips_aggregation_and_preview_keeps_comparisons(self):
        query='oe='+self.node('Bereich','A')['id']
        with patch('app.aggregate', wraps=aggregate) as aggregates:
            editor=self.client.get('/p/1/results?'+query)
            self.assertEqual(editor.status_code,200)
            self.assertEqual(aggregates.call_count,0)
        _,preview=self.payload(query)
        self.assertTrue(preview['cards'][0]['children'])
        self.assertTrue(preview['cards'][0]['comparisons'])

    def test_weighted_parent_children_and_suppression(self):
        _,payload=self.payload()
        card=payload['cards'][0]
        self.assertEqual(card['rows'][-1]['mean'],3.4)
        self.assertEqual({r['unit']:r['n'] for r in card['children']},{'A':2,'B':3})
        _,payload=self.payload('min_n=3')
        self.assertEqual([r['unit'] for r in payload['cards'][0]['children']],['B'])
        _,payload=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertEqual(payload['cards'][0]['comparisons'][0]['rows'][-1]['mean'],3.4)
        self.assertEqual(payload['cards'][0]['wording'],'Vollständiger Fragewortlaut')

    def test_published_historical_rate_has_own_definition_without_fabricated_counts(self):
        area=self.node('Bereich','A')['id']
        _,before=self.payload('oe='+area)
        note='Historisch kommuniziert; inklusive eigener Leitung.'
        with self.db() as c:
            c.execute('INSERT INTO participation_policies VALUES(?,?,?,?,?,?,?)',
                      (1,'2024','Bereich','A','published',90,note))
        for extra in ('','&download=1'):
            report,after=self.payload('oe='+area+extra)
            self.assertEqual(before['cards'],after['cards'])
            self.assertIn('<tr><td>2024</td><td>–</td><td>–</td><td>90.0 %<br><small>'+note,report.text)
            self.assertIn('<tr><td>2026</td><td>2</td><td>2</td><td>100.0 %',report.text)
        settings=self.client.get('/p/1/results?oe='+area)
        self.assertEqual(settings.status_code,200)
        self.assertNotIn('90.0 %',settings.text)
        report=self.client.get('/p/1/report?focus_wave=2024&oe='+self.node('Amt','AFA')['id'])
        self.assertIn('<tr><td>A</td><td>–</td><td>–</td><td>90.0 %',report.text)
        suppressed=self.client.get('/p/1/report?focus_wave=2024&min_n=3&oe='+self.node('Amt','AFA')['id'])
        self.assertNotIn('90.0 %',suppressed.text)
        with self.db() as c:
            self.assertEqual(c.execute("SELECT total FROM grounds WHERE wave='2024' AND unit='A'").fetchone()[0],2)

    def test_omitted_historical_rate_does_not_cap_or_change_result_values(self):
        area=self.node('Bereich','A')['id']
        _,before=self.payload('oe='+area)
        with self.db() as c:
            c.execute('INSERT INTO participation_policies VALUES(?,?,?,?,?,?,?)',
                      (1,'2024','Bereich','A','omit',None,'Historische Quote nicht vergleichbar.'))
        report,after=self.payload('oe='+area)
        self.assertEqual(before['cards'],after['cards'])
        self.assertIn('<tr><td>2024</td><td>2</td><td>–</td><td>–<br><small>Historische Quote nicht vergleichbar.',report.text)
        self.assertIn('<tr><td>2026</td><td>2</td><td>2</td><td>100.0 %',report.text)

    def test_historical_rate_requires_valid_percentage_and_definition(self):
        for mode,rate,note in [('published',101,'Quelle'),('published',None,'Quelle'),('published',90,''),('omit',90,'Quelle')]:
            with self.db() as c,self.assertRaises(sqlite3.IntegrityError):
                c.execute('INSERT INTO participation_policies VALUES(?,?,?,?,?,?,?)',
                          (1,'2024','Bereich','A',mode,rate,note))

    def test_historical_parent_does_not_hide_current_ground(self):
        # Bereich A belonged to another Amt in 2024. Both paths remain selectable.
        old=[{**e,'Amt':'Alt'} if e['Bereich']=='A' else e for e in self.entries]
        with self.db() as c:
            c.execute("UPDATE answers SET raw=json_set(raw,'$.Amt','Alt') WHERE wave='2024' AND feedback IN ('0','1')")
            c.execute('INSERT INTO organisation_history VALUES(?,?)',('2024-01-01',json.dumps(old)))
            c.execute('INSERT INTO organisation_history VALUES(?,?)',('2026-01-01',json.dumps(self.entries)))
        for query in ('', 'download=1'):
            report,_=self.payload(query)
            participation=report.text.split('id="participation"',1)[1].split('</section>',1)[0]
            self.assertIn('<tr><td>A</td><td>2</td><td>2</td><td>100.0 %</td></tr>',participation)
        report,_=self.payload('oe='+self.node('Bereich','A')['id'])
        participation=report.text.split('id="participation"',1)[1].split('</section>',1)[0]
        self.assertIn('<tr><td>2026</td><td>2</td><td>2</td><td>100.0 %',participation)
        # The 2024 ground cannot be assigned to the selected 2026 path.
        self.assertIn('<tr><td>2024</td><td>0</td><td>Zuordnung nicht eindeutig</td>',participation)

    def test_current_wave_conflict_hides_child_ground_with_explicit_reason(self):
        with self.db() as c:
            c.execute("UPDATE answers SET raw=json_set(raw,'$.Amt','Anderes Amt') WHERE wave='2026' AND feedback='0'")
        report,_=self.payload('oe='+self.node('Amt','AFA')['id'])
        participation=report.text.split('id="participation"',1)[1].split('</section>',1)[0]
        self.assertIn('<tr><td>A</td><td>n &lt; 2</td><td>Zuordnung nicht eindeutig</td>',participation)

    def test_disable_direct_oes_in_preview_and_exports(self):
        oe=self.node('Bereich','A')['id']
        query=f'oe={oe}&include_texts=1&include_children=0&print_mode=full'
        preview,payload=self.payload(query)
        _,default=self.payload(f'oe={oe}')
        self.assertTrue(default['cards'][0]['children'])
        self.assertEqual(payload['cards'][0]['rows'],default['cards'][0]['rows'])
        self.assertEqual(payload['cards'][0]['comparisons'],default['cards'][0]['comparisons'])
        self.assertEqual(payload['cards'][0]['children'],[])
        download,_=self.payload(query+'&download=1')
        batch=self.client.post('/p/1/reports.zip?focus_wave=2026&'+query,
                               data=dict(csrf=self.csrf,report_oe=oe))
        self.assertEqual(batch.status_code,200)
        with zipfile.ZipFile(io.BytesIO(batch.data)) as archive:
            packaged=archive.read(archive.namelist()[0])
        for html in (preview.data,download.data,packaged):
            participation=html.split(b'id="participation"',1)[1].split(b'</section>',1)[0]
            self.assertIn(b'Direktunterstellte Einheiten',participation)
            self.assertIn(b'<tr><td>Gleich</td><td>2</td>',participation)
            self.assertNotIn(b'class="chart-container child-chart"',html)
            self.assertNotIn(b'class="text-answer-oe"',html)
            self.assertIn(b'Vertraulicher Text 0',html)
        settings=self.client.get('/p/1/results?'+query)
        self.assertIn(b'<option value="0" selected>Weglassen</option>',settings.data)
        self.assertIn('Ergebnisse direktunterstellter OEs anzeigen',settings.text)

    def test_download_names_follow_the_wave_across_preview_download_and_package(self):
        from werkzeug.http import parse_options_header
        unit='Zürich; B&V'
        oe=tree([{'Amt':'AFA','Bereich':unit}])[-1]['id']
        with self.db() as c:
            c.execute("UPDATE answers SET wave='Juli 2026',date='2026-06-19',raw=json_set(raw,'$.Bereich',?) WHERE wave='2026'",(unit,))
        for scope in ('focus_wave=Juli+2026','wave=2024&wave=Juli+2026'):
            url='/p/1/report?'+scope+'&oe='+oe
            expected='2026_07_Puls_'+unit+'.html'
            for suffix,mode in (('','inline'),('&download=1','attachment')):
                response=self.client.get(url+suffix)
                disposition,options=parse_options_header(response.headers['Content-Disposition'])
                self.assertEqual((disposition,options['filename']),(mode,expected))
            package=self.client.post('/p/1/reports.zip?'+scope,data=dict(csrf=self.csrf,report_oe=[oe]))
            with zipfile.ZipFile(io.BytesIO(package.data)) as archive:
                self.assertEqual(archive.namelist(),[expected])

    def test_package_reuses_shared_comparisons_and_matches_individual_downloads(self):
        teams=[self.node('Team','Gleich',area)['id'] for area in ('A','B')]
        root_path=self.node('Amt','AFA')['path']
        for minimum in (2,3):
            query=f'focus_wave=2026&min_n={minimum}&include_texts=1&include_summaries=1'
            with patch('app.aggregate',wraps=aggregate) as aggregates:
                package=self.client.post('/p/1/reports.zip?'+query,
                                         data=dict(csrf=self.csrf,report_oe=teams))
                self.assertEqual(package.status_code,200)
                # Both teams share the Amtsvergleich, but belong to distinct parents.
                root_calls=[call for call in aggregates.call_args_list if call.args[7]==root_path]
                self.assertEqual(len(root_calls),1)
            with zipfile.ZipFile(io.BytesIO(package.data)) as archive:
                self.assertEqual(archive.namelist(),['01/2026_10_Puls_Gleich.html','02/2026_10_Puls_Gleich.html'])
                for name,node_id in zip(archive.namelist(),teams):
                    single=self.client.get(f'/p/1/report?{query}&download=1&oe={node_id}')
                    self.assertEqual(single.status_code,200)
                    self.assertEqual(archive.read(name),single.data)

    def test_ruecklauf_omits_units_with_zero_invited(self):
        with self.db() as c:
            for unit in ('Ohne Eingeladene','Ohne Grundmenge','Nur Leitung'):
                c.execute('INSERT INTO organisation VALUES(?,?)',
                          (unit,json.dumps(dict(OE_Kürzel=unit,Amt='AFA',Bereich=unit))))
            c.execute("""UPDATE answers SET raw=json_set(raw,'$.Kadertyp','')
                         WHERE wave='2026' AND feedback='0'""")
            c.execute("INSERT INTO grounds VALUES(1,'2026','Bereich','Ohne Eingeladene',0)")
            c.execute("INSERT INTO grounds VALUES(1,'2026','Bereich','Nur Leitung',1)")
            c.execute("INSERT INTO ground_leaders VALUES(1,'2026','Bereich','Nur Leitung',1)")
        report,_=self.payload()
        participation=report.get_data(as_text=True).split('id="participation"',1)[1].split('</section>',1)[0]
        self.assertNotIn('Ohne Eingeladene',participation)
        self.assertIn('<tr><td>Ohne Grundmenge</td><td>n &lt; 2</td><td>Nicht hinterlegt</td>',participation)
        self.assertIn('<tr><td>Nur Leitung</td><td>n &lt; 2</td><td>0</td>',participation)

    def test_text_origin_uses_wave_participation_and_keeps_originals(self):
        with self.db() as c:
            # A reaches the participation threshold with only one original answer.
            c.execute("UPDATE answers SET answer='' WHERE wave='2026' AND source='txt' AND feedback='1'")
        report,_=self.payload('include_texts=1&print_mode=full')
        groups=dict(re.findall(rb'<details class="text-answer-oe"><summary>([^<]+) <.*?</summary>(.*?)</details>',
                               report.data,re.S))
        self.assertEqual(set(groups),{b'A',b'B'})
        self.assertIn(b'Vertraulicher Text 0',groups[b'A'])
        self.assertNotIn(b'Vertraulicher Text 0',groups[b'B'])
        self.assertIn(b'Vertraulicher Text 2',groups[b'B'])
        self.assertIn(b'<h4>A</h4><ol><li>Vertraulicher Text 0</li>',report.data)

        # Original answers from A cannot be pooled with other groups.
        token=self.evidence_token()
        self.assertEqual(self.save_evidence([token]).status_code,302)
        for suffix in ('','&include_children=0'):
            report,payload=self.payload('include_texts=1&include_evidence=1&min_n=3&print_mode=full'+suffix)
            self.assertNotIn(b'Vertraulicher Text 0',report.data)
            self.assertIn(b'Vertraulicher Text 2',report.data)
        report,payload=self.payload('include_texts=1&min_n=3')
        self.assertNotIn(b'<summary>A <span class="answer-count">',report.data)
        self.assertIn(b'<summary>B <span class="answer-count">',report.data)
        self.assertEqual([row['unit'] for row in payload['cards'][0]['children']],['B'])
        participation=report.data.split(b'id="participation"',1)[1].split(b'</section>',1)[0]
        self.assertIn('<tr><td>A</td><td>n &lt; 3</td><td>2</td><td>n &lt; 3</td></tr>',
                      participation.decode())
        self.assertIn(b'<tr><td>B</td><td>3</td><td>3</td><td>100.0 %</td></tr>',participation)
        self.assertIn(b'<tr><td>2026</td><td>5</td><td>5</td><td>100.0 %</td></tr>',participation)

    def test_texts_opt_in_notes_are_scoped_and_escaped(self):
        response,_=self.payload()
        self.assertNotIn(b'Vertraulicher Text',response.data)
        response,_=self.payload('include_texts=1')
        self.assertIn(b'Vertraulicher Text',response.data)
        response,_=self.payload('include_texts=1&min_n=6')
        self.assertNotIn(b'Vertraulicher Text',response.data)
        query='focus_wave=2026&oe='+self.node('Bereich','A')['id']
        r=self.client.post('/p/1/report/notes?'+query,data=dict(csrf=self.csrf,theme='Thema',body='<script>redaktionell</script>'))
        self.assertEqual(r.status_code,302)
        response,_=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertIn(b'&lt;script&gt;redaktionell&lt;/script&gt;',response.data)
        response,_=self.payload('oe='+self.node('Bereich','B')['id'])
        self.assertNotIn(b'redaktionell',response.data)

    def test_organisation_snapshots_preserve_previous_tree(self):
        csv='OE_Kürzel,Amt,Bereich,Team\na,AFA,Neu,Gleich\n'
        response=self.client.post('/organisation',data=dict(csrf=self.csrf,valid_from='2027-01-01',file=(io.BytesIO(csv.encode()),'oe.csv')))
        self.assertEqual(response.status_code,302)
        response,_=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertIn(b'Direktunterstellte Einheiten',response.data)
        with self.db() as c:
            old=json.loads(c.execute("SELECT entries FROM organisation_history WHERE valid_from='' ").fetchone()[0])
            self.assertEqual(len(old),2)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM answers').fetchone()[0],20)
        # Anlegen eines Eintrags mit ungültigem Datum ist atomar.
        bad=self.client.post('/organisation',data=dict(csrf=self.csrf,action='entry',OE_Kürzel='z',Amt='AFA',valid_from='invalid'))
        self.assertEqual(bad.status_code,400)

    def test_results_have_oe_selection_new_tab_and_editable_notes(self):
        r=self.client.get('/p/1/results?focus_wave=2026')
        self.assertEqual(r.status_code,200)
        self.assertIn(b'name="oe"',r.data)
        self.assertNotIn(b'name="dimension"',r.data)
        self.assertIn(b'target="_blank"',r.data)
        self.assertIn(b'Berichtstexte bearbeiten',r.data)
        self.assertNotIn(b'Ergebnisse auf einen Blick',r.data)
        self.assertNotIn(b'Teilnahme und R',r.data)
        self.assertEqual(self.client.get('/organisation').status_code,200)

    def test_theme_proposal_preserves_existing_assignments(self):
        with self.db() as c:
            c.execute("UPDATE questions SET label='Informationsfluss',theme='' WHERE source='q'")
        r=self.client.post('/p/1/report/themes?focus_wave=2026',data=dict(csrf=self.csrf))
        self.assertEqual(r.status_code,302)
        with self.db() as c:
            self.assertEqual(c.execute("SELECT theme FROM questions WHERE source='q'").fetchone()[0],'Information und Orientierung')
            self.assertEqual(c.execute("SELECT theme FROM questions WHERE source='txt'").fetchone()[0],'Thema')

    def test_download_omits_app_link_brand_and_duplicate_n_but_explains_agreement(self):
        preview,_=self.payload()
        self.assertIn('← Zur App'.encode(),preview.data)
        download,_=self.payload('download=1')
        self.assertNotIn('← Zur App'.encode(),download.data)
        self.assertNotIn('BEFRAGUNGSSTUDIO · AUSWERTUNG'.encode(),download.data)
        self.assertNotIn(b'G\xc3\xbcltige Antworten:',download.data)
        self.assertIn(b'Werte 4 (trifft zu) oder 5 (trifft voll zu)',download.data)

    def test_ground_count_can_be_corrected_and_deleted_without_touching_answers(self):
        identity=dict(original_wave='2026',original_dimension='',original_unit='',original_total='5')
        update=dict(csrf=self.csrf,action='update',**identity,wave='2026',dimension='',unit='',total='10')
        response=self.client.post('/p/1/grounds',data=update)
        self.assertEqual(response.status_code,302)
        response,_=self.payload()
        self.assertIn(b'50.0 %',response.data)
        page=self.client.get('/p/1/grounds')
        self.assertEqual(page.data.count(b'<form '),1)
        self.assertNotIn(b'name="original_total"',page.data)
        edit=self.client.get('/p/1/grounds',query_string={'edit_wave':'2026','dimension':'','unit':''})
        self.assertEqual(edit.status_code,200)
        self.assertIn(b'value="update"',edit.data)
        self.assertIn(b'value="delete"',edit.data)
        self.assertIn(b'name="original_total" value="10"',edit.data)
        # Ein alter Browser-Tab darf die Korrektur nicht versehentlich löschen.
        response=self.client.post('/p/1/grounds',data=dict(csrf=self.csrf,action='delete',**identity))
        self.assertEqual(response.status_code,400)
        identity['original_total']='10'
        response=self.client.post('/p/1/grounds',data=dict(csrf=self.csrf,action='delete',**identity))
        self.assertEqual(response.status_code,302)
        with self.db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM grounds WHERE wave='2026' AND dimension='' ").fetchone())
            self.assertEqual(c.execute('SELECT COUNT(*) FROM answers').fetchone()[0],20)
            self.assertEqual(c.execute("SELECT total FROM grounds WHERE wave='2024' AND dimension='' ").fetchone()[0],5)

    def test_ground_editor_links_support_historical_waves_and_special_characters(self):
        from html import unescape
        from urllib.parse import parse_qs, urlsplit
        wave,unit='Frühjahr 2020','B&V / "A" + B'
        with self.db() as c:
            c.execute('INSERT INTO grounds VALUES(1,?,?,?,7)',(wave,'Bereich',unit))
            c.execute('INSERT INTO ground_leaders VALUES(1,?,?,?,0)',(wave,'Bereich',unit))
        listing=self.client.get('/p/1/grounds').text
        urls=[unescape(url) for url in re.findall(r'href="([^"]+edit_wave[^"]+)"',listing)]
        link=next(url for url in urls if parse_qs(urlsplit(url).query).get('unit')==[unit])
        editor=self.client.get(link)
        self.assertEqual(editor.status_code,200)
        self.assertIn('<option selected>'+wave+'</option>',editor.text)
        self.assertIn('name="original_leaders" value="0"',editor.text)
        with self.db() as c:
            c.execute('DELETE FROM grounds WHERE wave=?',(wave,))
        self.assertEqual(self.client.get(link).status_code,400)

    def test_ground_move_rejects_collisions_and_invalid_values_atomically(self):
        data=dict(csrf=self.csrf,action='update',original_wave='2026',original_dimension='Bereich',original_unit='A',
                  original_total='2',wave='2026',dimension='Bereich',unit='B',total='7')
        self.assertEqual(self.client.post('/p/1/grounds',data=data).status_code,400)
        with self.db() as c:
            self.assertEqual(c.execute("SELECT total FROM grounds WHERE wave='2026' AND unit='A'").fetchone()[0],2)
            self.assertEqual(c.execute("SELECT total FROM grounds WHERE wave='2026' AND unit='B'").fetchone()[0],3)
        for overrides in [dict(unit='Neu',total='-1'),dict(unit='Neu',total='1.2'),dict(unit='Neu',wave='unknown'),dict(unit='',dimension='Bereich')]:
            self.assertEqual(self.client.post('/p/1/grounds',data={**data,**overrides}).status_code,400)
        self.assertEqual(self.client.post('/p/1/grounds',data={**data,'unit':'Neu'}).status_code,302)
        with self.db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM grounds WHERE wave='2026' AND unit='A'").fetchone())
            self.assertEqual(c.execute("SELECT total FROM grounds WHERE wave='2026' AND unit='Neu'").fetchone()[0],7)
        with self.db() as c:
            c.execute("INSERT INTO projects(id,name,kind) VALUES(2,'Andere Befragung','other')")
        self.assertEqual(self.client.post('/p/2/grounds',data={**data,'unit':'Neu'}).status_code,400)

    def test_ground_delete_keeps_population_provenance_and_other_units(self):
        with self.db() as c:
            c.execute("INSERT INTO population_oe VALUES(1,'2026','TEST',2)")
        response=self.client.post('/p/1/grounds',data=dict(csrf=self.csrf,action='delete',original_wave='2026',original_dimension='Bereich',original_unit='A',original_total='2'))
        self.assertEqual(response.status_code,302)
        with self.db() as c:
            self.assertEqual(c.execute('SELECT total FROM population_oe').fetchone()[0],2)
            self.assertEqual(c.execute("SELECT total FROM grounds WHERE wave='2026' AND unit='B'").fetchone()[0],3)

    def add_leadership(self):
        with self.db() as c:
            for wave,feedback,source,raw in c.execute('SELECT wave,feedback,source,raw FROM answers').fetchall():
                values=json.loads(raw)
                values['Kadertyp (subject)']={'0':'100','1':'100','2':'110','4':'100'}.get(feedback,'')
                if feedback=='0':values['Team']=''
                c.execute('UPDATE answers SET raw=? WHERE wave=? AND feedback=? AND source=?',
                          (json.dumps(values),wave,feedback,source))
            for wave in ['2024','2026']:
                raw=json.dumps({'Amt':'AFA','Bereich':'','Team':'','Kadertyp (subject)':'100'})
                for source,value in [('q','1'),('txt','Text der Amtsleitung')]:
                    c.execute('INSERT INTO answers VALUES(1,?,?,?,?,?,?)',(wave,'root',source,value,wave+'-10-01',raw))

    def test_only_own_oe_heads_are_excluded_and_subordinate_heads_remain(self):
        self.add_leadership()
        response,payload=self.payload('include_texts=1')
        self.assertEqual(payload['cards'][0]['rows'][-1]['n'],5) # Nur Amtsleitung weg.
        self.assertNotIn(b'Text der Amtsleitung',response.data)
        self.assertEqual({r['unit']:r['n'] for r in payload['cards'][0]['children']},{'B':3}) # A hat nur n=1.
        _,area=self.payload('oe='+self.node('Bereich','A')['id']+'&min_n=1')
        self.assertEqual(area['cards'][0]['rows'][-1]['n'],1) # Unterstellte Teamleitung bleibt.
        response,team=self.payload('oe='+self.node('Team','Gleich','B')['id']+'&include_texts=1')
        self.assertEqual(team['cards'][0]['rows'][-1]['n'],2) # 110 und nicht leitende Person bleiben.
        self.assertNotIn(b'Vertraulicher Text 4',response.data)
        self.assertIn(b'Vertraulicher Text 2',response.data)
        self.assertEqual(team['cards'][0]['comparisons'][0]['rows'][-1]['n'],3)
        self.assertEqual(team['cards'][0]['comparisons'][1]['rows'][-1]['n'],5)
        response,hidden=self.payload('oe='+self.node('Team','Gleich','B')['id']+'&min_n=3&include_texts=1')
        self.assertEqual(hidden['cards'],[])
        self.assertNotIn(b'Vertraulicher Text',response.data)

    def test_leadership_ground_adjustment_requires_invited_count_not_responding_count(self):
        self.add_leadership()
        response,_=self.payload()
        self.assertIn(b'Leitungsanteil der Grundmenge fehlt',response.data)
        data=dict(csrf=self.csrf,action='update',original_wave='2026',original_dimension='',original_unit='',
                  original_total='5',wave='2026',dimension='',unit='',total='10',leader_total='2')
        self.assertEqual(self.client.post('/p/1/grounds',data=data).status_code,302)
        response,_=self.payload()
        self.assertIn(b'62.5 %',response.data) # n=5 / (10 minus 2 eingeladene eigene Leitungen).
        with self.db() as c:
            self.assertEqual(c.execute("SELECT total FROM grounds WHERE wave='2026' AND dimension=''").fetchone()[0],10)
            self.assertEqual(c.execute('SELECT total FROM ground_leaders').fetchone()[0],2)
        data.update(original_total='10',leader_total='11')
        self.assertEqual(self.client.post('/p/1/grounds',data=data).status_code,400)
        data.update(leader_total='0')
        self.assertEqual(self.client.post('/p/1/grounds',data=data).status_code,302)
        response,_=self.payload()
        self.assertIn(b'50.0 %',response.data)
        self.client.post('/p/1/grounds',data=dict(csrf=self.csrf,action='delete',original_wave='2026',original_dimension='',original_unit='',original_total='10',original_leaders='0'))
        with self.db() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM ground_leaders').fetchone()[0],0)

    def test_multiple_direct_heads_with_code_100_are_all_excluded(self):
        self.add_leadership()
        with self.db() as c:
            for wave,source,raw in c.execute("SELECT wave,source,raw FROM answers WHERE feedback='1'").fetchall():
                values=json.loads(raw);values['Team']=''
                c.execute("UPDATE answers SET raw=? WHERE wave=? AND source=? AND feedback='1'",(json.dumps(values),wave,source))
        response,payload=self.payload('oe='+self.node('Bereich','A')['id']+'&min_n=1&include_texts=1')
        self.assertEqual(payload['cards'],[])
        self.assertNotIn(b'Vertraulicher Text',response.data)
        _,overall=self.payload()
        self.assertEqual(overall['cards'][0]['rows'][-1]['n'],5)

    def test_confidence_intervals_follow_filters_and_are_not_exposed_for_small_groups(self):
        self.add_leadership()
        _,payload=self.payload('oe='+self.node('Team','Gleich','B')['id'])
        row=payload['cards'][0]['rows'][-1]
        self.assertEqual(row['mean_ci95'],[5,5])
        self.assertAlmostEqual(row['top2_ci95'][0],34.2380227507,places=8)
        self.assertAlmostEqual(row['top2_ci95'][1],100)
        _,hidden=self.payload('oe='+self.node('Team','Gleich','B')['id']+'&min_n=3')
        self.assertEqual(hidden['cards'],[])
        response,_=self.payload('download=1')
        self.assertIn(b'id="show-ci" type="checkbox">',response.data) # Standard aus.

    def test_complete_population_per_question_wave_and_scope(self):
        response,payload=self.payload()
        card=payload['cards'][0]
        for row in card['rows']+card['children']:
            self.assertTrue(row['complete_population'])
            self.assertIsNone(row['mean_ci95'])
            self.assertIsNone(row['top2_ci95'])
        self.assertEqual(response.text.count('<strong>Sternchen (*)</strong>'),1)
        methodology=response.text.split('<summary>So liest du die Ergebnisse</summary>',1)[1].split('<section class="report-section"',1)[0]
        self.assertIn('<strong>Sternchen (*)</strong>',methodology)
        _,area=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertTrue(area['cards'][0]['comparisons'][0]['rows'][-1]['complete_population'])
        _,team=self.payload('oe='+self.node('Team','Gleich','A')['id'])
        self.assertFalse(team['cards'][0]['rows'][-1]['complete_population'])
        # All participated, but one abstained on this question in the latest wave.
        with self.db() as c:
            c.execute("UPDATE answers SET answer='Keine Antwort' WHERE wave='2026' AND source='q' AND feedback='0'")
        _,payload=self.payload('min_n=1')
        rows=payload['cards'][0]['rows']
        self.assertTrue(rows[0]['complete_population'])
        self.assertFalse(rows[-1]['complete_population'])
        self.assertIsNotNone(rows[-1]['mean_ci95'])
        self.assertFalse(payload['cards'][0]['children'][0]['complete_population'])

    def test_complete_population_needs_actual_consistent_counts(self):
        with self.db() as c:
            c.execute("UPDATE grounds SET total=10 WHERE wave='2026'")
            c.execute("INSERT INTO participation_policies VALUES(1,'2026','','','published',100,'Historisch begrenzt')")
        _,payload=self.payload()
        self.assertFalse(payload['cards'][0]['rows'][-1]['complete_population'])
        self.assertIsNotNone(payload['cards'][0]['rows'][-1]['top2_ci95'])
        with self.db() as c:
            c.execute("DELETE FROM grounds WHERE wave='2026'")
        _,payload=self.payload()
        self.assertFalse(payload['cards'][0]['rows'][-1]['complete_population'])

    def test_complete_population_requires_confirmed_leader_adjustment(self):
        self.add_leadership()
        _,payload=self.payload()
        self.assertFalse(payload['cards'][0]['rows'][-1]['complete_population'])
        with self.db() as c:
            c.execute("UPDATE grounds SET total=6 WHERE wave='2026' AND dimension='' AND unit=''")
            c.execute("INSERT INTO ground_leaders VALUES(1,'2026','','',1)")
        _,payload=self.payload()
        self.assertTrue(payload['cards'][0]['rows'][-1]['complete_population'])

    @unittest.skipUnless(shutil.which('node'),'Optionaler Entwicklungstest benötigt Node.js')
    def test_confidence_chart_toggle_and_exports(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_ci_exports.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_abstentions_only_explicit_answers_to_the_actual_question(self):
        with self.db() as c:
            c.execute("DELETE FROM answers WHERE source='q' AND wave='2026' AND feedback IN ('0','1')")
            c.execute("UPDATE answers SET answer='Keine Antwort' WHERE source='q' AND wave='2026' AND feedback='2'")
            c.execute("UPDATE answers SET answer='' WHERE source='q' AND wave='2026' AND feedback='3'")
        response,payload=self.payload('min_n=1')
        row=payload['cards'][0]['rows'][-1]
        self.assertEqual((row['n'],row['abstentions'],row['missing']),(1,1,2))
        self.assertIn('Enthaltungen:',response.text)
        self.assertNotIn('Ohne auswertbare Antwort:',response.text)
        self.assertIn('Die Antworten der Leitung der gewählten Organisationseinheit bleiben ausgeschlossen.',response.text)

    @unittest.skipUnless(shutil.which('node'),'Optionaler Entwicklungstest benötigt Node.js')
    def test_print_chart_snapshots_and_restore(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_print.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_root_selection_has_no_self_comparison_and_reading_notes_first(self):
        root=self.node('Amt','AFA')
        response,payload=self.payload('oe='+root['id'])
        self.assertEqual(payload['cards'][0]['comparisons'],[])
        self.assertNotIn('id="show-total"',response.text)
        self.assertLess(response.text.index('<summary>So liest du'),response.text.index('id="participation"'))
        self.assertNotIn('<strong>Rücklauf:</strong>',response.text)
        self.assertNotIn('Vollständige Textantworten sind ausgeblendet.',response.text)
        self.assertEqual(payload['unit'],'AFA')
        with self.db() as c:c.execute("INSERT INTO report_notes VALUES(1,'','2026','Nächste Schritte','Bisherige Redaktion')")
        response,_=self.payload('oe='+root['id'])
        self.assertIn('Bisherige Redaktion',response.text)
        _,area=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertEqual([x['kind'] for x in area['cards'][0]['comparisons']],['parent'])
        self.assertEqual(area['cards'][0]['comparisons'][0]['label'],'Übergeordnete OE: AFA')
        form=self.client.get('/p/1/results?focus_wave=2026').text
        self.assertNotIn('>Gesamtbefragung</option>',form)
        self.assertIn('>Kompakt</option>',form)

    @unittest.skipUnless(shutil.which('node'),'Optionaler Entwicklungstest benötigt Node.js')
    def test_sorted_choices_and_child_reference_lines(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_chart_cleanup.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_unanswered_counts_include_absent_rows_and_keep_invalid_separate(self):
        with self.db() as c:
            c.execute("DELETE FROM answers WHERE source='q' AND wave='2026' AND feedback='0'")
            c.execute("UPDATE answers SET answer='' WHERE source='q' AND wave='2026' AND feedback='1'")
            c.execute("UPDATE answers SET answer='unbekannt' WHERE source='q' AND wave='2026' AND feedback='2'")
        response,payload=self.payload()
        row=payload['cards'][0]['rows'][-1]
        self.assertEqual((row['n'],row['unanswered'],row['missing'],row['invalid']),(2,2,1,1))
        self.assertIn(b'Enthaltungen:',response.data)
        self.assertEqual(row['abstentions'],0)
        self.assertIn(b'Nicht zuordenbare Antworten',response.data)

    def test_related_text_follows_parent_theme_inside_question_details(self):
        from html.parser import HTMLParser
        with self.db() as c:
            c.execute("UPDATE questions SET text_parent='q',theme='Alter Abschnitt' WHERE source='txt'")
            c.execute("UPDATE questions SET theme='Neuer Abschnitt' WHERE source='q'")
        response,_=self.payload('include_texts=1')
        self.assertNotIn(b'Alter Abschnitt',response.data)
        class Placement(HTMLParser):
            def __init__(self):
                super().__init__();self.depth=0;self.outer=None;self.correct=False
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='details':
                    self.depth+=1
                    if attrs.get('class')=='question-details':self.outer=self.depth
                    if attrs.get('class')=='text-answers':self.correct=self.outer is not None and self.depth>self.outer
            def handle_endtag(self,tag):
                if tag=='details':
                    if self.depth==self.outer:self.outer=None
                    self.depth-=1
        parser=Placement();parser.feed(response.data.decode())
        self.assertTrue(parser.correct)
        self.assertEqual(response.data.count(b'Vertraulicher Text 0'),1)
        hidden,_=self.payload()
        self.assertNotIn(b'Vertraulicher Text',hidden.data)

    def test_topic_overviews_keep_suppressed_current_results_empty(self):
        # Die Frage hat historisch genügend Antworten, aktuell aber nur eine.
        with self.db() as c:
            c.execute("DELETE FROM answers WHERE source='q' AND wave='2026' AND feedback!='0'")
        response,payload=self.payload()
        self.assertEqual(payload['overviews'][0]['reference_wave'],'2026')
        self.assertEqual(payload['overviews'][0]['indices'],[0])
        self.assertEqual([r['wave'] for r in payload['cards'][0]['rows']],['2024'])
        self.assertEqual(payload['cards'][0]['children'],[])
        self.assertNotIn(b'Vertraulicher Text',response.data)
        self.assertIn(b'data-topic="0"',response.data)
        self.assertIn(b'<details class="question-details">',response.data)
        self.assertIn(b'Einzelfragen und Details',response.data)

    def test_topic_overviews_separate_scales_and_limit_slide_size(self):
        def card(minimum=1,maximum=5,typ='scale'):
            return dict(theme='Thema',rows=[dict(type=typ,minimum=minimum,maximum=maximum)])
        cards=[card() for _ in range(7)]+[card(0,10),card(typ='choice_single')]
        cards.append(dict(theme='Thema',rows=[dict(type='scale',minimum=1,maximum=5),dict(type='scale',minimum=0,maximum=10)]))
        groups=topic_overviews(cards,'2026')
        self.assertEqual([o['indices'] for o in groups],[[0,1,2,3,4],[5,6],[7]])
        self.assertEqual([(o['part'],o['parts']) for o in groups],[(1,2),(2,2),(1,1)])

    def test_leaf_report_has_current_parent_comparison_and_individual_switches(self):
        team=self.node('Team','Gleich','A')
        response,payload=self.payload('oe='+team['id'])
        self.assertEqual(payload['cards'][0]['children'],[])
        comparisons=payload['cards'][0]['comparisons']
        self.assertEqual([c['kind'] for c in comparisons],['parent','total'])
        self.assertEqual(comparisons[0]['rows'][-1]['mean'],1)
        self.assertEqual(comparisons[1]['rows'][-1]['mean'],3.4)
        for marker in [b'id="show-parent"',b'id="show-total"',b'id="overview-children-0"']:
            self.assertIn(marker,response.data)
        self.assertIn('Übergeordnete OE: A'.encode(),response.data)
        self.assertEqual(comparisons[1]['label'],'AFA')

    @unittest.skipUnless(shutil.which('node'),'Optionaler Entwicklungstest benötigt Node.js')
    def test_topic_export_metrics_missing_values_and_legend_visibility(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_topic_exports.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def evidence_token(self,query='',text=None):
        page=self.client.get('/p/1/report/editor?focus_wave=2026&'+query).data.decode()
        tokens=re.findall(r'name="evidence_\d+" value="([a-f0-9]{64})"',page)
        self.assertTrue(tokens)
        return tokens[0]

    def save_evidence(self,tokens,query='',body='Redaktionelle Zusammenfassung'):
        return self.client.post('/p/1/report/notes?focus_wave=2026&'+query,
                                data=dict(csrf=self.csrf,theme='Thema',body=body,evidence=tokens))

    def test_selected_evidence_is_opt_in_and_excludes_other_comments(self):
        token=self.evidence_token()
        self.assertEqual(self.save_evidence([token]).status_code,302)
        response,payload=self.payload()
        self.assertIn(b'Redaktionelle Zusammenfassung',response.data)
        self.assertNotIn(b'Vertraulicher Text',response.data)
        response,payload=self.payload('include_evidence=1')
        self.assertIn(b'Vertraulicher Text 0',response.data)
        self.assertNotIn(b'Vertraulicher Text 1',response.data)
        self.assertNotIn('Vertraulicher Text',json.dumps(payload))
        response,_=self.payload('include_texts=1')
        self.assertIn(b'Vertraulicher Text 1',response.data)

    def test_evidence_is_scoped_to_oe_wave_theme_and_minimum(self):
        area_a='oe='+self.node('Bereich','A')['id']
        area_b='oe='+self.node('Bereich','B')['id']
        token=self.evidence_token(area_a)
        self.assertEqual(self.save_evidence([token],area_a).status_code,302)
        response,_=self.payload(area_a+'&include_evidence=1')
        self.assertIn(b'Vertraulicher Text 0',response.data)
        response,_=self.payload(area_b+'&include_evidence=1')
        self.assertNotIn(b'Vertraulicher Text',response.data)
        response,_=self.payload(area_a+'&include_evidence=1&min_n=3')
        self.assertNotIn(b'Vertraulicher Text',response.data)
        response=self.client.get('/p/1/report?focus_wave=2024&'+area_a+'&include_evidence=1')
        self.assertNotIn(b'Vertraulicher Text',response.data)
        # Fremde/unterdrückte Referenzen dürfen auch nicht gespeichert werden.
        self.assertEqual(self.save_evidence([token],area_b).status_code,400)
        self.assertEqual(self.save_evidence([token],area_a+'&min_n=3').status_code,400)

    def test_changed_evidence_disappears_and_rejected_save_is_atomic(self):
        token=self.evidence_token()
        self.save_evidence([token])
        with self.db() as c:
            c.execute("UPDATE answers SET answer='Geänderter Text' WHERE wave='2026' AND source='txt' AND feedback='0'")
        response,_=self.payload('include_evidence=1')
        self.assertNotIn(b'Vertraulicher Text 0',response.data)
        self.assertNotIn('Geänderter Text'.encode(),response.data)
        page=self.client.get('/p/1/report/editor?focus_wave=2026').data
        self.assertIn(b'bisher ausgew',page)
        self.assertEqual(self.save_evidence([token],body='Nicht speichern').status_code,400)
        with self.db() as c:
            self.assertEqual(c.execute('SELECT body FROM report_notes').fetchone()[0],'Redaktionelle Zusammenfassung')
            self.assertEqual(c.execute('SELECT COUNT(*) FROM report_evidence').fetchone()[0],1)
        self.assertEqual(self.save_evidence([]).status_code,302)
        with self.db() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM report_evidence').fetchone()[0],0)

    def test_evidence_html_is_escaped_and_duplicate_quotes_are_single_choices(self):
        with self.db() as c:
            c.execute("UPDATE answers SET answer='<script>Zitat</script>' WHERE wave='2026' AND source='txt'")
        page=self.client.get('/p/1/report/editor?focus_wave=2026').data.decode()
        tokens=re.findall(r'name="evidence_\d+" value="([a-f0-9]{64})"',page)
        self.assertEqual(len(tokens),1)
        self.save_evidence(tokens)
        # Die Referenzen überleben einen erneuten App-Start ohne neue Duplikate.
        client=create_app(self.root).test_client()
        response=client.get('/p/1/report?focus_wave=2026&include_evidence=1')
        self.assertIn(b'&lt;script&gt;Zitat&lt;/script&gt;',response.data)
        self.assertNotIn(b'<script>Zitat</script>',response.data)
