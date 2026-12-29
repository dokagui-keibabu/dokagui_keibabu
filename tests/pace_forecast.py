"""Run from the repo root with python -B tests/pace_forecast.py (offline Chromium)."""
import json
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from course_guides import BASE, errors, serve


def transfer(page, selector='a[data-transfer]'):
    link = page.locator(selector).first
    target = link.evaluate('a=>a.href')
    link.click()
    # course_tb.html restores incoming controls on DOMContentLoaded.
    page.wait_for_url(target, wait_until='domcontentloaded')


def forecast(page):
    page.click('#analyze')
    assert page.is_visible('#result') and not page.is_visible('#grades')
    assert page.locator('#result [data-section]').count() == 4
    assert page.locator('[data-section="02"] p').count()==1
    assert not page.locator('#result select,#result input').count()
    text = page.input_value('#copyText')
    assert all(x not in text for x in ('2軸', '位置｜', 'スタミナ｜', 'undefined', 'NaN', '＋＋'))
    assert page.evaluate("""text=>Array.from(document.querySelectorAll('#result .verdict, #result .recommend'))
        .every(el=>text.includes(el.innerText.replaceAll('\\n','：')))""", text)
    paragraph=page.locator('[data-section="02"] p')
    assert paragraph.inner_text().replace('\n','') in text.replace('\n','')
    return text


def invalidated(page):
    assert not page.is_visible('#result') and not page.input_value('#copyText')
    assert not page.is_visible('#copy') and page.is_disabled('#save')


def hopeful(page, width):
    page.set_viewport_size({'width': width, 'height': 850})
    page.goto(BASE+'course_tb.html?course=nakayama2000')
    for key, value in dict(race='hopeful', going='slightly', season='12', cushion='semiSoft',
                           formation='tanki', pace='S', shape='lull').items():
        prefix = 'pace-' if key in ('formation','pace','shape') else ''
        page.select_option('#'+prefix+key, value)
    for key in ('tb-outer','tag-inside-insidebad','tag-clock-fast','tag-finish-quick'):
        page.click('label[for="'+key+'"]')
    transfer(page)
    invalidated(page)
    assert page.is_disabled('#analyze') and page.locator('#season').count()==0
    assert '中山' in page.inner_text('#trackSummary')
    page.click('#event [data-value=base]')
    s = forecast(page)
    assert all(v in s for v in ('ホープフルステークス', '稍重', 'やや柔らかめ', '非常に速い',
                                '上がりが速い', '有利になりやすい脚質：逃げ・先行', '傷んだ内を避け',
                                '収録資料に該当する参考レースなし', '単騎・S・中緩み型'))
    assert '12月' not in s and page.evaluate('state.season')=='12'
    assert 'マイラーズ' not in s and '宝塚記念' not in s
    assert '前方の位置取りの利を保ったまま' in s and '折り合いと再加速の鋭さ' in s
    assert '卓越した末脚' in page.inner_text('[data-section="03"]') and '卓越した末脚' in s
    page.click('#pace [data-value=H]')
    h = forecast(page)
    assert '速い序盤に耐える力と、再加速後の持続力' in h
    page.click('#pace [data-value=M]')
    invalidated(page)
    m = forecast(page)
    assert '単騎・M・中緩み型' in m and '条件次第：中団' in m and m != s
    assert '追走力と終盤の余力の両立' in m and '平均ペースの追走' in m
    page.click('#copy')
    page.wait_for_function("document.querySelector('#copyStatus').textContent.includes('コピーしました')")
    assert page.evaluate('navigator.clipboard.readText()') == m
    page.click('#track > summary')
    page.select_option('#bias', 'closer')
    invalidated(page)
    page.click('#event [data-value=early]')
    f = forecast(page)
    assert '動く1頭' in f and '後方有利' in f
    page.click('.research summary:first-child')
    assert page.is_visible('#grades') and page.locator('.mark.adjusted').count()
    assert page.locator('.mark.changed').count()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    transfer(page,'#track a[data-transfer]')
    for key, value in [('race','hopeful'),('going','slightly'),('cushion','semiSoft'),('season','12'),
                       ('course','nakayama2000'),('pace-pace','M'),('pace-formation','tanki'),('pace-shape','lull')]:
        assert page.input_value('#'+key)==value
    for key in ('tb-outer','tag-inside-insidebad','tag-clock-fast','tag-finish-quick','tag-position-closer'):
        assert page.is_checked('#'+key)
    assert '早め押し上げ' in page.inner_text('#transfer-event')
    transfer(page)
    assert forecast(page)==f
    page.click('#reset')
    invalidated(page)
    assert page.is_disabled('#analyze')
    assert page.locator('.inputs button[aria-pressed=true]').count()==0
    assert not page.is_visible('#courseChoice')
    assert '未指定' not in page.inner_text('.inputs')
    for key,value in [('formation','tanki'),('pace','S'),('shape','lull'),('event','base')]:
        assert page.is_disabled('#analyze')
        page.click(f'#{key} [data-value="{value}"]')
    assert '後続の動きなし' in forecast(page)
    print(width, 'px: Hopeful S/M/H, clipboard, two-way transfer, unknowns and reset OK')


