"""Offline integration checks for committed Pages files. Run from repo root."""
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://dokagui-keibabu.github.io/dokagui_keibabu/'
errors = []


def serve(route):
    url = route.request.url
    if not url.startswith(BASE):
        return route.abort()
    path = ROOT / (url.split('?')[0][len(BASE):] or 'index.html')
    if not path.is_file():
        errors.append(url)
        return route.abort()
    route.fulfill(path=path)


def tab(browser, js=True):
    page = browser.new_page(java_script_enabled=js, has_touch=True, is_mobile=True)
    page.set_default_timeout(4000)
    page.route('**/*', serve)
    page.on('pageerror', lambda e: errors.append(str(e)))
    return page


def metadata(page):
    return page.evaluate("""() => ({
      canonical:document.querySelector('link[rel=canonical]')?.href,
      title:document.title, h1:document.querySelector('h1')?.textContent,
      description:document.querySelector('meta[name=description]')?.content,
      robots:document.querySelector('meta[name=robots]')?.content || '',
      links:[...document.links].map(a=>a.href),
      ids:[...document.querySelectorAll('[id]')].map(e=>e.id)
    })""")


def sitemap(page, guides):
    urls = [n.text for n in ET.parse(ROOT/'sitemap.xml').findall('.//{*}loc')]
    expected = {'', 'pace.html','course_tb.html','research.html','courses.html',*guides}
    page.goto(BASE+'research.html')
    expected.update(page.locator('article h2 a[href^="report-"]').evaluate_all(
        'links=>links.map(a=>a.getAttribute("href"))'))
    assert len(set(urls)) == len(urls) and set(urls) == {BASE+p for p in expected}
    meta = {}
    for url in urls:
        page.goto(url)
        data = metadata(page)
        assert data['canonical'] == url and 'noindex' not in data['robots'].lower(), url
        meta[url] = data
    for url, data in meta.items():
        for link in data['links']:
            if urlsplit(link).hostname != urlsplit(BASE).hostname:
                continue
            target = link.split('#')[0].split('?')[0]
            if target == BASE+'index.html':
                target = BASE
            assert target in meta, (url,link)
            anchor = urlsplit(link).fragment
            assert not anchor or anchor in meta[target]['ids'], (url,link)
    for field in ['title','description','h1']:
        values = {meta[BASE+p][field] for p in guides+['courses.html']}
        assert all(values) and len(values)==len(guides)+1
    print(len(urls), 'canonical URLs, internal links and anchors checked')
    return meta


def check_layout(page):
    assert page.evaluate("""document.documentElement.scrollWidth<=innerWidth &&
      [...document.querySelectorAll('nav a,h1,h2,h3')].every(e=>e.getBoundingClientRect().right<=innerWidth+1)"""), page.url
    assert page.evaluate("""[...document.querySelectorAll('table,svg')].every(e=>{
      const box=e.parentElement;
      if(e.getBoundingClientRect().width<=box.clientWidth+1) return true;
      box.scrollLeft=box.scrollWidth;
      return box.scrollLeft>0;
    })"""), page.url


