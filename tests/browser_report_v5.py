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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from test_freetext_bottom_up import ReviewRouteTests
from test_report_slides import SlidesTests


def generate(directory):
    text = ReviewRouteTests('test_job_review_and_protection')
    try:
        text.setUp()
        text.test_job_review_and_protection()
        ft = directory / 'freitext.html'
        ft.write_bytes(text.public_html)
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

        def check_guide(with_text):
            page.get_by_role('button',name='Lesehilfe',exact=True).click()
            guide = page.locator('.readingGuide')
            expect(guide.get_by_text('Wer zählt mit?',exact=True)).to_be_visible()
            expect(guide.get_by_text('Textantworten',exact=True)).to_have_count(int(with_text))
            expect(guide).not_to_contain_text('Skalenwerte 4 und 5')
            viewport = page.viewport_size
            page.set_viewport_size({'width':375,'height':640})
            assert page.locator('#drawer').evaluate('(d)=>d.scrollWidth<=d.clientWidth')
            page.locator('#drawer').get_by_role('button',name='Schliessen').click()
            page.set_viewport_size(viewport)

        page.goto(ft.as_uri())
        check_guide(True)
        expect(page.get_by_role('heading',name='Ergebnisse im Überblick')).to_be_visible()
        data = json.loads(page.locator('#chart-data').text_content())['freitext']
        index,case = next((i,f) for i,f in enumerate(data['faelle']) if f.get('gedanken'))
        expect(page.locator('.summaryChip').first).to_have_text('Zusammenfassung')
        row = page.locator('.indexRow').nth(index)
        expect(row.locator('.total').first).to_have_text(str(len(case['gedanken'])), use_inner_text=True)
        expect(row.locator('.total').last).to_have_text(str(len(case['aussagen'])), use_inner_text=True)
        page.get_by_role('button', name='Zu den Textantworten ›', exact=True).click()
        expect(page.locator('.switch .on')).to_have_text('Textantworten')
        expect(page.locator('.textLayout')).to_be_visible()
        page.get_by_role('button',name='Alle Aussagen',exact=True).click()
        expect(page.locator('#synthesis')).to_be_visible()
        expect(page.locator('#hits .summaryChip').first).to_be_visible()
        page.locator('#dirSearch').fill('Das ist sehr gut.')
        expect(page.locator('#hits .entry').first).to_be_visible()
        page.get_by_role('button',name='Textantworten',exact=True).click()
        nav = page.locator('.rail button').nth(index)
        expect(nav).to_have_text(case['bezeichnung'])
        nav.click()
        expect(page.get_by_text(case['gedanken'][0]['text'],exact=True)).to_be_visible()
        page.locator('[data-key="'+str(index)+'-t0"]').click()
        page.get_by_role('button',name='Folien · 1').click()
        expect(page.get_by_role('heading',name='Meine Folien')).to_be_visible()
        page.locator('#heading').fill('Zusammenfassung')
        page.locator('textarea').fill('Eigener Text <Test>')
        page.get_by_role('button',name='+ Eigene Folie').click()
        page.locator('#heading').fill('Zweite Folie')
        page.locator('textarea').fill('Schluss')
        workcopy=save(page.get_by_role('button',name='Arbeitskopie speichern'),'arbeitskopie.html')
        original=workcopy.read_text(encoding='utf-8')
        assert 'Sensibler Hinweis' not in original and 'mail@example.org' not in original
        page.goto(workcopy.as_uri())
        expect(page.locator('#heading')).to_have_value('Zweite Folie')
        expect(page.locator('.deckrail button[id^="item"]')).to_have_count(2)
        deck=save(page.get_by_role('button',name='Präsentation exportieren'),'praesentation.html')
        source=deck.read_text(encoding='utf-8')
        assert case['gedanken'][0]['text'] in source
        assert all(s['text'] not in source for s in case['aussagen'])
        assert 'Eigener Text &lt;Test&gt;' in source
        assert 'chart-data' not in source
        page.goto(deck.as_uri())
        expect(page.locator('.window:visible footer b')).to_have_text('1 / 2')
        page.get_by_role('button',name='Weiter ›').click()
        expect(page.locator('.window:visible footer b')).to_have_text('2 / 2')
        page.keyboard.press('ArrowLeft')
        expect(page.locator('.window:visible footer b')).to_have_text('1 / 2')
        page.locator('.slidejump').select_option('1')
        expect(page.locator('.window:visible footer b')).to_have_text('2 / 2')
        if headed:
            page.get_by_role('button',name='Vollbild').click()
            page.wait_for_function('document.fullscreenElement !== null')
            page.get_by_role('button',name='Vollbild').click()
            page.wait_for_function('document.fullscreenElement === null')

        page.goto(quant.as_uri())
        check_guide(False)
        expect(page.get_by_role('heading',name='Ergebnisse im Überblick')).to_be_visible()
        expect(page.get_by_text('Themenvergleich',exact=True)).to_have_count(0)
        page.get_by_role('button',name='Vertiefung',exact=True).click()
        expect(page.locator('.chooser')).to_be_visible()
        page.get_by_role('button',name='Ansicht',exact=True).click()
        expect(page.locator('#drawer')).to_be_visible()
        expect(page.locator('#drawer').get_by_text('95%-Intervall der Zustimmung in der Vertiefung')).to_be_visible()
        page.get_by_role('button',name='Schliessen',exact=True).click()
        page.get_by_role('button',name='Speichern',exact=True).click()
        expect(page.locator('#drawer').get_by_role('button',name='Arbeitskopie speichern')).to_be_visible()
        expect(page.locator('#drawer').get_by_text('PNG',exact=False)).to_have_count(0)
        assert not errors, errors
        browser.close()
    print('Browserprüfung: Offline-Bericht, Freitextfilter, Arbeitskopie, Folien und Navigation erfolgreich.')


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
