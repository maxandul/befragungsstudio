"""Synthetic full-wave imports exercising the HR editor through its HTTP boundary."""
from io import BytesIO
import json
import re
from unittest import TestCase
from zipfile import ZipFile

import test_freetext as fixture
from freetext_exchange import prepare, export, import_version
from freetext_review import Review
from freetext_rules import encode, verify
from text_analysis import digest


class ReviewTests(TestCase):
    add = fixture.AnalysisTests.add
    bundle = fixture.AnalysisTests.bundle

    def setUp(self):
        fixture.AnalysisTests.setUp(self)
        self.client.application.testing = True
        self.group = self.bundle()
        self.snapshot = prepare(self.group)
        self.snapshot.update(frozen=True,size='standard')
        export(self.snapshot)
        manifest = self.snapshot['manifest']
        self.job = manifest['auftrag']
        self.a,self.b = [self.snapshot['questions'][k] for k in ('a','b')]
        self.office = digest((('Amt','Office'),))
        refs = list(manifest['quellen'])
        ref = next(k for k,r in self.snapshot['sources'].items() if r['key'][1:] == ['A-T-1-','a'])
        self.ref = ref
        items = {str(i): dict(text='Gedanke '+str(i), art='Wunsch',ziel=self.a,unterthema='',
                 fuehrung='',quellen=[ref],pruefung='',grund='') for i in range(17)}
        items['0'].update(pruefung='empfohlen',grund='Zuordnung unsicher')
        items['risk'] = dict(items['1'],text='Sensibler Hinweis',pruefung='sensibel',grund='Vertraulich')
        items['extra'] = dict(items['1'],text='Andere Frage',ziel=self.b)
        items['extra']['quellen'] = [r for r in refs if r!=ref]
        self.sensitive = items['extra']['quellen'][0]
        self.data = dict(version=4,auftrag=self.job,themen={'u':dict(titel='Abläufe',ziel=self.a)},
                         aussagen=items,ausgelassen={},sensible_quellen={self.sensitive:'Personenbezug'},
                         zusammenfassungen={})
        items['1']['unterthema']='u'
        _,pending = verify(self.data,manifest,False)
        self.assertEqual(len(pending),3)
        self.first = pending[0]
        for case in pending:
            self.data['zusammenfassungen'][case]=dict(gedanken=[dict(text='Bisheriger Text',aussagen=['0','1'])],
                                                       beispiele=['1','2','3'])
        with self.db as c:
            c.execute('''INSERT INTO ft_jobs(id,project,wave,office,format,content_hash,scope_hash,snapshot)
                      VALUES(?,1,'W',?,4,?,?,?)''',(self.job,self.office,self.group['content_hash'],
                                                   self.group['scope_hash'],json.dumps(self.snapshot)))
        self.vid = self.persist()
        self.base = f'/p/1/freitext/{self.job}/pruefung/{self.vid}'

    def persist(self):
        totals,_ = verify(self.data,self.snapshot['manifest'])
        stream = BytesIO()
        with ZipFile(stream,'w') as z:
            z.writestr('analyse.json',encode(self.data))
            z.writestr('zahlen.json',encode(totals))
        with self.db as c:
            c.execute('BEGIN IMMEDIATE')
            job = c.execute("SELECT * FROM ft_jobs WHERE id=?",(self.job,)).fetchone()
            return import_version(c,job,self.group,stream.getvalue())[0]

    def state(self):
        return Review(self.db,self.vid,self.snapshot)

    def propose(self, objtype, key, **fields):
        url = self.base+'?edit='+objtype+'&key='+key
        get = self.client.get(url if objtype!='release' else self.base)
        self.assertEqual(get.status_code,200)
        rev = re.search('name="revision" type="hidden" value="(.*?)"',get.text)[1]
        data = dict(csrf=self.csrf,revision=rev,**fields)
        preview = self.client.post(url,data=data)
        self.assertEqual(preview.status_code,200,preview.text[-750:])
        data['confirm']=re.search('name="confirm" value="(.*?)"',preview.text)[1]
        return url,data,preview.text

    def commit(self, objtype, key, **fields):
        url,data,html = self.propose(objtype,key,**fields)
        r = self.client.post(url,data=data)
        self.assertEqual(r.status_code,303,r.text[-500:])
        return html

    def statement(self,key,**changes):
        row = self.state().statements[key]
        return {**{k:row[k] for k in ('target','subtopic','body','leadership','kind')},
                'visibility':'show',**changes}

    def test_dashboard_search_status_and_originals(self):
        home = self.client.get(self.base)
        self.assertIn('Prüfung erforderlich',home.text)
        self.assertIn('Zuordnung unsicher',home.text)
        self.assertIn('Personenbezug',home.text)
        self.assertIn('Vertraulich',home.text)
        page=self.client.get(self.base+'?q=sensibler&kind=statement')
        self.assertIn('Sensibler Hinweis',page.text)
        self.assertNotIn('Bisheriger Text',page.text)
        self.assertIn('mail@example.org',self.client.get(self.base+'?edit=statement&key=0').text)
        self.assertEqual(self.client.get(self.base.replace('/p/1/','/p/999/')).status_code,404)

    def test_preview_rolls_back_and_is_bound_to_content_revision_and_links(self):
        fields = self.statement('0',body='Neue Fassung',supported='on')
        url, data, html = self.propose('statement','0',**fields)
        self.assertEqual(html.count('Geänderte Aussage in Abschnitt 1'),3)
        self.assertFalse(self.state().pending)
        self.assertEqual(self.state().statements['0']['body'],'Gedanke 0')
        for bad in [dict(body='Andere Fassung'),dict(quellen='new'),dict(confirm='bad')]:
            self.assertEqual(self.client.post(url,data={**data,**bad}).status_code,400)
        self.commit('topic','u',label='Verfahren')
        self.assertEqual(self.client.post(url,data=data).status_code,400)
        self.assertFalse(self.state().pending)
        self.commit('statement','0',**fields)
        self.assertEqual(len(self.state().pending),3)
        self.assertEqual(self.state().statements['0']['refs'],[self.ref])
        self.assertEqual(self.persist(),self.vid)
        self.assertEqual(self.state().statements['0']['body'],'Neue Fassung')

    def test_move_17_to_16_and_back_reopens_only_required_cases(self):
        html=self.commit('statement','4',**self.statement('4',target=self.b))
        self.assertIn('17 → 16',html)
        self.assertIn('Zusammenfassung entfällt',html)
        self.assertFalse(self.state().pending)
        self.assertEqual(self.state().statements['4']['refs'],[self.ref])
        self.commit('statement','4',**self.statement('4',target=self.a))
        self.assertEqual(len(self.state().pending),3)
        self.commit('summary',self.first,summary=json.dumps(self.data['zusammenfassungen'][self.first]),confirmed='on')
        self.assertEqual(len(self.state().pending),2)

    def test_excluded_source_and_statement_do_not_block_clean_reports(self):
        self.commit('release','')
        s=self.state()
        self.assertNotIn('risk',set().union(*s.cases.values()))
        self.assertFalse(any(self.sensitive in refs for case in s.cases.values() for refs in case.values()))
        self.assertEqual(self.db.execute('SELECT version FROM ft_active').fetchone()[0],self.vid)
        self.commit('source',self.sensitive,decision='clear')
        self.assertTrue(any(self.sensitive in refs for case in self.state().cases.values() for refs in case.values()))
        self.commit('source',self.sensitive,decision='exclude')
        self.commit('statement','risk',**self.statement('risk',reviewed='on'))
        self.assertEqual(len(self.state().pending),3)

    def test_unrelated_wording_and_pure_label_edits_keep_summaries(self):
        self.commit('statement','9',**self.statement('9',body='Geändert',supported='on'))
        self.commit('statement','1',**self.statement('1',kind='Vorschlag',leadership='Direkte Führung'))
        self.assertFalse(self.state().pending)
        self.commit('statement','1',**self.statement('1',kind='Wunsch',meaning='on'))
        self.assertEqual(len(self.state().pending),3)

    def test_summary_only_accepts_case_links_and_edits_one_scope(self):
        url = self.base+'?edit=summary&key='+self.first
        page = self.client.get(url)
        rev = re.search('name="revision" type="hidden" value="(.*?)"',page.text)[1]
        summary = self.data['zusammenfassungen'][self.first]
        summary['beispiele'] = ['extra','2','3']
        r=self.client.post(url,data=dict(csrf=self.csrf,revision=rev,summary=json.dumps(summary),confirmed='on'))
        self.assertEqual(r.status_code,400)
        summary['beispiele'][0]='5'
        self.commit('summary',self.first,summary=json.dumps(summary),confirmed='on')
        self.assertEqual(sum('5' in s['beispiele'] for s in self.state().summaries.values()),1)

    def test_reimport_requires_explicit_switch(self):
        self.commit('release','')
        self.data['aussagen']['0']['text']='Anders'
        new=self.persist()
        self.assertNotEqual(new,self.vid)
        self.assertEqual(self.db.execute('SELECT version FROM ft_active').fetchone()[0],self.vid)
        self.base=self.base.replace(self.vid,new)
        self.assertIn('ersetzt die freigegebene Auswertung',self.commit('release',''))
        self.assertEqual(self.db.execute('SELECT version FROM ft_active').fetchone()[0],new)

    def test_only_affected_units_are_held_during_release(self):
        self.commit('statement','0',**self.statement('0',body='Überarbeitet',supported='on'))
        state = self.state()
        self.assertEqual({state.reports[s] for s in state.ready},{'Office / B'})
        preview = self.commit('release','')
        self.assertIn('1 von 4 Berichtseinheiten freigeben',preview)
        self.assertEqual(len(self.state().held),3)
        self.assertIn('zurückgehalten',self.client.get(self.base).text)

    def test_live_example_wording_and_confirmed_exclusion(self):
        self.commit('statement','2',**self.statement('2',body='Nur Beispiel',supported='on'))
        self.assertFalse(self.state().pending)
        self.commit('statement','2',**self.statement('2',visibility='hide'))
        state = self.state()
        self.assertTrue(all('2' not in case for case in state.cases.values()))
        self.assertFalse(state.pending)
        self.assertFalse(any(t['kind']=='summary' for t in state.tasks()))
        self.assertEqual(state.statements['2']['refs'],[self.ref])

    def test_same_counts_but_updated_source_basis_still_requires_review(self):
        # A second answer by the same person backs an existing statement.
        ref = next(k for k,r in self.snapshot['sources'].items() if r['key'][1:]==['A-T-1-','b'])
        self.data['aussagen']['0']['quellen'].append(ref)
        self.data['sensible_quellen'][ref]='Bitte prüfen'
        new = self.persist()
        self.base = self.base.replace(self.vid,new)
        self.vid = new
        html = self.commit('source',ref,decision='clear')
        self.assertIn('17 → 17',html)
        self.assertEqual(len(self.state().pending),3)

    def test_requires_support_and_rejects_stale_wave(self):
        url = self.base+'?edit=statement&key=0'
        rev = re.search('name="revision" type="hidden" value="(.*?)"',self.client.get(url).text)[1]
        data = dict(csrf=self.csrf,revision=rev,**self.statement('0',body='Neu',reviewed='on'))
        self.assertEqual(self.client.post(url,data=data).status_code,400)
        self.assertFalse(self.state().flags['statement','0']['resolved'])
        with self.db as c:
            c.execute("UPDATE answers SET answer='Neu' WHERE feedback='A-T-1-'")
        self.assertEqual(self.client.get(self.base).status_code,400)
        self.assertEqual(self.client.post(url,data=dict(data,supported='on')).status_code,400)
        self.assertEqual(self.state().statements['0']['body'],'Gedanke 0')

    def test_waiting_is_not_excluded_until_hr_decides(self):
        self.data['aussagen']['indirect']=dict(self.data['aussagen']['extra'],quellen=[self.sensitive])
        vid=self.persist()
        self.base=self.base.replace(self.vid,vid)
        self.vid=vid
        def status():
            return next(t['status'] for t in self.state().tasks() if t['key']=='indirect')
        self.assertEqual(status(),'waiting')
        listing=self.client.get(self.base+'?status=waiting').text
        self.assertIn('Originalantwort prüfen',listing)
        self.assertIn('key='+self.sensitive,listing)
        self.commit('source',self.sensitive,decision='exclude')
        self.assertEqual(status(),'excluded')
        self.commit('source',self.sensitive,decision='clear')
        self.assertEqual(status(),'ready')

    def test_correction_error_and_preview_back_preserve_draft(self):
        url=self.base+'?edit=statement&key=0&status=recommended'
        revision=re.search('name="revision" type="hidden" value="(.*?)"',self.client.get(url).text)[1]
        form=dict(csrf=self.csrf,revision=revision,**self.statement('0',body='Neu & präzise',reviewed='on'))
        page=self.client.post(url,data=form)
        self.assertEqual(page.status_code,400)
        self.assertIn('Neu &amp; präzise',page.text)
        self.assertIn('Noch nicht gespeichert',page.text)
        self.assertIn('status=recommended',page.text)
        self.assertFalse(self.state().flags['statement','0']['resolved'])
        form.update(supported='on')
        self.assertIn('Zurück zum Bearbeiten',self.client.post(url,data=form).text)
        back=self.client.post(url,data=dict(form,back='1'))
        self.assertEqual(back.status_code,200)
        self.assertIn('Neu &amp; präzise',back.text)
        self.assertFalse(self.state().pending)

    def test_history_compares_to_last_confirmation_in_each_unit(self):
        def editor(case):
            return self.client.get(self.base+'?edit=summary&key='+case).text
        self.commit('statement','0',**self.statement('0',body='Zwischenstand',supported='on'))
        self.assertIn('Prüfe Abschnitt 1',editor(self.first))
        self.commit('summary',self.first,summary=json.dumps(self.data['zusammenfassungen'][self.first]),confirmed='on')
        self.commit('statement','0',**self.statement('0',body='Neue Aussage',supported='on'))
        self.assertIn('<small>Bisher</small> Zwischenstand',editor(self.first))
        other=next(k for k in self.data['zusammenfassungen'] if k!=self.first)
        self.assertIn('<small>Bisher</small> Gedanke 0',editor(other))
        self.commit('statement','risk',**self.statement('risk',reviewed='on'))
        self.assertIn('Personen 0 → 1',editor(self.first))
        self.commit('statement','1',**self.statement('1',visibility='hide'))
        self.assertIn('Personen 1 → 0',editor(self.first))
        self.assertIn('Sie war als Beispiel',editor(self.first))
