"""Optional regression tests. Running the trainer itself requires no Python."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
errors=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN') or None)
    tab=browser.new_page(viewport={'width':1280,'height':768},offline=True)
    tab.set_default_timeout(3000)
    tab.on('pageerror',lambda e: errors.append(str(e)))
    tab.goto(Path(__file__).with_name('index.html').resolve().as_uri())
    js=tab.evaluate
    click=tab.click
    def shot(name):
        if os.getenv('CAPTURE'):
            tab.mouse.move(1,1)
            tab.wait_for_timeout(160)
            if name=='typing': tab.screenshot(path=name+'.png',clip=dict(x=105,y=0,width=1070,height=756))
            else: tab.locator('section').screenshot(path=name+'.png')
    def enter(s):
        js('s=>{for(const key of s) document.dispatchEvent(new KeyboardEvent("keydown",{key,bubbles:true}))}',s)
    # 1. Each lesson is typable on its own layout.
    assert js("""['ru','en'].every(l=>Array.from({length:8},(_,i)=>lessonText(l,i)).every(s=>[...normalize(s)].every(c=>locate(c,l).lang===l)))""")
    assert js("""['ru','en'].every(l=>[...story(l)].every(c=>locate(c,l).lang===l))""")
    # 2. Compare measurement formulas with independently calculated values.
    for n,w,ms,speed,acc in [(4,1,2000,120,80),(100,0,60000,100,100),(30,10,15000,120,75),(0,1,1000,0,0),(60,20,30000,120,75),(12,3,4000,180,80),(2,1,1200,100,66.7),(1,3,1000,60,25),(90,10,30000,180,90),(9,1,4500,120,90)]:
        assert js(f'metrics({n},{w},{ms})')==dict(speed=speed,accuracy=acc)
    # 3. Use a deterministic clock to verify the complete feedback cycle.
    js("window.mock=0; performance.now=()=>window.mock")
    def timed(s,delay=300,miss=()):
        js("""([s,d,miss])=>{let i=0;for(let key of s){
        if(miss.includes(i)){window.mock+=d;typeKey('ы')}
        window.mock+=d;typeKey(key);i++}}""",[s,delay,list(miss)])
    timed(js('unit.text.slice(0,39)'))
    shot('typing')
    tab.keyboard.press('Escape')
    assert js('run.paused')
    before=js('elapsed()')
    js("window.mock+=8000")
    assert js("elapsed()")==before
    tab.keyboard.press('Escape')
    click('#custom')
    s='стол стул мост'
    tab.fill('#input',s)
    click('#use')
    click('#leave')
    timed(s,300,[1,6])
    assert js('last.rec.w===2 && last.rec.n===14 && last.rec.accuracy===87.5 && last.focus[0].label==="ст"')
    shot('analysis')
    click('#drill')
    assert js('unit.text.includes("стол")')
    timed(js('unit.text'))
    click('#check')
    assert js("unit.text")==s
    timed(s,300)
    assert '87,5%' in tab.inner_text('table') and '100%' in tab.inner_text('table')
    shot('compare')
    # 4. A slow but correct pair should enter the drill.
    click('#return')
    click('#custom')
    tab.fill('#input','проверка')
    click('#use')
    timed('провер')
    timed('к',900)
    timed('а')
    assert js("last.focus[0].label==='рк'&&last.focus[0].ms===900")
    # 5. Real browser key events, timed mode, automatic stop and persistence.
    click('#return')
    click('[data-lang=en]')
    click('#timed')
    tab.select_option('#duration','15')
    tab.keyboard.type(js('unit.text.slice(0,4)'))
    assert js('run.n')==4
    js("window.mock+=15000;tick()")
    assert js("run.done && last.rec.ms===15000")
    tab.reload()
    assert js('db.history.length')==5
    assert s not in js('localStorage.getItem(storageKey)')
    click('nav [data-go=log]')
    with tab.expect_download() as downloaded: click('#export')
    assert 'Точность' in downloaded.value.path().read_text(encoding='utf-8-sig')
    # 6. Input file handling, both supported encodings, limits and unsafe text.
    click('nav [data-go=train]')
    click('#custom')
    for data,msg in [(b'','пуст'),(b'\0\1','прочитать'),(b'x'*1048577,'1 МБ'),(b'y'*50001,'50 000')]:
        tab.set_input_files('#file',dict(name='test.txt',mimeType='text/plain',buffer=data))
        tab.wait_for_function('m=>document.querySelector("#err").textContent.includes(m)',arg=msg)
    for encoding in ['windows-1251','utf-8']:
        tab.set_input_files('#file',dict(name='test.txt',mimeType='text/plain',buffer=s.encode(encoding)))
        tab.wait_for_function('s=>document.querySelector("#input").value===s',arg=s)
    tab.fill('#input','Test 🎈')
    click('#use')
    assert 'Замените' in tab.inner_text('#err')
    tab.fill('#input','<b>test</b>')
    click('#use')
    assert not tab.locator('#copy b').count()
    enter('<b>test</b>')
    assert js('run.done')
    assert js("parts(normalize('а'.repeat(50000))).every(s=>s.length<=450)")
    # 7. Course progression, dark theme and history deletion.
    click('nav [data-go=course]')
    click('[data-lang=ru]')
    click('[data-i="0"]')
    enter(js('unit.text'))
    assert js("db.passed.ru0===100")
    click('#next')
    assert js("unit.lesson===1")
    click('#theme')
    click('#toggle')
    assert not tab.is_visible('#keyboard')
    click('nav [data-go=log]')
    click('#clear')
    click('#delete')
    tab.reload()
    assert js("db.history.length===0 && db.dark && !db.keys")
    click('#toggle')
    for width in [1920,1366,1024,800,400]:
        tab.set_viewport_size(dict(width=width,height=768))
        assert js('document.body.scrollWidth<=innerWidth'),width
    # 8. New content within each lesson and the two regular modes.
    for lang in ['ru','en']:
        click('[data-lang='+lang+']')
        first=js('unit.text')
        click('#generate')
        assert js('unit.text')!=first
        click('#timed')
        timed_text=js('unit.text')
        click('#generate')
        assert js('unit.text')!=timed_text and js('unit.mode')=='time'
        click('nav [data-go=course]')
        for i in range(8):
            click('[data-i="'+str(i)+'"]')
            lesson=js('unit.text')
            click('#generate')
            assert js('unit.text')!=lesson and js('unit.lesson')==i
            enter(js('unit.text'))
            assert js('run.done') and js('last.rec.w')==0
            done=js('unit.text')
            click('#repeat')
            assert js('unit.text')==done
            click('nav [data-go=course]')
        click('nav [data-go=train]')
    # 9. Multiline code. Browser Enter, Tab and explicit spaces.
    click('#code')
    def send_code(code,use_tabs):
        for line_num,line in enumerate(code.split('\n')):
            if line_num:
                assert tab.locator('#k2-11.target').count()==1
                tab.keyboard.press('Enter')
            if use_tabs:
                while line.startswith('    '):
                    assert tab.locator('#tabKey.alternative').count()==1
                    tab.keyboard.press('Tab')
                    line=line[4:]
            tab.keyboard.type(line)
    for lang in ['C++','Python']:
        if js('unit.language')!=lang:click('[data-code="'+lang+'"]')
        for topic in range(1,6):
            tab.select_option('#topic',str(topic))
            code=js('unit.text')
            click('#generate')
            assert js('unit.text')!=code and js('unit.topic')==topic
            code=js('unit.text')
            send_code(code,topic in (2,3,5))
            assert js('run.done && last.rec.w===0 && last.rec.n===unit.text.length'),(code,js('run.n'),js('run.wrong'))
            click('#next')
            assert js('unit.text')!=code and js('unit.language')==lang
    # 10. Detect a wrong Enter, review the code lines and retry the original problem.
    tab.select_option('#topic','3')
    code=js('unit.text')
    first_line=code.split('\n')[0]
    tab.keyboard.type(first_line)
    tab.keyboard.press('x')
    assert js('run.wrong===1')
    send_code(code[len(first_line):],True)
    assert js('run.done && last.focus[0].label==="\\n"')
    click('#drill')
    assert '\n' in js('unit.text')
    send_code(js('unit.text'),True)
    click('#check')
    assert js('unit.text')==code
    send_code(code,False)
    assert js('run.done&&last.rec.w===0') and tab.locator('table').count()==1
    click('#next')
    # 11. Check all layouts on narrow windows.
    for width in [1920,1366,1024,800,400,360]:
        tab.set_viewport_size(dict(width=width,height=768))
        assert js('document.body.scrollWidth<=innerWidth'),width
        assert js('document.querySelector(".sessionTop").scrollWidth<=document.querySelector(".sessionTop").clientWidth'),width
    assert not errors,errors
    print('PASS: all 11 groups, offline, Chromium',browser.version)
    browser.close()
