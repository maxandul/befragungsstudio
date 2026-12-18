"""Exercise the exact offline files received by a separate analysis chat."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from freetext_exchange import export, prepare, unpack
from freetext_rules import check_summary, encode, review_hints, validate_statements, verify


class PromptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        inputs = [('p1','a',['top','unit']),('p1','b',['top']),
                  ('p2','a',['top','unit']),('p3','b',['top','unit'])]
        sources = [dict(key=['wave',person,question],canonical=question,parent='',
                        text='Antwort '+str(i),wording='Frage '+question,
                        allowed={scope:'Abteilung' for scope in scopes})
                   for i,(person,question,scopes) in enumerate(inputs)]
        snapshot = prepare(dict(reports={'top':{},'unit':{}},sources=sources))
        with ZipFile(BytesIO(export(snapshot))) as z:
            z.extractall(self.folder)
        self.manifest = self.read('auftrag.json')
        self.data = self.read('analyse.json')
        self.refs = list(snapshot['sources'])
        self.target = snapshot['questions']['a']
        self.unit = snapshot['scopes']['unit']
        self.top = snapshot['scopes']['top']

    def read(self, name):
        return json.loads((self.folder/name).read_text(encoding='utf-8'))

    def run_cli(self, *options):
        subprocess.run([sys.executable,'pruefen.py',*options],cwd=self.folder,check=True,capture_output=True)

    def save(self):
        (self.folder/'analyse.json').write_bytes(encode(self.data))

    def fill(self):
        item = dict(text='Weniger Kontrolle',art='Wunsch',ziel=self.target,
                    unterthema='',fuehrung='Direkte Führungskraft',
                    quellen=self.refs,pruefung='',grund='')
        self.data['sensible_quellen']={self.refs[3]:'Einzelfall'}
        self.data['aussagen']={'A1':item}
        for i in range(2,18):
            self.data['aussagen']['A'+str(i)]=dict(item,text='Gedanke '+str(i),quellen=[self.refs[0]])
        self.save()

    def test_documented_fragments_match_import_and_export_fields(self):
        guide = (self.folder/'ANLEITUNG.md').read_text(encoding='utf-8')
        language = (self.folder/'SPRACHREGELN.md').read_text(encoding='utf-8')
        self.assertIn('SPRACHREGELN.md',guide)
        self.assertIn('Direkte Führungskraft',language)
        self.assertIn('Öffnungszeiten',language)
        topics,statements,summaries = map(json.loads,re.findall(r'```json\n(.*?)\n```',guide,re.S))
        self.assertEqual(statements['A1']['quellen'],['Q1','Q2'])
        self.assertEqual(statements['A2']['quellen'],['Q1'])
        sources={key:dict(frage=question) for key,question in zip(('Q1','Q2','Q3','Q4'),('F1','F1','F1','F2'))}
        data=dict(self.data,themen=topics,aussagen=statements)
        validate_statements(data,dict(auftrag=data['auftrag'],fragen={'F1':'a','F2':'b'},quellen=sources))
        check_summary('B1/F3',summaries['B1/F3'],{'A'+str(i) for i in range(11,28)})
        ids=set()
        for path in (self.folder/'pakete').glob('Teil_*.json'):
            part=self.read(path)
            for ref,source in part['antworten'].items():
                self.assertEqual(part['ziel'],self.manifest['quellen'][ref]['frage'])
                self.assertEqual(set(source),{'frage','text'})
                self.assertNotIn(ref,ids)
                ids.add(ref)
        self.assertEqual(ids,set(self.refs))

    def test_case_material_filters_sources_before_deduplication_and_survives_resume(self):
        self.fill()
        self.run_cli('faelle')
        work=self.folder/'arbeit'
        work.mkdir()
        (work/'Teil_001.json').write_bytes(encode({'stand':1}))
        (self.folder/'privat.json').write_bytes(b'{}')
        self.run_cli('zwischenstand','--weiter','Fallliste neu berechnen')
        with ZipFile(self.folder/'Zwischenstand.zip') as z:
            self.assertNotIn('privat.json',z.namelist())
            self.assertIn('SPRACHREGELN.md',z.namelist())
            self.assertIn('arbeit/Teil_001.json',z.namelist())
            self.assertIn('WEITER.txt',z.namelist())
            self.assertFalse(any(name.startswith('faelle/') for name in z.namelist()))
            self.folder=self.folder/'next'
            z.extractall(self.folder)
        self.run_cli('faelle')
        paths=list((self.folder/'faelle').glob('Fall_*.json'))
        self.assertEqual(len(paths),2)
        for path in paths:
            case=self.read(path)
            unit=case['fall'].split('/')[0]
            entry=case['aussagen']['A1']
            self.assertEqual(entry['personen'],2)
            self.assertEqual(len(entry['personen_ids']),2)
            self.assertEqual(entry['fuehrung'],'Direkte Führungskraft')
            self.assertEqual(set(entry['quellen']),set(self.refs[:3] if unit==self.top else self.refs[::2]))
            self.assertNotIn(self.refs[3],path.read_text(encoding='utf-8'))
            self.data['zusammenfassungen'][case['fall']]=dict(
                gedanken=[dict(text='Drei Personen wünschen weniger Kontrolle.',aussagen=['A1','A2'])],
                beispiele=['A1','A3','A5'])
        self.save()
        self.run_cli('faelle')
        self.assertEqual(self.read('faelle/offen.json'),[])
        self.assertFalse(list((self.folder/'faelle').glob('Fall_*.json')))
        self.run_cli('kontrollieren')
        hints=self.read('kontrolle.json')
        self.assertEqual([h['personen_hinter_verweisen'] for h in hints],[2,2])
        for summary in self.data['zusammenfassungen'].values():
            summary['gedanken'][0].update(text='Die direkte Führungskraft soll weniger kontrollieren.',aussagen=['A1'])
        self.save()
        self.run_cli('kontrollieren')
        self.assertEqual(self.read('kontrolle.json'),[])
        self.run_cli('abschliessen')
        data,totals=unpack((self.folder/'Ergebnis.zip').read_bytes())
        self.assertEqual(data,self.data)
        self.assertEqual(verify(data,self.manifest),(totals,[]))

    def test_language_hints_flag_risks_without_rewriting_or_counting_times(self):
        self.fill()
        texts=['Ich habe eine Frage.', 'Aus Sicht einer Rückmeldung ist das gut.',
               'Die Mehrheit möchte das.', 'Eine Person hat das erwähnt.',
               'Termine bis 19 Uhr sind ungünstig.', 'Termine bis 19 Uhr sind ungünstig.',
               'Deshalb fehlt Zeit.', 'Die Straße ist gesperrt.']
        for i,text in enumerate(texts,1):
            self.data['aussagen']['A'+str(i)]['text']=text
        before=encode(self.data)
        hints=review_hints(self.data,self.manifest,{})
        self.assertEqual({h['stelle'] for h in hints},{'aussagen/A'+str(i) for i in (1,2,3,4,6,7,8)})
        self.assertEqual(before,encode(self.data))

    def test_source_crosscheck_keeps_content_private_and_flags_lost_meaning(self):
        from freetext_rules import source_hints
        self.fill()
        folder = self.folder/'pakete'
        for path in folder.glob('Teil_*.json'):
            part = self.read(path.relative_to(self.folder))
            if self.refs[0] in part['antworten']:
                part['antworten'][self.refs[0]] = dict(frage='Wie ist der Führungsstil?',
                                                      text='Gut, ausser bei W/N.')
                path.write_bytes(encode(part))
        self.data['aussagen']['A1']['text']='Die Führung ist gut.'
        self.data['sensible_quellen'][self.refs[0]]='Bezug prüfen'
        hints=source_hints(self.data,folder)
        self.assertEqual(len(hints),1)
        self.assertEqual(len(hints[0]['hinweise']),3)
        self.assertNotIn('W/N',str(hints))
        self.data['aussagen']['A1']['text']='Der Führungsstil ist gut, ausser bei W/N.'
        self.data['sensible_quellen'].clear()
        self.assertEqual(source_hints(self.data,folder),[])