def scenarios(page):
    page.goto(BASE+'pace.html')
    assert page.locator('.inputs .segments').evaluate_all('els=>els.map(e=>e.id)')==[
        'formation','pace','shape','event']
    for key,value in [('formation','tanki'),('pace','S'),('shape','lull'),('event','base')]:
        assert page.is_disabled('#analyze')
        page.tap(f'#{key} [data-value="{value}"]')
    page.tap('#track > summary')
    assert page.locator('#track select:visible').evaluate_all('els=>els.map(e=>e.id)')==[
        'courseChoice','going','tb','bias']
    page.select_option('#courseChoice','nakayama2000')
    page.select_option('#tb','flat')
    page.tap('#track > summary')
    assert '内外フラット' in page.inner_text('#trackSummary')
    forecast(page)
    story='[data-section="02"] p'
    flat=page.inner_text(story)
    assert '310m' in flat and '内外の伸びに差がなければ' in flat
    front=page.locator('.verdict').all_inner_texts()
    page.tap('#track > summary')
    page.select_option('#tb','unknown')
    page.tap('#advanced > summary')
    page.select_option('#inside','insidebad')
    invalidated(page)
    page.tap('#track > summary')
    assert '内が荒れて伸びない' in page.inner_text('#trackSummary')
    forecast(page)
    inside=page.inner_text(story)
    assert '最短距離' in inside and '傷んだ内を避け' in inside
    assert page.locator('.verdict').all_inner_texts()==front
    page.tap('#pace [data-value=M]')
    page.tap('#track > summary')
    page.select_option('#inside','none')
    page.select_option('#bias','closer')
    page.tap('#track > summary')
    forecast(page)
    closer=page.inner_text(story)
    assert all(w in closer for w in ['逃げ馬','中団','4角','急坂'])
    assert '逃げ・中団' in page.inner_text('.verdict.plus')
    assert len({flat,inside,closer})==3
    print('390 px: three Nakayama narratives, summary and input order OK')


