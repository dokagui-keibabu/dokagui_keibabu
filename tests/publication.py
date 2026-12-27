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
# Only club-owned destinations may be used for social navigation.
# Judge the provenance of results in editorial review, never by matching a number.
CLUB_NOTE = 'https://note.com/dokagui_keibabu'
CLUB_ARTICLES = {
    'kyoto1600': CLUB_NOTE + '/n/n1242c96003dc',
    'kyoto3200': CLUB_NOTE + '/n/nbcc84c8fe2a0',
}
CLUB_LINKS = {CLUB_NOTE, *CLUB_ARTICLES.values()}
# Two specific citations requested for the Hopeful Stakes report only.
# Neither publisher is an official host or allowed in tool output.
HOPEFUL = 'report-hopeful-stakes.html'
HOPEFUL_CITATIONS = (
    '<a href="https://jra-van.jp/fun/tokusyu/g1/hopeful/stats.html">JRA-VAN｜ホープフルS 過去10年の傾向（2026年版）</a>',
    '<a href="https://navi-keiba.com/hopefulstakes">重賞ナビ｜ホープフルS（2026年版）</a>',
)
BLOCKED = re.compile(
    r'JRA[-ー]?VAN|netkeiba|競馬ラボ|うましる|重賞ナビ|競馬ブック|競馬キング|'
    r'日刊スポーツ|スポニチ|うまプラ|指数競馬|楽天競馬|東スポ|ラジオNIKKEI|'
    r'外部(?:公開)?(?:統計|集計)|第三者集計|(?<!https://)note\.com',
    re.I,
)


def check_text(text, context, *, navigation=False):
    if context == HOPEFUL:
        for citation in HOPEFUL_CITATIONS:
            text = text.replace(citation, '', 1)
    # Only these literal host entries in the isolated input-aid allowlist.
    # Do not exempt article text, URLs, research, or copied output.
    if context == 'track-reference.js':
        text = re.sub(
            r"(?m)^  const articleHosts = new Set\(\[.*?\]\);$",
            lambda m: m[0].replace("'news.netkeiba.com',", '').replace("'news.sp.netkeiba.com',", ''),
            text,
        )
    match = BLOCKED.search(text)
    assert not match, (context, match.group())
    for url in re.findall(r"""https?://[^\s'"<>]+""", text):
        if navigation and url in CLUB_LINKS:
            continue
        # Information lookup links in the independent, read-only input aid only.
        # These are not research/copy sources.
        if context == 'track-reference.js' and url in {
            'https://www.jma.go.jp/', 'https://sports.yahoo.co.jp/list/news?genre=keiba',
            'https://www.google.com/search',
        }:
            continue
        if context == 'weather-reference.js' and url in {
            'https://www.jma.go.jp/', 'https://www.data.jma.go.jp/',
        }:
            continue
        if url.startswith((BASE, 'https://www.googletagmanager.com/gtag/js?')):
            continue
        assert urlsplit(url).netloc in OFFICIAL, (context, url)


def check_files():
    excluded = set(re.findall(r'^  - (.+)$', (ROOT / '_config.yml').read_text(), re.M))
    assert '_research' in excluded
    assert (ROOT / '_research' / 'README.md').is_file()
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
        check_text(path.read_text(), rel, navigation=rel.endswith('.html'))
    return sorted(p for p in paths if p.startswith(('report-', 'courses/')))


def check_policy():
    # These are synthetic copy tests, not validation of the example figures.
    check_text('約192m 前走4角2〜3番手の8勝 勝ち馬8頭全てが前走4角5番手以内 '
               '17.1%対7.9% https://www.jra.go.jp/', 'official')
    check_text(CLUB_NOTE, 'navigation', navigation=True)
    check_text("  const articleHosts = new Set(['news.netkeiba.com','news.sp.netkeiba.com',]);", 'track-reference.js')
    try:
        check_text("const citation='https://news.netkeiba.com/example';", 'track-reference.js')
    except AssertionError:
        pass
    else:
        raise AssertionError('third-party citation outside the input-aid host allowlist')
    for citation in HOPEFUL_CITATIONS:
        check_text(citation, HOPEFUL)
        for context, sample in [('copy', citation), ('report-arima-kinen.html', citation),
                                (HOPEFUL, citation.replace('hopeful', 'other')),
                                (HOPEFUL, citation * 2)]:
            try:
                check_text(sample, context)
            except AssertionError:
                continue
            raise AssertionError((context, sample))
    for text, navigation in [(CLUB_NOTE, False), (CLUB_NOTE + '_other', True),
                             ('https://note.com/other', True), ('note.com/other', False),
                             ('https://www.jra.go.jp.example.org/', True),
                             ('第三者集計', False)]:
        try:
            check_text(text, 'negative example', navigation=navigation)
        except AssertionError:
            continue
        raise AssertionError(text)


