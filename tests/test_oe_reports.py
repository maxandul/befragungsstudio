from v5_helpers import participation as report_participation, rows as participation_rows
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

    def test_identical_wording_is_optional_and_resets_on_split(self):
        with self.db() as c:
            c.execute("""INSERT INTO questions(project,source,canonical,label,type,theme,missing)
                         VALUES(1,'old','old','Früher','scale','Thema','')""")
            c.execute("""UPDATE answers SET source='old',raw=json_set(raw,'$.Question','Früher')
                         WHERE source='q' AND wave='2024'""")
        def save(keys, **options):
            form=dict(csrf=self.csrf,group_key=keys,**options)
            for i,key in enumerate(keys):
                for field,value in dict(type='text' if key=='txt' else 'scale',label=key,
                                        minimum='1',maximum='5',top_from='4',include='on').items():
                    form[f'{field}_{i}']=value
            r=self.client.post('/p/1/questions',data=form,headers={'Accept':'application/json'})
            self.assertEqual(r.status_code,200,r.data[:200])
        save(['q','old','txt'],action='link',selected_group='old',link_target='q',link_same_wording='on')
        card=self.payload()[1]['cards'][0]
        self.assertTrue(card['same_wording'])
        self.assertEqual(card['rows'][0]['wording'],'Früher')
        self.assertIn('Wortlaut als identisch behandeln',self.client.get('/p/1/questions').text)
        save(['q','txt'],wording_control_0='1')
        self.assertFalse(self.payload()[1]['cards'][0]['same_wording'])
        save(['q','txt'],wording_control_0='1',same_wording_0='on')
        self.assertTrue(self.payload()[1]['cards'][0]['same_wording'])
        save(['q','txt'],split_source='old')
        with self.db() as c:
            self.assertEqual(c.execute('SELECT sum(same_wording) FROM questions').fetchone()[0],0)

    def test_report_payload_contains_no_scale_frequencies_or_raw_text_fields(self):
        _,payload=self.payload('oe='+self.node('Bereich','A')['id'])
        card=payload['cards'][0]
        rows=card['rows']+card['children']+[r for c in card['comparisons'] for r in c['rows']]
        self.assertTrue(card['children'])
        self.assertTrue(card['comparisons'])
        for row in rows:
            self.assertNotIn('counts',row)
            self.assertNotIn('texts',row)
            self.assertNotIn('texts_by_source',row)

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

    def test_small_group_does_not_hide_eligible_sibling(self):
        from participation import protect_participation
        from report_v5_data import participation_row
        for small, eligible in [(4, 6), (2, 5)]:
            parent = dict(n=small+eligible, total=12)
            children = [dict(unit='A', n=small, total=3 if small==2 else 6, rate=66.7),
                        dict(unit='B', n=eligible, total=6, rate=100*eligible/6)]
            rates, rows = protect_participation([parent], children, 5)
            self.assertEqual(rates[0]['n'], small+eligible)
            self.assertIsNone(rows[0]['n'])
            self.assertIsNone(rows[0]['rate'])
            self.assertEqual(participation_row(rows[0], 5, 'A')[1], 'Unter 5')
            self.assertEqual(rows[1], children[1])

    def test_weighted_parent_children_and_suppression(self):
        _,payload=self.payload()
        card=payload['cards'][0]
        self.assertEqual(card['rows'][-1]['mean'],3.4)
        self.assertEqual({r['unit']:r['n'] for r in card['children']},{'A':2,'B':3})
        _,payload=self.payload('min_n=3')
        self.assertEqual([r['unit'] for r in payload['cards'][0]['children']],['B'])
        children = {row[0]: row[1] for row in payload['participation']['children']}
        self.assertEqual(children['A'], 'Unter 3')
        self.assertEqual(children['B'], '3')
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
            self.assertIn(['2024','–','–','90.0 % · '+note],participation_rows(report.text))
            self.assertTrue(any(r[:3]==['2026', '2', '2'] and r[3].startswith('100.0 %') for r in participation_rows(report.text)))
        settings=self.client.get('/p/1/results?oe='+area)
        self.assertEqual(settings.status_code,200)
        self.assertNotIn('90.0 %',settings.text)
        report=self.client.get('/p/1/report?focus_wave=2024&oe='+self.node('Amt','AFA')['id'])
        self.assertTrue(any(r[:3]==['A', '–', '–'] and r[3].startswith('90.0 %') for r in participation_rows(report.text)))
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
        self.assertTrue(any(r[:3]==['2024', '2', '–'] and r[3].startswith('– · Historische Quote nicht vergleichbar.') for r in participation_rows(report.text)))
        self.assertTrue(any(r[:3]==['2026', '2', '2'] and r[3].startswith('100.0 %') for r in participation_rows(report.text)))

    def test_historical_rate_requires_valid_percentage_and_definition(self):
        for mode,rate,note in [('published',101,'Quelle'),('published',None,'Quelle'),('published',90,''),('omit',90,'Quelle')]:
            with self.db() as c,self.assertRaises(sqlite3.IntegrityError):
                c.execute('INSERT INTO participation_policies VALUES(?,?,?,?,?,?,?)',
                          (1,'2024','Bereich','A',mode,rate,note))

    def test_oe_history_only_returns_publishable_points_and_current_groups(self):
        def history():
            return {row['unit']:row['history'] for row in self.payload()[1]['cards'][0]['children']}
        points=history()
        self.assertEqual(points['A'],[dict(wave='2024',top2=0,wording='Vollständiger Fragewortlaut')])
        self.assertEqual(points['B'][0]['top2'],100)
        with self.db() as c:
            c.execute("UPDATE answers SET answer='' WHERE wave='2024' AND source='q' AND feedback='0'")
        points=history()
        self.assertEqual(points['A'],[])
        self.assertEqual(len(points['B']),1)
        with self.db() as c:
            c.execute("UPDATE answers SET answer='' WHERE wave='2026' AND source='q' AND feedback IN ('2','3')")
        self.assertNotIn('B',history())

    def test_historical_parent_does_not_hide_current_ground(self):
        # Bereich A belonged to another Amt in 2024. Both paths remain selectable.
        old=[{**e,'Amt':'Alt'} if e['Bereich']=='A' else e for e in self.entries]
        with self.db() as c:
            c.execute("UPDATE answers SET raw=json_set(raw,'$.Amt','Alt') WHERE wave='2024' AND feedback IN ('0','1')")
            c.execute('INSERT INTO organisation_history VALUES(?,?)',('2024-01-01',json.dumps(old)))
            c.execute('INSERT INTO organisation_history VALUES(?,?)',('2026-01-01',json.dumps(self.entries)))
        for query in ('', 'download=1'):
            report,_=self.payload(query)
            participation=participation_rows(report.text)
            self.assertIn(['A', '2', '2', '100.0 %'], participation)
        report,_=self.payload('oe='+self.node('Bereich','A')['id'])
        participation=participation_rows(report.text)
        self.assertTrue(any(r[:3]==['2026', '2', '2'] and r[3].startswith('100.0 %') for r in participation))
        # The 2024 ground cannot be assigned to the selected 2026 path.
        self.assertTrue(any(r[:3]==['2024', 'Unter 2', 'Zuordnung nicht eindeutig'] for r in participation))

    def test_current_wave_conflict_hides_child_ground_with_explicit_reason(self):
        with self.db() as c:
            c.execute("UPDATE answers SET raw=json_set(raw,'$.Amt','Anderes Amt') WHERE wave='2026' AND feedback='0'")
        report,_=self.payload('oe='+self.node('Amt','AFA')['id'])
        participation=participation_rows(report.text)
        self.assertTrue(any(r[:3]==['A', 'Unter 2', 'Zuordnung nicht eindeutig'] for r in participation))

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
            participation=participation_rows(html)
            self.assertTrue(report_participation(html)['children'])
            self.assertTrue(any(r[:2]==['Gleich', '2'] for r in participation))
            self.assertNotIn(b'class="chart-container child-chart"',html)
            self.assertNotIn(b'class="text-answer-oe"',html)
            self.assertNotIn(b'Vertraulicher Text 0',html)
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
        participation=participation_rows(report.text)
        self.assertNotIn('Ohne Eingeladene',[r[0] for r in participation])
        self.assertTrue(any(r[:3]==['Ohne Grundmenge', 'Unter 2', 'Nicht hinterlegt'] for r in participation))
        self.assertTrue(any(r[:3]==['Nur Leitung', 'Unter 2', '0'] for r in participation))

    def test_old_text_options_are_ignored_notes_are_scoped_and_escaped(self):
        response,_=self.payload()
        self.assertNotIn(b'Vertraulicher Text',response.data)
        response,_=self.payload('include_texts=1')
        self.assertNotIn(b'Vertraulicher Text',response.data)
        response,_=self.payload('include_texts=1&min_n=6')
        self.assertNotIn(b'Vertraulicher Text',response.data)
        query='focus_wave=2026&oe='+self.node('Bereich','A')['id']
        r=self.client.post('/p/1/report/notes?'+query,data=dict(csrf=self.csrf,theme='Thema',body='<script>redaktionell</script>'))
        self.assertEqual(r.status_code,302)
        response,_=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertNotIn(b'redaktionell',response.data)  # Legacy editorial notes are not part of V5.
        response,_=self.payload('oe='+self.node('Bereich','B')['id'])
        self.assertNotIn(b'redaktionell',response.data)

    def test_organisation_snapshots_preserve_previous_tree(self):
        csv='OE_Kürzel,Amt,Bereich,Team\na,AFA,Neu,Gleich\n'
        response=self.client.post('/organisation',data=dict(csrf=self.csrf,valid_from='2027-01-01',file=(io.BytesIO(csv.encode()),'oe.csv')))
        self.assertEqual(response.status_code,302)
        response,_=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertTrue(report_participation(response.data)['children'])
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
        self.assertNotIn(b'Berichtstexte bearbeiten',r.data)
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
        self.assertNotIn('← Zur App'.encode(),preview.data)
        download,_=self.payload('download=1')
        self.assertNotIn('← Zur App'.encode(),download.data)
        self.assertNotIn('BEFRAGUNGSSTUDIO · AUSWERTUNG'.encode(),download.data)
        self.assertNotIn(b'G\xc3\xbcltige Antworten:',download.data)
        self.assertIn('Zustimmung umfasst die Skalenwerte 4 und 5'.encode(),download.data)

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
        self.assertNotIn(b'Vertraulicher Text 2',response.data)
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
        self.assertIn(b'ci:false',response.data) # Standard aus.

    def test_complete_population_per_question_wave_and_scope(self):
        response,payload=self.payload()
        card=payload['cards'][0]
        for row in card['rows']+card['children']:
            self.assertTrue(row['complete_population'])
            self.assertIsNone(row['mean_ci95'])
            self.assertIsNone(row['top2_ci95'])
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
        self.assertIn('Wer eine Frage überspringt oder sich enthält, zählt bei dieser Frage nicht mit.',response.text)
        self.assertNotIn('Ohne auswertbare Antwort:',response.text)
        self.assertIn('Die Antworten von Leitungspersonen zählen nicht zum Ergebnis der Einheit, die sie leiten. Das gilt auch für die unterstellten Einheiten.',response.text)

    @unittest.skipUnless(shutil.which('node'),'Optionaler Entwicklungstest benötigt Node.js')
    def test_print_chart_snapshots_and_restore(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_print.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_root_selection_has_no_self_comparison_and_reading_notes_first(self):
        root=self.node('Amt','AFA')
        response,payload=self.payload('oe='+root['id'])
        self.assertEqual(payload['cards'][0]['comparisons'],[])
        self.assertNotIn('id="show-total"',response.text)
        self.assertIn("B('Lesehilfe','drawer(1)'",response.text)
        self.assertNotIn('<strong>Rücklauf:</strong>',response.text)
        self.assertNotIn('Vollständige Textantworten sind ausgeblendet.',response.text)
        self.assertEqual(payload['unit'],'AFA')
        with self.db() as c:c.execute("INSERT INTO report_notes VALUES(1,'','2026','Nächste Schritte','Bisherige Redaktion')")
        response,_=self.payload('oe='+root['id'])
        self.assertNotIn('Bisherige Redaktion',response.text)
        _,area=self.payload('oe='+self.node('Bereich','A')['id'])
        self.assertEqual([x['kind'] for x in area['cards'][0]['comparisons']],['total'])
        self.assertEqual(area['cards'][0]['comparisons'][0]['label'],'AFA')
        form=self.client.get('/p/1/results?focus_wave=2026').text
        self.assertNotIn('>Gesamtbefragung</option>',form)
        self.assertNotIn('>Kompakt</option>',form)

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
        self.assertIn('Wer eine Frage überspringt oder sich enthält, zählt bei dieser Frage nicht mit.'.encode(),response.data)
        self.assertEqual(row['abstentions'],0)
        self.assertEqual(row['invalid'],1)

    def test_topic_overviews_keep_suppressed_current_results_empty(self):
        # Die Frage hat historisch genügend Antworten, aktuell aber nur eine.
        with self.db() as c:
            c.execute("DELETE FROM answers WHERE source='q' AND wave='2026' AND feedback!='0'")
        response,payload=self.payload()
        self.assertEqual(payload['reference_wave'],'2026')
        self.assertEqual(payload['groups'][0]['scale'],[0])
        self.assertEqual([r['wave'] for r in payload['cards'][0]['rows']],['2024'])
        self.assertEqual(payload['cards'][0]['children'],[])
        self.assertNotIn(b'Vertraulicher Text',response.data)
        self.assertNotIn('overviews',payload)
        self.assertIn(b'function overview(',response.data)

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
        self.assertIn(b'OE-Vergleich in der Vertiefung',response.data)
        self.assertNotIn(b'id="show-parent"',response.data)
        self.assertEqual(comparisons[0]['label'],'A')
        self.assertEqual(comparisons[1]['label'],'AFA')

    @unittest.skipUnless(shutil.which('node'),'Optionaler Entwicklungstest benötigt Node.js')
    def test_topic_export_metrics_missing_values_and_legend_visibility(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_topic_exports.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
