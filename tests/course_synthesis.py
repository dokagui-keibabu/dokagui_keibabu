"""Run from the repo root with python -B tests/course_synthesis.py."""
from course_guides import BASE, errors, serve, shutil, sync_playwright


def scenarios(page):
    # Exercise all combinations of route, local observation, position and two clocks.
    return page.evaluate("""() => {
      let count=0;
      for (const key of Object.keys(RaceContext.courses))
        for (const tb of Object.keys(RaceContext.TB))
          for (const [inside] of RaceContext.TAGS.find(t=>t.key==='inside').options)
            for (const position of ['front','closer','none'])
              for (const clock of ['slow','fast','standard','none'])
                for (const finish of ['quick','tough','none']) {
                  const raw={tb,going:'unknown',cushion:'unknown',tags:{inside,position,clock,finish}};
                  const resolved=RaceContext.resolveLane(raw);
                  const [course,why,pick]=CourseSynthesis.build(key,raw,resolved,'unknown','未確認');
                  const output=course+why+pick;
                  if (!course.includes('枠') || !why || !pick.endsWith('馬を評価したい。') ||
                      /undefined|NaN|[①-⑤]|開催月|良馬場/.test(output) ||
                      resolved.conflict!==why.includes('保留') ||
                      (resolved.conflict && /傷んだ内|外へ|ラチ沿い/.test(pick)) ||
                      (clock==='none' && finish==='none' && why.includes('時計')))
                    throw Error(key+JSON.stringify(raw)+output);
                  count++;
                }
      return count;
    }""")


def check_view(browser, width):
    page = browser.new_page(viewport={'width': width, 'height': 844},
                            is_mobile=width < 720, has_touch=width < 720)
    page.route('**/*', serve)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_default_timeout(5000)
    page.add_init_script("""Object.defineProperty(navigator.clipboard,'writeText',
        {value:async text=>{window.copied=text}})""")
    page.goto(BASE+'course_tb.html?course=nakayama2000&raceId=hopeful&tb=flat&bias=front'
              '&going=slightly&clock=slow&finish=tough&season=12')
    if width == 390:
        count = scenarios(page)
        course_count = page.evaluate('Object.keys(RaceContext.courses).length')
        assert count == course_count*4*3*3*4*3
        print(count, 'course and observation combinations OK')

    def output():
        text = page.inner_text('#reason-cards')
        assert text == page.evaluate('latestResult.reason')
        assert page.locator('#reason-cards strong').count() == 1
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('#copy')
        copy = page.evaluate('window.copied')
        assert copy.count(text) == 1 and '④ 開催月' not in copy
        return text

    flat = output()
    assert '最後の急坂' in flat and '先行馬' in flat and '12月' not in flat
    page.select_option('#season', '5')
    assert output() == flat
    page.click('label[for=tag-inside-insidebad]')
    damaged = output()
    assert '荒れた区間' in damaged and '大外' in damaged and damaged != flat
    page.click('label[for=tb-inner]')
    assert '保留' in output() and '傷んだ内を避け' not in output()
    page.click('#course-notes summary')
    assert page.locator('#cushion-source').is_visible()
    page.goto(BASE+'course_tb.html?course=tokyo2400&tb=outer&bias=closer&clock=fast&finish=quick')
    tokyo = output()
    assert '直線の入り口' in tokyo and '差し馬' in tokyo and '坂' in tokyo
    page.goto(BASE+'course_tb.html?course=chukyo1800&season=12&moist-goal=5.5&moist-corner=6.3')
    assert '凍結防止剤' in output()
    page.select_option('#dirt-treatment', '散布なし')
    assert '凍結防止剤' not in output() and '散布なし' in page.evaluate('window.copied')
    assert '5.5%／6.3%' in page.evaluate('window.copied')
    page.click('#course-notes summary')
    assert not page.locator('#cushion-source').is_visible()
    page.goto(BASE+'course_tb.html?course=ooi2000&raceId=tokyoDaishoten')
    assert page.input_value('#course') == 'ooi2000'
    assert page.input_value('#race') == 'tokyoDaishoten'
    assert page.locator('#ooi-map').is_visible()
    assert '東京大賞典' in page.inner_text('#race-profile')
    ooi = output()
    assert all(word in ooi for word in ('500m', '386m', '内枠', '外枠', '砂被り'))
    page.click('label[for=tb-outer]')
    assert '伸びる外' in output()
    page.close()
    print(width, 'px: live changes, route conflict, season, copy and layout OK')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [320, 390, 1280]:
            check_view(browser, size)
        browser.close()
        assert not errors, errors