def surface_changes(page):
    page.goto(BASE+'pace.html?course=nakayama2000&formation=tanki&pace=S&shape=lull&event=base&tb=flat')
    page.tap('#track > summary')
    page.tap('#advanced > summary')
    page.select_option('#going','slightly')
    page.select_option('#clock','slow')
    page.select_option('#finish','tough')
    copy=forecast(page)
    assert '明確な該当なし' not in copy and '条件次第：' not in copy
    assert page.locator('.verdict.conditional').count()==0
    assert '逃げ・先行' in page.inner_text('.verdict.plus')
    assert '中団・後方' in page.inner_text('.verdict.minus')
    reason=page.evaluate('PaceForecast.build(state,DATA).reason')
    assert all(word in reason for word in ('稍重','走破時計も上がりもかかる','緩み明けの再加速','最後の急坂'))
    assert '急坂での減速を抑えられる' in copy
    page.tap('#copy')
    page.wait_for_function("document.querySelector('#copyStatus').textContent.includes('コピーしました')")
    assert page.evaluate('navigator.clipboard.readText()')==copy
    for key,original,alt,message in [('going','slightly','good','良馬場'),
                                      ('clock','slow','fast','走破時計が速くても'),
                                      ('finish','tough','quick','上がりが速いなら')]:
        page.select_option('#'+key,alt)
        invalidated(page)
        forecast(page)
        other=page.evaluate('PaceForecast.build(state,DATA).reason')
        assert other!=reason and message in other
        page.select_option('#'+key,original)
    page.select_option('#clock','none')
    page.select_option('#finish','none')
    forecast(page)
    assert page.evaluate("state.bias==='none' && state.tb==='flat' && state.pace==='S'")
    assert '時計' not in page.evaluate('PaceForecast.build(state,DATA).reason')
    page.evaluate("""() => {
      const variants=new Set();
      const ref=PaceForecast.build(state,DATA);
      for(const going of ['unknown','good','slightly','heavy','bad'])
      for(const clock of ['none','standard','slow','fast'])
      for(const finish of ['none','quick','tough']){
        const f=PaceForecast.build({...state,going,clock,finish},DATA);
        for(const key of ['rows','verdicts','basic']){
          if(JSON.stringify(f[key])!==JSON.stringify(ref[key]))throw Error(key);
        }
        variants.add(f.reason);
      }
      if(variants.size!==60)throw Error('missing condition in reasoning');
    }""")
    print('60 surface, clock and finish variants: reasons change without changing ratings OK')


def integrated_tokyo_daishoten(page, width):
    page.set_viewport_size({'width': width, 'height': 850})
    page.goto(BASE+'course_tb.html?course=ooi2000&raceId=tokyoDaishoten&tb=flat&bias=front'
              '&going=heavy&clock=standard&season=12&formation=tanki&pace=H&shape=lull&event=early')
    page.click('#copy')
    page.wait_for_function("document.querySelector('#copy').textContent.includes('コピーしました')")
    course=page.evaluate('navigator.clipboard.readText()')
    source=page.inner_text('#input-context')
    assert source in course and '独立した裏づけではない' in source
    transfer(page)
    text=forecast(page)
    assert source in text
    assert '有利になりやすい脚質：先行' in text
    assert '条件次第：逃げ・中団（動く1頭）・後方' in text
    assert '無理なく先行し、仕掛けへの対応で余計に消耗せず' in text
    assert all(word in text for word in ('単騎Hは想定','前との差','応戦しない場合',
           '仕掛けを待つ馬','複数馬が連鎖的に動く展開は別想定','脚抜き・砂の抵抗も断定しない'))
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.click('#copy')
    page.wait_for_function("document.querySelector('#copyStatus').textContent.includes('コピーしました')")
    assert page.evaluate('navigator.clipboard.readText()')==text
    page.click('#event [data-value=makuri]')
    makuri=forecast(page)
    assert '後方からまくる馬：位置を上げることと好走は別' in makuri
    page.click('#shape [data-value=steady]')
    steady=forecast(page)
    assert '前を捉えきれず' in steady or '追いつけず' in steady
    page.click('#event [data-value=base]')
    base=forecast(page)
    assert '複数馬が連鎖的に動く展開は別想定' not in base
    print(width, 'px: Tokyo Daishoten, conditional roles, shared premises and clipboard OK')


def partial_record(page):
    page.evaluate("""() => {
      localStorage.setItem(KEY,JSON.stringify([{id:'partial', version:VERSION, analysis:'保存時の考察',
        state:RaceContext.normalize({formation:'tanki', pace:'S', shape:'lull', season:'12'}), fields:{}}]))
    }""")
    page.reload()
    page.click('#recordPanel > summary')
    page.click('[data-open="partial"]')
    assert '保存時の考察' in page.input_value('#recordPreview')
    page.click('#reuseLegacy')
    assert page.is_disabled('#analyze') and page.evaluate("state.event==='unknown' && state.season==='12'")
    page.click('#event [data-value=base]')
    forecast(page)
    page.click('#save')
    assert page.evaluate("getAll().length===2 && getAll()[0].analysis==='保存時の考察'")
    page.evaluate("localStorage.clear()")
    print('Partial record retained; no implicit movement selection OK')