def main(browser):
    static = tab(browser, False)
    tool = tab(browser)
    tool.goto(BASE+'course_tb.html')
    courses = tool.evaluate('Object.fromEntries(Object.keys(RaceContext.courses).map(k=>[k,courseGuide(k).path]))')
    guides = list(courses.values())
    assert len(set(guides))==len(courses)
    meta = sitemap(static,guides)
    available = set()
    for venue in tool.locator('#venue option').evaluate_all('items=>items.map(o=>o.value)'):
        tool.select_option('#venue',venue)
        available.update(tool.locator('#course option').evaluate_all('items=>items.map(o=>o.value)'))
    assert available == set(courses)
    static.goto(BASE)
    static.locator('a[href="courses.html"]').first.click()
    assert static.url == BASE+'courses.html'
    for width in [320,390,1280]:
        static.set_viewport_size({'width':width,'height':850})
        for key, path in courses.items():
            check_layout(static)
            static.locator(f'main a[href="{path}"]').click()
            assert static.url == BASE+path
            static.locator('summary').evaluate_all('items=>items.forEach(x=>x.parentElement.open=true)')
            check_layout(static)
            assert static.locator('main table').count() and static.locator('main a[href^="https://"]').count()
            if width==320:
                tool.goto(BASE+path)
                assert tool.locator('.action').get_attribute('href') == '../course_tb.html?course='+key
                tool.locator('.action').click()
                tool.wait_for_url(BASE+'course_tb.html?course='+key)
                assert tool.input_value('#course')==key
                assert tool.evaluate("""selected().tb==='unknown' && selected().going==='unknown' &&
                  selected().cushion==='unknown' && document.querySelector('#season').value==='unknown' &&
                  selected().tags.position==='none' && selected().tags.clock==='none' &&
                  ['pace-formation','pace-pace','pace-shape'].every(id=>!document.getElementById(id).value)""")
                assert tool.get_attribute('#course-guide','href')==path
                text = ''.join(static.locator('main').text_content().split())
                selector = ('.course-map:not([hidden]), #long-map-note:not([hidden]), '
                            '#course-structure .coursepoint,#course-structure .stat,#research-content .research-card')
                for item in tool.locator(selector).all_text_contents():
                    assert ''.join(item.split()) in text,(key,item[:60])
                # The shared trip explanation must read in chronological order.
                phase_selector = '.structure-phases > .coursepoint'
                assert tool.locator(phase_selector).count() == static.locator(phase_selector).count() == 3
                assert tool.locator(phase_selector).all_text_contents() == static.locator(phase_selector).all_text_contents()
                for page in (tool, static):
                    assert page.evaluate("""() => {
                      const approach = [...document.querySelectorAll('.coursepoint > b')]
                        .find(b=>b.textContent.startsWith('発走から最初の'));
                      const phases = document.querySelector('.structure-phases');
                      return approach && phases &&
                        !!(approach.compareDocumentPosition(phases) & Node.DOCUMENT_POSITION_FOLLOWING) &&
                        phases.querySelectorAll('strong').length > 0;
                    }""")
                assert static.locator('svg').count()==tool.locator('.course-map:not([hidden]) svg').count()
                targets = tool.evaluate("""Array.from(document.querySelector('#race').options,
                    o=>RACE_REPORTS[o.value]?.url).filter(Boolean)""")
                assert static.locator('.reports a').count()==len(targets)
                for target in targets:
                    assert BASE+target in meta[BASE+path]['links'] and BASE+path in meta[BASE+target]['links']
                tool.locator('#course-guide').click()
                tool.wait_for_url(BASE+path)
                tool.locator('main a[href^="../pace.html?"]').click()
                tool.wait_for_url(BASE+'pace.html?course='+key)
                assert tool.evaluate("key=>state.course===key && state.bias==='none' && !state.formation && !state.pace && !state.shape", key)
            static.locator('main a[href="../courses.html"]').click()
            assert static.url==BASE+'courses.html'
        print(width, 'px, JavaScript disabled:',len(guides),'guides')
    for path in guides+['courses.html']:
        tool.goto(BASE+path)
        assert tool.locator('script[src="https://www.googletagmanager.com/gtag/js?id=G-1933TK31Y1"]').count()==1
        assert tool.evaluate("""dataLayer.filter(x=>x[0]==='config'&&x[1]==='G-1933TK31Y1').length===1 &&
          !dataLayer.some(x=>x[0]==='event')"""),path
        assert tool.get_attribute('meta[property="og:url"]','content')==BASE+path
        for kind,field in [('og:title','title'),('og:description','description'),
                           ('twitter:title','title'),('twitter:description','description')]:
            assert tool.get_attribute(f'meta[property="{kind}"],meta[name="{kind}"]','content')==meta[BASE+path][field]
    assert not errors,errors
    print('Content, course selection, metadata and GA4 queue OK')


if __name__=='__main__':
    with sync_playwright() as pw:
        main(pw.chromium.launch(executable_path=shutil.which('chromium')))
