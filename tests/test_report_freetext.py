"""Recipient view: presentation derives solely from the released projection."""
import json
import re
import subprocess
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from unittest import TestCase

import test_freetext_output as fixture

class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=[]; self.links=[]; self.records=[]; self.selections=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if a.get('href','').startswith('#'):self.links.append(a['href'][1:])
        if 'data-ft-record' in a:self.records.append((a['data-case'],a['data-statement']))
        if 'data-ft-select' in a:self.selections.append(a['data-ft-select'])

class FreetextViewTests(TestCase):
    setUp=fixture.OutputTests.setUp
    add=fixture.OutputTests.add
    bundle=fixture.OutputTests.bundle
    propose=fixture.OutputTests.propose
    commit=fixture.OutputTests.commit
    state=fixture.OutputTests.state
    persist=fixture.OutputTests.persist
    statement=fixture.OutputTests.statement
    unit=fixture.OutputTests.unit
    output=fixture.OutputTests.output

    def test_projection_and_unique_canonical_records(self):
        url='/p/1/report?wave=W&oe='+self.unit()
        self.assertNotIn('id="ft-report-data"',self.client.get(url).text)
        self.assertNotIn('id="aussagenverzeichnis"',self.client.get(url).text)
        self.commit('release','')
        page=self.client.get(url).text
        data=json.loads(re.search(r'<script type="application/json" id="ft-report-data">(.*?)</script>',page,re.S)[1])
        self.assertEqual(data,self.output())
        parsed=Markup();parsed.feed(page)
        expected={(f['id'],a['id']) for f in data['faelle'] for a in f['aussagen']}
        self.assertEqual(set(parsed.records),expected)
        self.assertEqual(len(parsed.records),len(expected))
        self.assertTrue(all(n==1 for n in Counter(parsed.ids).values()))
        self.assertFalse(set(parsed.links)-set(parsed.ids))
        self.assertEqual(set(parsed.selections),{f+':'+a for f,a in expected})
        self.assertIn('Bezieht sich auf alle 17 Aussagen',page)
        self.assertIn('Wunsch aus der Befragung',page)
        self.assertNotIn('mail@example.org',page)
        self.assertLess(page.index('id="freitext"'),page.index('id="detail-page"'))
        self.assertGreater(page.index('id="freitext-details"'),page.index('id="detail-page"'))

    def test_filters_and_pagination_in_node(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_report_freetext.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
