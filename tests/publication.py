"""Offline checks for public sources, mobile summaries and generated copy."""
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree

from course_guides import BASE, ROOT, errors, shutil, sync_playwright, tab

# Only the publishers of the official material. Do not allow arbitrary subdomains.
OFFICIAL = {
    'jra.jp', 'www.jra.go.jp', 'app.jra.jp', 'www.keiba.go.jp',
    'www.sonoda-himeji.jp', 'www.nagoyakeiba.com', 'www.urawa-keiba.jp',
}
BLOCKED = re.compile(
    r'JRA[-ー]?VAN|netkeiba|競馬ラボ|うましる|重賞ナビ|競馬ブック|競馬キング|'
    r'日刊スポーツ|スポニチ|うまプラ|指数競馬|楽天競馬|東スポ|ラジオNIKKEI|'
    r'外部(?:公開)?(?:統計|集計)|第三者集計|note\.com|約(?:192|377|444|502|292|700|350)m|'
    r'前走4角2〜3番手の8勝|勝ち馬8頭全てが前走4角5番手以内|17\.1%対7\.9%',
    re.I,
)


def check_text(text, context):
    match = BLOCKED.search(text)
    assert not match, (context, match.group())
    for url in re.findall(r"""https?://[^\s'"<>]+""", text):
        if url.startswith((BASE, 'https://www.googletagmanager.com/gtag/js?')):
            continue
        assert urlsplit(url).netloc in OFFICIAL, (context, url)


def check_files():
    excluded = set(re.findall(r'^  - (.+)$', (ROOT / '_config.yml').read_text(), re.M))
    for path in ROOT.glob('*.zip'):
        assert path.name in excluded, path
    urls = {loc.text for loc in ElementTree.parse(ROOT / 'sitemap.xml').findall('.//{*}loc')}
    paths = {url.removeprefix(BASE) or 'index.html' for url in urls}
    for path in [*ROOT.glob('*.html'), *ROOT.glob('courses/*.html'), *ROOT.glob('*.js')]:
        rel = path.relative_to(ROOT).as_posix()
        if rel in excluded:
            assert rel not in paths, rel
            continue
        if rel.endswith('.html'):
            assert rel in paths, rel
        check_text(path.read_text(), rel)
    return sorted(p for p in paths if p.startswith(('report-', 'courses/')))


def check_articles(browser, pages):
    page = tab(browser, False)
    for width in (320, 390, 1280):
        page.set_viewport_size({'width':width, 'height':820})
        for path in pages:
            page.goto(BASE + path)
            if path.startswith('courses/'):
                assert page.locator('.overview dt').all_text_contents() == [
                    '枠順の利点と不利', '脚質・位置取り', '求められる能力']
                assert page.locator('.baseline a[href="#conditions"]').is_visible()
                key = '.overview'
            else:
                assert page.locator('article .key-label').inner_text() == '結論'
                assert page.locator('article .verdict strong').count() == 1
                assert page.locator('main strong').count() >= 3
                key = '.verdict'
            box = page.locator(key).bounding_box()
            assert box and box['y'] + box['height'] <= 820, (path,width,box)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (path,width)
        print(width, 'px, JS off:', len(pages), 'summaries')
    page.close()


def check_tools(browser):
    page = tab(browser)
    page.goto(BASE + 'course_tb.html')
    # Exercise the real copy function without changing the desktop clipboard.
    results = page.evaluate("""async () => {
      const el = id => document.getElementById(id), rows = [];
      let copy;
      Object.defineProperty(navigator.clipboard, 'writeText', {value: async t => {copy=t}});
      for (const course of Object.keys(RaceContext.courses)) {
        venueEl.value=course.replace(/[0-9]+$/, '');
        changeVenue();
        courseSelectEl.value=course;
        changeCourse();
        for (const option of el('race').options) {
          el('race').value=option.value;
          for (const [tb, position, going, cushion] of [
              ['unknown','none','unknown','unknown'], ['flat','none','good','normal'],
              ['inner','front','slightly','hard'], ['outer','closer','bad','soft']]) {
            el('tb-'+tb).checked=el('tag-position-'+position).checked=true;
            el('going').value=going;
            el('cushion').value=cushion;
            render();
            copy='';
            await copyResult();
            const report=RACE_REPORTS[option.value];
            if (!copy || (report && !copy.includes(report.essence))) throw Error(course+option.value);
            rows.push([course,option.value,copy,el('research-content').textContent]);
          }
        }
      }
      return rows;
    }""")
    assert results
    for course,race,copy,content in results:
        check_text(copy + content, (course,race))
        assert 'undefined' not in copy and 'NaN' not in copy
    print('Course × race × settings:', len(results), 'copies')
    page.goto(BASE + 'pace.html')
    outputs = page.evaluate("""() => {
      const copies=[];
      for (const formation of ['tanki','kyogo']) for (const pace of ['S','M','H'])
      for (const shape of ['steady','lull']) for (const event of ['base','early','makuri'])
      for (const bias of ['none','front','closer']) {
        Object.assign(state,{formation,pace,shape,event,bias});
        update();
        copies.push(report());
      }
      return copies;
    }""")
    assert len(outputs)==108 and all(outputs)
    for text in outputs:
        check_text(text, 'pace')
    print('Pace:', len(outputs), 'copies')
    page.close()


if __name__ == '__main__':
    articles = check_files()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check_articles(browser, articles)
        check_tools(browser)
        browser.close()
    assert not errors, errors
