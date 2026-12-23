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
        page.get_by_role('button',name='Ansicht',exact=True).click()
        expect(page.locator('#drawer')).not_to_contain_text('Unterthema')
        page.locator('#drawer').get_by_role('button',name='Schliessen').click()
        expect(page.get_by_role('heading',name='Ergebnisse im Überblick')).to_be_visible()
        data = json.loads(page.locator('#chart-data').text_content())['freitext']
        index,case = next((i,f) for i,f in enumerate(data['faelle']) if f.get('gedanken'))
        expect(page.locator('.summaryChip').first).to_have_text('Zusammenfassung')
        row = page.locator('.indexRow').nth(index)
        expect(row.locator('.total').first).to_have_text(str(len(case['gedanken'])), use_inner_text=True)
        expect(row.locator('.total').last).to_have_text(str(len(case['aussagen'])), use_inner_text=True)
        page.get_by_role('button', name='Zum Aussagenverzeichnis ›', exact=True).click()
        expect(page.locator('nav .nav.on')).to_have_text('Aussagenverzeichnis')
        expect(page.locator('#synthesis')).to_be_visible()
        expect(page.locator('#hits .summaryChip').first).to_be_visible()
        page.locator('#dirSearch').fill('Das ist sehr gut.')
        expect(page.locator('#hits .entry').first).to_be_visible()
        page.get_by_role('button',name='Vertiefung',exact=True).click()
        expect(page.locator('nav .nav.on')).to_have_text('Vertiefung')
        expect(page.get_by_role('button',name='‹ Zurück zum Überblick')).to_have_count(0)
        page.locator('.chooser').select_option(value='t'+str(index))
        expect(page.locator('.chooser option:checked')).to_have_text(case['bezeichnung'])
        expect(page.get_by_text(case['gedanken'][0]['text'],exact=True)).to_be_visible()
        page.locator('[data-key="'+str(index)+'-t0"]').click()
        page.get_by_role('button',name='Folien · 1').click()
        expect(page.get_by_role('heading',name='Meine Folien')).to_be_visible()
        page.get_by_role('button',name='Ansicht',exact=True).click()
        page.get_by_label('Herkunft in Bericht und Folien').uncheck()
        expect(page.get_by_label('Personenzahl bei Zusammenfassungen')).to_be_checked()
        page.locator('#drawer').get_by_role('button',name='Schliessen').click()
        expect(page.locator('#draftview')).not_to_contain_text('Herkunft:')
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
        page.locator('#drawer').get_by_role('button',name='Schliessen').click()
        check_comparisons(page)
        page.goto(quant.as_uri())
        check_slide_layout(page, save, directory)
        assert not errors, errors
        browser.close()
    print('Browserprüfung: Offline-Bericht, Freitextfilter, Arbeitskopie, Folien und Navigation erfolgreich.')


def check_comparisons(page):
    from playwright.sync_api import expect
    page.evaluate("""()=>{
      const r=last(0);
      C.data[0].o.push({...r,unit:'Direkt unterstellte Mitarbeitende',group_kind:'direct'},
        {...r,unit:'Bereich Test',reference:'parent'},{...r,unit:'Testamt',reference:'total'});
      C.data[0].references=C.data[0].o.filter(x=>x.reference).map(x=>({
        label:x.unit,kind:x.reference,rows:C.data[0].h
      }));
      number(0);drawer(0)
    }""")
    drawer=page.locator('#drawer')
    def option(label):
        return drawer.get_by_label(label, exact=True)
    parent=option('Übergeordnete OE')
    office=option('Amt')
    children=option('Unterstellte Einheiten und Gruppen')
    expect(parent).not_to_be_checked()
    expect(office).not_to_be_checked()
    expect(children).to_be_checked()
    table=page.locator('section:has([data-key="o0"])')
    expect(table).to_contain_text('Direkt unterstellte Mitarbeitende')
    expect(table).not_to_contain_text('Bereich Test')
    expect(table).not_to_contain_text('Testamt')
    parent.check()
    expect(table).to_contain_text('Bereich Test')
    expect(table).not_to_contain_text('Übergeordnete OE')
    expect(table).not_to_contain_text('Testamt')
    office.check()
    expect(table.locator('.referenceLine')).to_have_count(2)
    expect(table.locator('tbody')).not_to_contain_text('Testamt')
    expect(page.locator('main .chartctrl input')).to_have_count(0)
    page.wait_for_function("""() => {
      const lines=[...document.querySelectorAll('.referenceLine')];
      const body=document.querySelector('.refPlot tbody').getBoundingClientRect();
      return lines.every(l=>Math.abs(l.getBoundingClientRect().height-body.height)<1)
        && lines[0].offsetLeft!==lines[1].offsetLeft
    }""")
    assert page.evaluate("""()=>{
      const labels=[...document.querySelectorAll('.trend text')].map(t=>t.getBoundingClientRect());
      return labels.length>0 && labels.every((a,i)=>labels.slice(i+1).every(b=>
        a.bottom<=b.top || b.bottom<=a.top || a.right<=b.left || b.right<=a.left));
    }""")
    expect(table).to_contain_text('Testamt')
    parent.uncheck()
    children.uncheck()
    expect(table).not_to_contain_text('Bereich Test')
    expect(table).to_contain_text('Testamt')
    expect(table).not_to_contain_text('Direkt unterstellte Mitarbeitende')
    office.uncheck()
    expect(table).to_have_count(0)
    page.evaluate('S.dirty=false')


