"""Reference-wave semantics and offline V5 layout regressions."""
import re
import subprocess
import sys
from pathlib import Path
from unittest import TestCase

from report_overview import overview_cards
import test_oe_reports as fixture


class OverviewModelTests(TestCase):
    def test_delta_never_falls_back_or_compares_different_scales(self):
        a=dict(wave='W1',type='scale',top2=60,minimum=1,maximum=5,top_from=4,wording='Alt')
        b=dict(a,wave='W2',top2=72,wording='Neu')
        c=dict(b,wave='W3',top_from=5)
        result=overview_cards([dict(rows=[a,b,c])],['W1','W2','W3'],'W2')[0]
        self.assertEqual(result['delta'],12)
        self.assertTrue(result['changed'])
        self.assertIsNone(overview_cards([dict(rows=[a,c])],['W1','W2','W3'],'W3')[0]['delta'])
        self.assertIsNone(overview_cards([dict(rows=[a,b,c])],['W1','W2','W3'],'W3')[0]['delta'])
        missing=overview_cards([dict(rows=[a])],['W1','W2'],'W2')[0]
        self.assertIsNone(missing['current'])
        self.assertIsNone(missing['delta'])

    def test_offline_layout_navigation_and_wave_windows(self):
        result=subprocess.run(['node',str(Path(__file__).with_name('check_report_v5.cjs'))],
                              capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)


class OverviewReportTests(TestCase):
    setUp = fixture.OrganisationReportTests.setUp
    db = fixture.OrganisationReportTests.db
    payload = fixture.OrganisationReportTests.payload
    node = fixture.OrganisationReportTests.node

    def test_separate_pages_and_direct_question_links(self):
        response,payload=self.payload()
        self.assertIn('id="overview-page"',response.text)
        self.assertIn('id="detail-page"',response.text)
        self.assertIn('class="v5-stats"',response.text)
        self.assertIn('class="v5-meter"',response.text)
        self.assertIn('href="#q1"',response.text)
        self.assertIn('class="v5-question-stats"',response.text)
        self.assertLess(response.text.index('id="quantitative-overview"'),response.text.index('id="detail-page"'))

    def test_prototype_shell_uses_drawers_and_discrete_workspaces(self):
        response,payload=self.payload()
        source=response.text
        self.assertIn('class="report-top"',source)
        self.assertIn('class="hero"',source)
        self.assertIn('<dialog id="report-drawer"',source)
        self.assertIn('data-drawer="reading-help"',source)
        self.assertIn('data-drawer="save-options"',source)
        self.assertIn('id="detail-question"',source)
        self.assertIn('data-detail-question id="q1"',source)
        self.assertIn('id="slides-page"',source)
        self.assertIn('id="slide-pick"',source)
        self.assertNotIn('Interner Test · B&V',source)
        self.assertNotIn('Entwurf 05',source)
        self.assertIn('id="overview-title">Ergebnisse im Überblick',source)
