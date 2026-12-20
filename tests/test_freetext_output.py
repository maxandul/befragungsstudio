from v5_helpers import payload as report_payload
"""Integration checks at the public projection and retired report boundaries."""
import io
from pathlib import Path
import json
import zipfile
from unittest import TestCase

import test_freetext_review as fixture
from app import DEFAULT_MISSING, create_app
from freetext_output import for_legacy_report as for_report
from freetext_rules import counts, project


class OutputTests(TestCase):
    add = fixture.ReviewTests.add
    bundle = fixture.ReviewTests.bundle
    setUp = fixture.ReviewTests.setUp
    propose = fixture.ReviewTests.propose
    commit = fixture.ReviewTests.commit
    state = fixture.ReviewTests.state
    persist = fixture.ReviewTests.persist
    statement = fixture.ReviewTests.statement

    def unit(self, label='Office'):
        return next(u for u,r in self.group['reports'].items() if r['label']==label)

    def output(self,label='Office'):
        with self.db as c:
            c.execute('BEGIN')
            return for_report(c,1,'W',self.unit(label),DEFAULT_MISSING)

    def preview(self,label='Office'):
        return self.client.get('/p/1/freitext/vorschau/'+self.unit(label)+'?wave=W')

    def activate_revision(self):
        vid = self.persist()
        self.base = self.base.replace(self.vid,vid)
        self.vid = vid
        self.commit('release','')

    def test_no_automatic_release_and_no_internal_references(self):
        self.assertIsNone(self.output())
        self.assertEqual(self.preview().status_code,404)
        self.commit('release','')
        self.assertIn('Analysedaten bereit',self.client.get('/p/1/freitext').text)
        data=self.output()
        expected = json.loads((Path(__file__).parent/'fixtures'/'freitext_report.json').read_text(encoding='utf8'))
        self.assertEqual(expected,data)
        page=self.preview()
        self.assertEqual(page.status_code,200)
        self.assertIn('Zugehörige Aussagen',page.text)
        self.assertIn('Alle Aussagen (17)',page.text)
        for secret in (self.job,self.vid,self.a,self.ref,self.sensitive,'mail@example.org',
                       'A-T-1-', 'Sensible', 'Vertraulich', 'Zuordnung unsicher', 'Personenbezug',
                       *self.snapshot['sources'],*self.snapshot['scopes'].values()):
            self.assertNotIn(secret,json.dumps(data,ensure_ascii=False))
            self.assertNotIn(secret,page.text)
        summary, = [c for c in data['faelle'] if c['anzahl']==17]
        self.assertEqual(summary['personen'],1)
        ids = {s['id'] for s in summary['aussagen']}
        self.assertEqual(ids,{'A'+str(i) for i in range(1,18)})
        self.assertTrue(set(summary['beispiele'])<=ids)
        self.assertTrue(set(summary['gedanken'][0]['aussagen'])<=ids)
        self.assertEqual(self.client.get('/p/1/freitext/vorschau/'+self.unit()+'?wave=XXX').status_code,404)

    def test_hidden_canary_does_not_change_any_output(self):
        self.commit('release','')
        before = self.output()
        risk = self.data['aussagen'].pop('risk')
        self.activate_revision()
        self.assertEqual(before,self.output())
        self.data['aussagen']['secret'] = dict(risk,text='GEHEIM_987',fuehrung='Sperrfilter',
                                              quellen=[self.ref,self.sensitive])
        self.activate_revision()
        self.assertEqual(before,self.output())
        self.assertNotIn('GEHEIM_987',self.preview().text)

    def test_threshold_and_no_fallback_in_active_release(self):
        self.commit('release','')
        self.commit('statement','4',**self.statement('4',visibility='hide'))
        case, = [c for c in self.output()['faelle'] if c['anzahl']==16]
        self.assertEqual(case['ansicht'],'Liste')
        self.assertNotIn('gedanken',case)
        self.assertNotIn('beispiele',case)
        self.commit('statement','4',**self.statement('4'))
        self.assertIsNone(self.output())
        self.assertIsNotNone(self.output('Office / B'))
        self.assertEqual(self.preview().status_code,404)
        scope=self.snapshot['scopes'][self.unit()]
        name=scope+'/'+self.a
        self.commit('summary',name,summary=json.dumps(self.data['zusammenfassungen'][name]),confirmed='on')
        self.assertIsNotNone(self.output())
        self.assertIsNone(self.output('Office / A'))

    def test_six_links_one_example_and_three_levels_for_proposal(self):
        for summary in self.data['zusammenfassungen'].values():
            summary['gedanken'][0]['aussagen'] = [str(i) for i in range(6)]
            summary['beispiele'] = ['3','6','7']
        self.data['aussagen']['3'].update(art='Vorschlag',fuehrung='Direkte Führungskraft')
        self.activate_revision()
        for label in ['Office','Office / A','Office / A / T']:
            case, = [c for c in self.output(label)['faelle'] if c['anzahl']==17]
            refs = set(case['gedanken'][0]['aussagen'])
            self.assertEqual(len(refs),6)
            item, = [s for s in case['aussagen'] if s['art']=='Vorschlag']
            self.assertEqual(refs.intersection(case['beispiele']),{item['id']})
            self.assertEqual(item['fuehrung'],'Direkte Führungskraft')
            if label.endswith('/ T'):
                self.assertNotIn('herkunft',item)
        self.commit('statement','2',**self.statement('2',body='Neuer Wortlaut',supported='on'))
        self.assertIsNone(self.output())

    def test_distinct_weights_and_mixed_origin_protection(self):
        def source(person,question):
            return next(k for k,v in self.snapshot['sources'].items() if v['key'][1:]==[person,question])
        first,second,other = [source(*pair) for pair in [('A-T-1-','a'),('A-T-1-','b'),('A-T-2-','a')]]
        foreign=source('B-T-1-','a')
        self.data['sensible_quellen']={}
        for i,body,refs in [('0','Weniger Kontrolle',[first,second,other]),
                            ('1','Mehr Vertrauen',[first]),('2','Gemeinsamer Hinweis',[first,foreign])]:
            self.data['aussagen'][i].update(text=body,quellen=refs,art='Wunsch')
        self.activate_revision()
        items={s['text']:s for c in self.output()['faelle'] for s in c['aussagen']}
        self.assertEqual(items['Weniger Kontrolle']['personen'],2)
        self.assertEqual(items['Mehr Vertrauen']['personen'],1)
        self.assertNotIn('fuehrung',items['Mehr Vertrauen'])
        self.assertEqual(set(items['Gemeinsamer Hinweis']),{'art','id','text'})
        local={s['text']:s for c in self.output('Office / A')['faelle'] for s in c['aussagen']}
        self.assertEqual(local['Gemeinsamer Hinweis']['personen'],1)

    def test_stale_or_tampered_scope_fails_closed(self):
        self.commit('release','')
        with self.db as c:
            c.execute("UPDATE answers SET answer='Anders' WHERE feedback='A-T-1-'")
        self.assertIsNone(self.output())
        with self.db as c:
            c.execute("UPDATE answers SET answer='Text mail@example.org' WHERE feedback='A-T-1-'")
            self.snapshot['sources'][self.ref]['origins'][self.unit()]='Nicht erlaubt'
            c.execute('UPDATE ft_jobs SET snapshot=?',(json.dumps(self.snapshot),))
        self.assertIsNone(self.output())

    def test_old_routes_and_evidence_remain_inactive_after_restarting(self):
        for suffix in ('texts','texts/old','texts/old/download','wave-texts','wave-texts/old',
                       'wave-texts/old/part','wave-texts/old/part/download','wave-texts/old/download',
                       'wave-texts/old/overall-download','wave-texts/old/synthesis',
                       'wave-texts/old/synthesis.csv','wave-texts/old/concerns'):
            url='/p/1/'+suffix
            self.assertEqual(self.client.get(url).status_code,404)
            self.assertEqual(self.client.post(url,data={'csrf':self.csrf}).status_code,404)
        with self.db as c:
            c.execute("INSERT INTO report_evidence VALUES(1,?,'W','Erkenntnisse auf einen Blick','alt')",(self.unit(),))
            c.execute("INSERT INTO report_presets(project,name,settings,updated) VALUES(1,'Alt',?,1)",
                      (json.dumps(dict(include_texts=['1'],include_summaries=['1'],include_evidence=['1'])),))
        self.commit('release','')
        self.client=create_app(self.root).test_client()
        self.csrf=self.client.get('/session/csrf').json['csrf']
        self.assertNotIn('include_text',self.client.get('/p/1/results?load=1').location)
        query='?focus_wave=W&profile=oe&include_texts=1&include_summaries=1&include_evidence=1&print_mode=full'
        form=dict(csrf=self.csrf,theme='Erkenntnisse auf einen Blick',body='Einordnung')
        self.assertEqual(self.client.post('/p/1/report/notes'+query,data=dict(form,evidence='alt')).status_code,400)
        self.assertEqual(self.client.post('/p/1/report/notes'+query,data=form).status_code,302)
        self.assertEqual(self.db.execute("SELECT token FROM report_evidence").fetchone()[0],'alt')
        for suffix in ('/report'+query,'/report'+query+'&download=1','/report/editor'+query):
            page=self.client.get('/p/1'+suffix)
            self.assertEqual(page.status_code,200)
            self.assertEqual('Einordnung' in page.text,'/editor' in suffix)
            self.assertNotIn('mail@example.org',page.text)
            if '/editor' in suffix:
                self.assertNotIn('Gedanke 0',page.text)
            else:
                self.assertNotIn('Gedanke 0',page.text)
        result=self.client.post('/p/1/reports.zip'+query,data=dict(csrf=self.csrf,report_oe=self.unit()))
        self.assertEqual(result.status_code,200)
        with zipfile.ZipFile(io.BytesIO(result.data)) as archive:
            html=archive.read(archive.namelist()[0])
            self.assertNotIn(b'mail@example.org',html)
            self.assertNotIn(b'Gedanke 0',html)

    def test_report_uses_reference_wave_and_live_release_only(self):
        url='/p/1/report?wave=W'
        self.assertIsNone(report_payload(self.client.get(url).text)['freitext'])
        self.commit('release','')
        for suffix in ('', '&download=1', '&oe='+self.unit(), '&dimension=Amt&unit=Office'):
            page=self.client.get(url+suffix)
            self.assertEqual(page.status_code,200)
            self.assertIsNone(report_payload(page.text)['freitext'])
            self.assertNotIn('Gedanke 0', page.text)
            self.assertIn('Zugehörige Aussagen',page.text)
            self.assertNotIn('mail@example.org',page.text)
            self.assertNotIn('Sensibler Hinweis',page.text)
        other=self.client.get(url+'&oe='+self.unit('Office / B')).text
        self.assertNotIn('Gedanke 0',other)
        self.commit('statement','4',**self.statement('4',visibility='hide'))
        self.assertNotIn('Gedanke 4',self.client.get(url).text)
        with self.db as c:
            c.execute("UPDATE answers SET answer='Geändert' WHERE feedback='A-T-1-'")
        self.assertIsNone(report_payload(self.client.get(url).text)['freitext'])

    def test_package_reuses_wave_projection(self):
        from unittest.mock import patch
        from freetext_output import bundles
        self.commit('release','')
        with patch('freetext_output.bundles',wraps=bundles) as loader:
            response=self.client.post('/p/1/reports.zip?wave=W',data={
                'csrf':self.csrf,'report_oe':[self.unit(),self.unit('Office / B')]})
        self.assertEqual(response.status_code,200)
        self.assertEqual(loader.call_count,1)
        with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
            self.assertEqual(len(archive.namelist()),2)
            content=[archive.read(name) for name in archive.namelist()]
            self.assertEqual(sum(b'Gedanke 0' in html for html in content),0)
            for html in content:
                self.assertNotIn(b'mail@example.org',html)
                self.assertNotIn(b'Sensibler Hinweis',html)

    def test_large_disjoint_report_membership(self):
        sources={str(i):dict(person=str(i//2),berichte=['amt','left' if i%4<2 else 'right']) for i in range(10000)}
        data=dict(sensible_quellen={},aussagen={k:dict(ziel='q',quellen=[k],pruefung='') for k in sources})
        result=counts(project(data,sources),sources)
        self.assertEqual(result['amt/q']['personen'],5000)
        self.assertEqual(len(result['left/q']['aussagen']),5000)
        self.assertFalse(result['left/q']['aussagen'].keys() & result['right/q']['aussagen'].keys())

    def test_explicit_empty_release_omits_cases_and_reasons(self):
        self.data.update(aussagen={},themen={},zusammenfassungen={},
                         ausgelassen={k:'Kein Inhalt' for k in self.snapshot['sources']})
        self.activate_revision()
        self.assertEqual(self.output(),dict(einheit='Office',faelle=[]))
        self.assertNotIn('Kein Inhalt',self.preview().text)

    def test_new_case_at_seventeen_needs_its_own_text(self):
        self.data['aussagen']['16']['ziel']=self.b
        self.data['zusammenfassungen']={}
        self.activate_revision()
        self.assertTrue(all(c['ansicht']=='Liste' for c in self.output()['faelle']))
        self.commit('statement','16',**self.statement('16',target=self.a))
        self.assertIsNone(self.output())
        case=self.snapshot['scopes'][self.unit()]+'/'+self.a
        summary=dict(gedanken=[dict(text='Neue Zusammenfassung',aussagen=['0','16'])],
                     beispiele=['0','1','2'])
        self.commit('summary',case,summary=json.dumps(summary),confirmed='on')
        self.assertIn('Neue Zusammenfassung',self.preview().text)
        self.assertEqual(len(self.state().held),2)

    def test_scale_context_and_independent_topic_use_public_labels(self):
        title='Zugehörige Skalenfrage:\nKann ich mich einbringen?\n\nFreitextfrage:\nWas hilft dabei?'
        self.snapshot['manifest']['fragen'][self.a]=title
        with self.db as c:
            c.execute('UPDATE ft_jobs SET snapshot=?',(json.dumps(self.snapshot),))
        self.data['themen']['separate']=dict(titel='Arbeitszeiten',ziel='')
        self.data['aussagen']['extra']['ziel']='separate'
        self.activate_revision()
        cases={c['typ']:c for c in self.output()['faelle']}
        self.assertEqual(cases['Frage']['skalenfrage'],'Kann ich mich einbringen?')
        self.assertEqual(cases['Frage']['titel'],'Was hilft dabei?')
        self.assertEqual(cases['Thema']['titel'],'Arbeitszeiten')
        self.assertNotIn('separate',json.dumps(cases))
        self.assertNotIn('skalenfrage',cases['Thema'])
        self.assertEqual(cases['Thema']['anzahl'],1)
        self.assertIn('Abläufe',{s.get('unterthema') for s in cases['Frage']['aussagen']})


class ScaleLinkTests(TestCase):
    add = fixture.ReviewTests.add
    setUp = fixture.ReviewTests.setUp
    persist = fixture.ReviewTests.persist
    propose = fixture.ReviewTests.propose
    commit = fixture.ReviewTests.commit
    state = fixture.ReviewTests.state
    unit = OutputTests.unit

    def bundle(self):
        with self.db as c:
            c.execute("""INSERT INTO questions(project,source,canonical,label,type,missing)
                         VALUES(1,'scale','scale','Skala','scale','')""")
            c.execute("UPDATE questions SET text_parent='scale' WHERE source='a'")
            c.execute("""INSERT INTO answers
                SELECT project,wave,feedback,'scale','4',date,raw FROM answers WHERE source='a'""")
        return fixture.ReviewTests.bundle(self)

    def test_only_redigierte_target_with_visible_scale_card_is_linked(self):
        self.commit('release','')
        with self.db as c:
            c.execute('BEGIN')
            result=for_report(c,1,'W',self.unit(),DEFAULT_MISSING,scale_cards={'scale':'q1'})
            linked=[f for f in result['faelle'] if 'skalenkarte' in f]
            self.assertEqual(len(linked),1)
            self.assertEqual(linked[0]['skalenkarte'],'q1')
            self.assertEqual(linked[0]['anzahl'],17)
            invisible=for_report(c,1,'W',self.unit(),DEFAULT_MISSING,scale_cards={'other':'q2'})
            self.assertFalse(any('skalenkarte' in f for f in invisible['faelle']))
        page=self.client.get('/p/1/report?wave=W')
        self.assertEqual(page.status_code,200)
        self.assertIsNone(report_payload(page.text)['freitext'])
