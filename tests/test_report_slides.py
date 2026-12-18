"""Standalone presentation is a selected-only projection; editor is offline."""
import subprocess
from pathlib import Path
from unittest import TestCase

import test_oe_reports as fixture


class SlidesTests(TestCase):
    setUp=fixture.OrganisationReportTests.setUp
    db=fixture.OrganisationReportTests.db
    payload=fixture.OrganisationReportTests.payload
    node=fixture.OrganisationReportTests.node

    def test_offline_composer_and_work_copy_state(self):
        page,payload=self.payload()
        self.assertIn('id="report-save"',page.text)
        self.assertIn('id="report-workcopy-state"',page.text)
        self.assertIn('id="slides-preview"',page.text)
        self.assertIn('data-slide-add="q:0"',page.text)
        self.assertIn('id="slides-export"',page.text)
        self.assertTrue(payload['filename'].endswith('.html'))
        self.assertNotIn('Vertraulicher Text',page.text)

    def test_selected_only_projection_and_safe_workcopy_state(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_report_slides.cjs'))],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
