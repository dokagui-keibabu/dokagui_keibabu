"""Offline actual-browser test with synthetic weather responses. No external requests."""
from datetime import datetime, timezone
from urllib.parse import urlsplit
from course_guides import BASE, serve, shutil, sync_playwright

TODAY = '2026-12-29'
FIXED = datetime(2026, 12, 29, 3, tzinfo=timezone.utc)

def weather(route):
    url = route.request.url
    host = urlsplit(url).hostname
    if host == 'www.jma.go.jp':
        headers = {'access-control-allow-origin': '*'}
        if '/forecast/data/forecast/130000.json' in url:
            data = [{
                'reportDatetime': TODAY+'T05:00:00+09:00',
                'timeSeries': [
                    {'timeDefines': [TODAY+'T06:00:00+09:00', '2026-12-30T00:00:00+09:00'],
                     'areas': [{'area': {'code':'130010'},'weathers':['曇り','晴れ']}]},
                    {'timeDefines': [TODAY+'T18:00:00+09:00'],
                     'areas': [{'area': {'code':'130010'},'pops':['70']}]}
                ]
            }]
            return route.fulfill(json=data,headers=headers)
        if url.endswith('/latest_time.txt'):
            return route.fulfill(body=TODAY+'T11:50:00+09:00',headers=headers)
        if '/point/44166/' in url:
            return route.fulfill(json={'20261229115000':{'precipitation1h':[1.5,0],'precipitation24h':[3.0,0]}},headers=headers)
        return route.abort()
    if host == 'www.data.jma.go.jp' and 'block_no=0371' in url:
        return route.fulfill(content_type='text/html; charset=utf-8',headers={'access-control-allow-origin':'*'},
            body='<h3>羽田（東京都) 2026年12月（日ごとの値）</h3><table id="tablefix1"><tr><th>日</th><th>降水量</th></tr>'+''.join(
                f'<tr><td>{d}</td><td>{"///" if d==22 else "1.0"}</td></tr>' for d in range(22,29))+'</table>')
    return serve(route)

def main(browser):
    for path in ('course_tb.html','pace.html'):
        page=browser.new_page()
        page.clock.install(time=FIXED)
        page.route('**/*',weather)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(BASE+path+'?course=ooi2000')
        if path=='pace.html':
            page.locator('#track').evaluate('(x)=>x.open=true')
        panel=page.locator('.dk-weather')
        panel.get_by_text('1時間 1.5 mm',exact=False).wait_for()
        assert '羽田' in panel.inner_text() and '70%' in panel.inner_text() and '18〜24時' in panel.inner_text()
        assert '6.0 mm（6/7日）' in panel.inner_text()
        for width in (320,390,1280):
            page.set_viewport_size({'width':width,'height':820})
            assert panel.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        page.locator('.dk-weather input').fill('2026-12-30')
        panel.get_by_text('前日 12/29',exact=False).wait_for()
        assert '晴れ' in panel.inner_text()
        page.locator('.dk-weather input').fill('2026-12-28')
        panel.get_by_text('過去日は対象外',exact=False).wait_for()
        assert '直近の実測' not in panel.inner_text()
        page.locator('.dk-weather input').fill(TODAY)
        panel.get_by_text('1時間 1.5 mm',exact=False).wait_for()
        if path=='course_tb.html':
            page.locator('#venue').select_option('nakayama')
        else:
            page.locator('#courseChoice').select_option('nakayama2000')
        panel.get_by_text('船橋（競馬場の実測ではありません）',exact=False).wait_for()
        assert '羽田' not in panel.inner_text() and '未取得' in panel.inner_text()
        if path=='course_tb.html':
            page.locator('.dk-weather input').fill('2027-01-04')
            assert page.locator('#season').input_value()=='1'
            assert '冬' in page.locator('#season-brief').inner_text()
            assert '散布する場合あり' in page.locator('.dk-frost-note').inner_text()
            assert page.locator('#dirt-treatment').input_value()=='未確認'
            page.locator('.dk-weather input').fill('2027-07-04')
            assert page.locator('#season').input_value()=='7'
            assert '夏' in page.locator('#season-brief').inner_text()
            assert '対象日の散布情報：未確認' in page.locator('.dk-frost-note').inner_text()
            page.locator('#course').select_option('nakayama2000')
            assert page.locator('#season').input_value()=='7'
            assert '野芝' in page.locator('#season-brief').inner_text()
            assert not page.locator('.dk-frost-note').is_visible()
        assert not errors,errors
        page.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        main(browser)
        browser.close()
