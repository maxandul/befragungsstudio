"""Recipient view: presentation derives solely from the released projection."""
import json
import subprocess
from pathlib import Path
from unittest import TestCase

import test_freetext_output as fixture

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
        from v5_helpers import payload
        self.assertIsNone(payload(self.client.get(url).text)['freitext'])
        self.commit('release','')
        page=self.client.get(url).text
        data=payload(page)['freitext']
        self.assertEqual(data,self.output())
        expected={(f['id'],a['id']) for f in data['faelle'] for a in f['aussagen']}
        self.assertEqual(len(expected),sum(len(f['aussagen']) for f in data['faelle']))
        self.assertNotIn('mail@example.org',page)
        # Exercise the actual released projection with the current renderer.
        result=subprocess.run(['node',str(Path(__file__).with_name('check_original_v5.cjs')),'--released'],
                              input=json.dumps(payload(page)),capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_filters_and_pagination_in_node(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_original_v5.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