def check_navigation(page, path):
    links = page.locator('a[href^="https://note.com/"]')
    destinations = links.evaluate_all("""links => links.map(a => {
        const navigation = a.closest('nav, [aria-labelledby="note-label"], .club-note') ||
                           a.textContent.includes('ドカ食い競馬部のnoteを読む');
        if (!navigation || a.closest('.research-source, #sources, .sources')) throw Error(a.outerHTML);
        return a.href;
    })""")
    assert CLUB_NOTE in destinations and set(destinations) <= CLUB_LINKS, path
    assert links.first.is_visible(), path
    if path in ('research.html', 'report-front-running.html', 'report-japan-cup.html',
                'report-champions-cup.html'):
        assert destinations.count(CLUB_NOTE) == 2, path
    if path.startswith('courses/'):
        key = page.locator('.action').get_attribute('href').split('course=')[-1]
        if key in CLUB_ARTICLES:
            assert CLUB_ARTICLES[key] in destinations, path


def check_articles(browser, pages):
    page = tab(browser, False)
    for width in (320, 390, 1280):
        page.set_viewport_size({'width':width, 'height':820})
        for path in pages:
            page.goto(BASE + path)
            check_navigation(page, path)
            if path.startswith('courses/'):
                assert page.locator('.overview dt').all_text_contents() == [
                    '枠順の利点と不利', '脚質・位置取り', '求められる能力']
                assert page.locator('.baseline a[href="#conditions"]').is_visible()
                assert page.locator('.overview dd').evaluate_all("""rows =>
                  rows.length === 3 && rows.every(row => {
                    const bold = [...row.querySelectorAll('strong')];
                    return bold.length > 0 && bold.every(el => el.innerText.trim() &&
                       Number(getComputedStyle(el).fontWeight) > Number(getComputedStyle(row).fontWeight));
                  })"""), path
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
    for path in ('index.html', 'research.html', 'courses.html', 'course_tb.html', 'pace.html'):
        page.goto(BASE + path)
        check_navigation(page, path)
    page.close()


def check_tools(browser):
    page = tab(browser)
    page.goto(BASE + HOPEFUL)
    conclusion = page.locator('#conclusion .takeaway').inner_text()
    assert page.locator('article .verdict').inner_text() == conclusion
    assert page.locator('details table').count() == 2
    for citation in HOPEFUL_CITATIONS:
        assert citation in page.content()
    page.goto(BASE + 'course_tb.html?course=nakayama2000')
    page.select_option('#race', 'hopeful')
    assert page.locator('#race-profile .race-essence').inner_text() == conclusion
    assert page.locator('.race-report-link').evaluate('a => a.href') == BASE + HOPEFUL
    # Match the report and the index to the same summary used by STEP 00 and copy.
    summaries = {'hopeful': conclusion}
    for race in ('jc', 'cc', 'asahi', 'hjf', 'hyogoGT'):
        page.goto(BASE + 'course_tb.html')
        course, path = page.evaluate('''race => [
          Object.keys(RACE_OPTIONS).find(k => RACE_OPTIONS[k].some(([id]) => id === race)),
          RACE_REPORTS[race].url
        ]''', race)
        page.goto(BASE + 'course_tb.html?course=' + course)
        page.select_option('#race', race)
        summaries[race] = page.locator('#race-profile .race-essence').inner_text()
        page.locator('.race-report-link').click()
        assert page.url == BASE + path
        assert page.locator('article .verdict').inner_text() == summaries[race], race
        if page.locator('#conclusion').count():
            assert page.locator('#conclusion .conclusion').inner_text() == summaries[race], race
        page.goto(BASE + 'research.html')
        summary = page.locator(f'article:has(h2 a[href="{path}"]) h2 + p')
        assert summary.inner_text() == summaries[race], race
    for key, url in CLUB_ARTICLES.items():
        page.goto(BASE + 'course_tb.html?course=' + key)
        assert page.locator('#research-content .club-note').get_attribute('href') == url
        check_navigation(page, key)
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
        if race in summaries:
            assert copy.count(summaries[race]) == 1, race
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
        if(report())throw Error("stale forecast");
        analyze();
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
    check_policy()
    articles = check_files()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check_articles(browser, articles)
        check_tools(browser)
        browser.close()
    assert not errors, errors