def check_references(page):
    page.goto(BASE+'pace.html?course=kyoto1600&formation=tanki&shape=lull&pace=S&event=base')
    exact=forecast(page)
    assert all(x in exact for x in ('同一コース・同一基本展開','マイラーズC','正式分類未確定','https://jra.jp/'))
    page.click('#shape [data-value=steady]')
    assert '同一コース・類似展開' in forecast(page)
    page.click('#track > summary')
    page.select_option('#courseChoice','urawa2000')
    page.click('#formation [data-value=kyogo]')
    page.click('#pace [data-value=H]')
    assert '収録資料に該当する参考レースなし' in forecast(page)
    assert '浦和記念' in page.text_content('#referenceArchive')
    page.select_option('#tb','inner')
    page.click('#advanced > summary')
    page.select_option('#inside','insidebad')
    assert '判断保留' in forecast(page)
    print('Reference relevance, classification hold, lane conflict OK')


def records(page, folder):
    old = [{'id':'old'+v,'version':v,'state':dict(formation='tanki',pace='M',shape='lull',
            event='makuri',course='nakayama2000',bias='closer',tb='flat'),'fields':{'memo':'旧メモ'},
            'analysis':'原文、"引用"\n位置｜逃げ '+v} for v in ('1.8','1.9')]
    page.evaluate("""([a,b])=>{localStorage.setItem(V18_KEY,JSON.stringify([a]));
        localStorage.setItem(KEY,JSON.stringify([b]))}""",old)
    page.goto(BASE+'pace.html?course=sonoda1400&season=11&formation=tanki&pace=M&event=early&shape=steady')
    page.click('#track > summary')
    page.click('#advanced > summary')
    page.select_option('#raceId','hyogoGT')
    page.select_option('#dirt-treatment','散布なし')
    page.fill('#moist-goal','12.3')
    page.fill('#moist-corner','0')
    page.select_option('#clock','slow')
    transfer(page,'#track a[data-transfer]')
    assert [page.input_value('#'+k) for k in ('moist-goal','moist-corner','dirt-treatment','race','season')]==[
        '12.3','0','散布なし','hyogoGT','11']
    transfer(page)
    page.click('#recordPanel > summary')
    page.fill('#memo','テスト, "引用"\n2行目')
    saved = forecast(page)
    assert '12.3%' in saved and '4角含水率 0%' in saved and 'クッション値' not in saved
    page.click('#save')
    new_id=page.evaluate('editing')
    page.reload()
    page.click('#recordPanel > summary')
    page.click('[data-open="'+new_id+'"]')
    assert page.input_value('#copyText')==saved
    for item in old:
        page.click('[data-open="'+item['id']+'"]')
        assert item['analysis'] in page.input_value('#recordPreview')
        page.click('#reuseLegacy')
        invalidated(page)
        assert page.input_value('#memo')=='旧メモ' and page.evaluate('state.event')=='makuri'
    forecast(page)
    page.click('#save')
    assert page.evaluate('getAll().length')==4
    paths=[]
    for button in ('export','csv'):
        with page.expect_download() as dl:
            page.click('#'+button)
        path=folder/dl.value.suggested_filename
        dl.value.save_as(path)
        paths.append(path)
    items=json.loads(paths[0].read_text())['records']
    assert all(x in items for x in old)
    for path in paths:
        page.evaluate('localStorage.clear()')
        page.reload()
        page.click('#recordPanel > summary')
        page.set_input_files('#importFile',path)
        page.wait_for_function('getAll().length===4')
        assert page.evaluate('getAll().map(r=>r.analysis)')==[x['analysis'] for x in items]
        page.click('[data-open="'+new_id+'"]')
        assert page.input_value('#copyText')==saved
    print('Dirt transfer, save, reload, old 1.8/1.9 originals, JSON + CSV downloads/imports OK')


