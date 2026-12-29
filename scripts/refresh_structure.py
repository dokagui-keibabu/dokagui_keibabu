"""Generate only the shared fixed structural fragments of existing course guides.

Use when editing headings, phases, approach, or the qualitative bias block only.
Full generate_courses.py remains the authoritative full-site generator.
"""
import argparse
import json
import re
import subprocess
from html import escape
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'course_tb.html'
COURSES={
 'kyoto1600':None,'kyoto3200':'longStructure','hanshin1600':'hanshinStructure',
 'tokyo2400':'tokyoStructure','urawa2000':'urawaStructure','ooi2000':'ooiStructure',
 'sonoda1400':'sonodaStructure','nagoya2000':'nagoyaStructure','chukyo1800':'chukyoStructure',
 'nakayama2500':'nakayamaLongStructure','nakayama2000':'nakayamaTurfStructure','nakayama1200':'nakayamaStructure'
}
def source_data(source):
    # Evaluate only the two pure data/markup sections, not page scripts or external content.
    script=source[source.index('const structureRows='):source.index('const rainStudy=')]+source[source.index('const START_APPROACH='):source.index('function appendStartApproach')]
    script+="\nconsole.log(JSON.stringify(Object.fromEntries(Object.keys(structureRows).map(key=>[key,{bias:structureBias(key),approach:START_APPROACH[key],title:startApproachTitle(START_APPROACH[key])}]))));"
    return json.loads(subprocess.run(['node','-'],input=script,text=True,capture_output=True,check=True).stdout)

def phases(source,name):
    if name is None:
        block=source[source.index('id="course-structure"'):]
        block=block[:block.index('</section>')]
    else:
        block=source[source.index('const '+name+'=`'):]
        block=block[:block.index('`;')]
    m=re.search(r'<div class="structure-phases">(?:<div class="coursepoint">.*?</div>)+</div>',block,re.S)
    assert m,name
    return m[0]

def replace_one(pattern,replacement,html,label):
    html,n=re.subn(pattern,lambda _:replacement,html,flags=re.S)
    if n!=1:raise ValueError((label,n))
    return html

def update_article(html,source,name,data):
    # The facts table is a stable boundary. Only the following fixed structural
    # fragments are regenerated; map/essence, facts, research, SEO and links stay intact.
    start=html.index('<table class="facts">')
    start=html.index('</table>',start)+len('</table>')
    end=html.index('</section>',start)
    fragment=html[start:end]
    a=data['approach']
    link='<p><a href="'+escape(a['url'],quote=True)+'" target="_blank" rel="noopener">出典：'+escape(a['source'])+' コース解説</a></p>' if a.get('url') else ''
    approach='<div class="coursepoint"><b>'+escape(data['title'])+'</b>'+escape(a['detail'])+link+'</div>'
    fragment=replace_one(r'<div class="coursepoint"><b>発走から最初の.*?</div>',approach,fragment,'approach')
    new_phases=phases(source,name)
    if 'class="structure-phases"' in fragment:
        fragment=replace_one(r'<div class="structure-phases">(?:<div class="coursepoint">.*?</div>)+</div>',new_phases,fragment,'phases')
    else:
        # One-time migration from the old sequence of coursepoint elements.
        # Do not match the approach or any non-phase content.
        old=list(re.finditer(r'<div class="coursepoint"><b>(?!発走から最初の)[^<]+</b>.*?</div>',fragment,re.S))
        if not old or len(old)<3:raise ValueError(('legacy phases',name))
        run=fragment[old[0].start():old[-1].end()]
        if not re.fullmatch(r'(?:\s*<div class="coursepoint"><b>[^<]+</b>.*?</div>\s*)+',run,re.S):
            raise ValueError(('non-contiguous phases',name))
        fragment=fragment[:old[0].start()]+new_phases+fragment[old[-1].end():]
    html=html[:start]+fragment+html[end:]
    return replace_one(r'<section><div class="coursepoint"><h3>基本構造による有利・不利（TBを除く）</h3>.*?</section>','<section>'+data['bias']+'</section>',html,'bias')

def build():
    source=SRC.read_text()
    data=source_data(source)
    assert set(data)==set(COURSES)
    result={}
    for key,name in COURSES.items():
        venue,distance=re.fullmatch(r'([a-z]+)(\d+)',key).groups()
        files=list((ROOT/'courses').glob(f'{venue}-*-{distance}.html'))
        assert len(files)==1,key
        p=files[0]
        result[p]=update_article(p.read_text(),source,name,data[key])
    start,end='/* guide-map:start */','/* guide-map:end */'
    result[ROOT/'courses.css']=(ROOT/'scripts/guide.css').read_text()+source.split(start)[1].split(end)[0].rstrip()+'\n'
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--check',action='store_true');args=parser.parse_args()
    for path,value in build().items():
        if args.check:
            assert path.read_text()==value,path
        else:path.write_text(value)
    print('Checked' if args.check else 'Generated',len(build()),'structure fragments')
