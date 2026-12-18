"""Optional real-browser acceptance, using synthetic data only.

From the repository root:
    python -m pip install playwright
    python -m playwright install chromium
    python tests/browser_report_v5.py

Use --headed for a visible browser. No real database or remote server needed.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from test_report_freetext import FreetextViewTests
from test_report_slides import SlidesTests


def generate(directory):
    text = FreetextViewTests('test_projection_and_unique_canonical_records')
    try:
        text.setUp()
        text.commit('release', '')
        response = text.client.get('/p/1/report?wave=W&oe='+text.unit()+'&download=1')
        assert response.status_code == 200
        ft = directory / 'freitext.html'
        ft.write_bytes(response.data)
    finally:
        text.doCleanups()
    quantitative = SlidesTests('test_offline_composer_and_work_copy_state')
    try:
        quantitative.setUp()
        response, _ = quantitative.payload('download=1')
        assert response.status_code == 200
        quant = directory / 'quantitativ.html'
        quant.write_bytes(response.data)
    finally:
        quantitative.doCleanups()
    return ft, quant


def run(directory, headed=False, executable=None):
    from playwright.sync_api import sync_playwright, expect
    ft, quant = generate(directory)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not headed,
                                     **({'executable_path':executable} if executable else {}))
        ctx = browser.new_context(offline=True, accept_downloads=True, viewport={'width':1280,'height':900})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))

        def save(button, name):
            with page.expect_download(timeout=60000) as event:
                button.click()
            path = directory / name
            event.value.save_as(path)
            return path

        page.goto(ft.as_uri())
        expect(page.locator('#overview-page')).to_be_visible()
        data = json.loads(page.locator('#ft-report-data').text_content())
        case = next(f for f in data['faelle'] if f.get('gedanken'))
        page.locator('#freitext a[href="#aussagenverzeichnis"]').first.click()
        search = page.locator('[data-ft-filter="search"]')
        search.fill('Gedanke 0')
        record = page.locator('#ft-directory-results [data-ft-select]')
        expect(record).to_have_count(1)
        record.check()
        marked = record.get_attribute('data-ft-select')
        page.locator('[data-detail-mode="text"]').click()
        page.locator('[data-case-link="'+case['id']+'"]').click()
        expect(page.locator('#freitext-'+case['id'])).to_be_visible()
        page.locator('[data-slide-add="thought:'+case['id']+':0"]').click()
        page.locator('[data-page="slides"]').first.click()
        expect(page.locator('#slides')).to_be_visible()
        page.locator('#slides-title').fill('Zusammenfassung')
        page.locator('#slides-text').click()
        page.locator('#slides-blocks textarea').fill('Eigener Text <Test>')
        page.locator('#slides-new').click()
        page.locator('#slides-title').fill('Zweite Folie')
        page.locator('#slides-text').click()
        page.locator('#slides-blocks textarea').fill('Schluss')
        page.locator('#slides-count').select_option('2')
        page.locator('#slides-ci').check()
        page.locator('[data-drawer="save-options"]').click()
        expect(page.locator('#report-drawer')).to_be_visible()
        workcopy = save(page.locator('#report-save'), 'arbeitskopie.html')
        original = workcopy.read_text(encoding='utf-8')
        assert 'Sensibler Hinweis' not in original and 'mail@example.org' not in original
        page.goto(workcopy.as_uri())
        expect(page.locator('#slides-title')).to_have_value('Zweite Folie')
        expect(page.locator('#slides-count')).to_have_value('2')
        expect(page.locator('#slides-ci')).to_be_checked()
        expect(page.locator('[data-ft-filter="search"]')).to_have_value('Gedanke 0')
        expect(page.locator('#ft-directory-results [data-ft-select="'+marked+'"]')).to_be_checked()
        expect(page.locator('#slides-list .slides-list-row')).to_have_count(2)
        deck = save(page.locator('#slides-export'),'praesentation.html')
        source = deck.read_text(encoding='utf-8')
        assert case['gedanken'][0]['text'] in source
        assert all(s['text'] not in source for s in case['aussagen'])
        assert 'Eigener Text &lt;Test&gt;' in source
        assert 'ft-report-data' not in source and 'chart-data' not in source
        page.goto(deck.as_uri())
        expect(page.locator('#count')).to_have_text('1 / 2')
        page.locator('#next').click()
        expect(page.locator('#count')).to_have_text('2 / 2')
        page.keyboard.press('ArrowLeft')
        expect(page.locator('#count')).to_have_text('1 / 2')
        page.locator('#jump').select_option('1')
        expect(page.locator('#count')).to_have_text('2 / 2')
        if headed:
            page.locator('#full').click()
            page.wait_for_function('document.fullscreenElement !== null')
            page.locator('#full').click()
            page.wait_for_function('document.fullscreenElement === null')

        page.goto(quant.as_uri())
        page.locator('[data-page="detail"]').click()
        expect(page.locator('#q1')).to_be_visible()
        expect(page.locator('#q2')).not_to_be_visible()
        page.locator('#detail-question').select_option('q2')
        expect(page.locator('#q2')).to_be_visible()
        expect(page.locator('#q1')).not_to_be_visible()
        page.locator('#detail-question').select_option('q1')
        png = save(page.locator('[data-index="0"][data-png="wide"]:not([data-view])').first,'chart.png')
        assert png.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
        page.locator('[data-drawer="view-options"]').click()
        expect(page.locator('#report-drawer')).to_be_visible()
        expect(page.locator('#view-options')).to_be_visible()
        expect(page.locator('#reading-help')).not_to_be_visible()
        page.locator('[data-drawer-close]').click()
        page.locator('[data-drawer="save-options"]').click()
        archive = save(page.locator('#all-charts'),'charts.zip')
        page.locator('[data-drawer-close]').click()
        with ZipFile(archive) as z:
            assert z.namelist() and all(n.endswith('.png') for n in z.namelist())
        if not headed:
            assert page.pdf().startswith(b'%PDF')
        assert not errors, errors
        browser.close()
    print('Browserprüfung: Offline-Bericht, Freitextfilter, Arbeitskopie, Folien, PNG/ZIP und PDF erfolgreich.'
          if not headed else 'Browserprüfung inkl. Vollbild erfolgreich.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--headed',action='store_true')
    parser.add_argument('--executable',help='Optional: Pfad zu lokalem Chromium/Chrome')
    parser.add_argument('--output',type=Path,help='Optional: Testdateien behalten')
    args=parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True,exist_ok=True)
        run(args.output.resolve(),args.headed,args.executable)
    else:
        with tempfile.TemporaryDirectory(prefix='befragungsstudio-browser-v5-') as folder:
            run(Path(folder),args.headed,args.executable)