def all_courses(page):
    steep = {'nakayama1200','nakayama2000','nakayama2500','hanshin1600','chukyo1800'}
    for course in page.evaluate('Object.keys(RaceContext.courses)'):
        page.goto(BASE+'pace.html?course='+course+
                  '&going=bad&tb=inner&inside=rail&formation=kyogo&pace=H&shape=steady&bias=front'
                  '&event=makuri&season=7&clock=standard&finish=tough&moist-goal=4.7&cushion=soft')
        page.click('#track > summary')
        page.click('#advanced > summary')
        page.select_option('#raceId',index=1)
        expected=page.evaluate('state')
        transfer(page)
        assert page.input_value('#course')==course, (course,page.url,page.input_value('#course'))
        assert page.input_value('#race')==expected['raceId']
        transfer(page)
        assert page.evaluate('state')==expected,course
        text = forecast(page)
        abilities = page.inner_text('[data-section="04"]')
        assert ('パワー' in abilities) == (course in steep),course
        assert ('パワー' in text) == (course in steep),course
    print('All course and surface round-trips OK')


def all_cases(page):
    page.goto(BASE+'pace.html')
    page.evaluate("""() => {
      const headlines=new Set();
      for(const pattern of DATA.patterns) for(const event of ['base','early','makuri'])
      for(const bias of ['none','front','closer']){
        state=RaceContext.normalize({...pattern,event,bias});
        update();
        analyze();
        const f=PaceForecast.build(state,DATA);
        if(!f.basic[0] || !f.reason || !f.pick || !report().includes(f.basic[0]))throw Error('text');
        headlines.add(f.basic[0]);
        const expected=PaceRatings.evaluate(state);
        if(JSON.stringify(f.rows)!==JSON.stringify(expected))throw Error('rows');
        if(document.querySelectorAll('#grades tbody tr').length!==4)throw Error('table');
        for(const row of expected){
          if(f.verdicts.filter(([,v])=>v.includes(row.style)).length!==1)throw Error(row.style);
        }
        const hasDisadvantage=Boolean(f.verdicts[2][1]);
        if(report().includes('卓越した末脚')!==hasDisadvantage)throw Error('exception');
        const cards=document.querySelectorAll('[data-section="03"] .verdict');
        if(cards.length!==f.verdicts.filter(([,v])=>v).length)throw Error('empty group');
        f.verdicts.forEach(([k,v],i)=>{
          const card=document.querySelector('.verdict.'+['plus','conditional','minus'][i]);
          if(Boolean(v)!==Boolean(card) || (card && card.textContent!==k+v))throw Error('group color');
          if(report().includes(k+'：'+v)!==Boolean(v))throw Error('copy');
        });
        if(report().includes('2軸')||report().includes('スタミナ｜'))throw Error('research');
      }
      if(headlines.size!==12)throw Error('headlines');
    }""")
    print('108 forecasts / unchanged rating inputs, four styles, matching copies OK')


if __name__=='__main__':
    with sync_playwright() as p, TemporaryDirectory() as folder:
        browser=p.chromium.launch(executable_path=shutil.which('chromium'))
        for width in (320,390,1280):
            page=browser.new_page(is_mobile=width<720,has_touch=width<720,
                                  permissions=['clipboard-read','clipboard-write'])
            page.set_default_timeout(5000)
            page.route('**/*',serve)
            page.on('pageerror',lambda e: errors.append(str(e)))
            hopeful(page,width)
            integrated_tokyo_daishoten(page,width)
            if width==390:
                scenarios(page)
                surface_changes(page)
                partial_record(page)
                check_references(page)
                records(page,Path(folder))
                all_cases(page)
                all_courses(page)
            page.close()
        assert not errors,errors