def check_slide_layout(page, save, directory):
    """Measure actual browser geometry, including the exported standalone HTML."""
    from playwright.sync_api import expect

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    def fits(frame):
        # Independent of fitFrame: test visible bounds after CSS transforms.
        metrics = frame.evaluate("""win => {
          const box=win.getBoundingClientRect(), footer=win.querySelector('footer').getBoundingClientRect();
          const parts=[...win.querySelectorAll('.inner p,.inner tr,.inner svg,.piece,.own,.inner h2')];
          const bounds=parts.map(e=>e.getBoundingClientRect());
          return [Math.round(box.width*9/16-box.height),parseFloat(getComputedStyle(win.querySelector('.inner')).fontSize),
                  Math.max(...bounds.map(r=>r.bottom-footer.top)),
                  Math.max(...bounds.map(r=>Math.max(box.left-r.left,r.right-box.right)))];
        }""")
        ratio, size, overlap, spill = metrics
        assert abs(ratio)<=1 and size>=18 and overlap<0 and spill<=1, metrics

    # Mixed chart with a confidence interval and a complete population.
    page.evaluate("""()=>{
      const r=last(0);
      r.complete_population=false;r.top2_ci95=[34,85];
      S.ci=true;number(0);
    }""")
    page.locator('[data-key="o0"]').click()
    page.locator('[data-key="h0"]').click()
    button('Folien · 2').click()
    frame=page.locator('#draftview')
    fits(frame)
    expect(frame.locator('.ciBar')).to_have_count(1)
    expect(frame).to_contain_text('Alle Eingeladenen')
    page.locator('#item0').click()
    oe=page.get_by_label('95%-Intervalle im OE-Vergleich auf der Folie')
    expect(oe).to_be_checked()
    expect(frame.locator('.range')).to_have_count(1)
    oe.uncheck()
    expect(frame.locator('.range')).to_have_count(0)
    assert page.evaluate('S.ci && S.chartSlides[0].ci')
    oe.check()
    fits(frame)
    page.locator('#item1').click()
    # Use real wrapping to find a small but still exportable font on this OS.
    sizes=page.evaluate("""()=>{
      const widths=[];
      for(let n=0;n<=25;n++){
        updateField('body',Array(n).fill('Diskussion').join(String.fromCharCode(10)));
        const win=document.querySelector('#draftview');
        widths.push([win.querySelector('svg').clientWidth,parseFloat(win.querySelector('.inner').style.fontSize)]);
        if(win.dataset.fit==='dense')break
      }
      return widths
    }""")
    assert any(width<850 and size==30 for width,size in sizes),sizes
    expect(frame).to_have_attribute('data-fit','dense')
    expect(page.locator('#slideStatus')).to_contain_text('Schrift')
    fits(frame)
    button('+ Eigene Folie').click()
    page.locator('textarea').fill('Punkt\n'*55)
    expect(frame).to_have_attribute('data-fit','overflow')
    expect(page.locator('#slideStatus')).to_contain_text('passt nicht')
    # A different selected slide must not hide a blocked slide from preflight.
    page.locator('#item0').click()
    downloads=[]
    page.on('download', lambda item: downloads.append(item))
    button('Präsentation exportieren').click()
    dialog=page.locator('#drawer')
    expect(dialog).to_contain_text('Folie 2')
    expect(dialog).to_contain_text('Folie 3')
    expect(button('Trotzdem exportieren')).to_have_count(0)
    assert not downloads
    dialog.get_by_role('button',name='Folie 3').click()
    page.locator('textarea').fill('Diskussion')
    expect(page.locator('#slideStatus')).to_be_hidden()
    fits(frame)
    button('Präsentation exportieren').click()
    expect(dialog).not_to_contain_text('Folie 3')
    deck=save(button('Trotzdem exportieren'),'layout.html')
    assert len(downloads)==1
    page.evaluate('S.dirty=false')
    page.goto(deck.as_uri())
    window=page.locator('.window:visible')
    for width,height in [(1366,768),(375,667)]:
        page.set_viewport_size(dict(width=width,height=height))
        for i in range(3):
            page.locator('.slidejump').select_option(str(i))
            fits(window)
            if i==0:
                expect(window.locator('.range')).to_be_visible()
                expect(window).to_contain_text('Alle Eingeladenen')
            if i==1:
                expect(window.locator('.ciBar')).to_be_visible()
            window.screenshot(path=directory/f'layout-{width}-{i+1}.png')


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
