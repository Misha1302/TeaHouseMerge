import os, subprocess, time, urllib.request, json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
out=Path('evidence');out.mkdir(exist_ok=True)
port=4173;url=f'http://127.0.0.1:{port}';server=subprocess.Popen(['node','scripts/serve.mjs'],env={**os.environ,'PORT':str(port)})
try:
    for _ in range(50):
        try: urllib.request.urlopen(url,timeout=.2);break
        except OSError:time.sleep(.1)
    else: raise RuntimeError('server not reachable')
    with sync_playwright() as p:
        exe=os.getenv('CHROMIUM_PATH'); browser=p.chromium.launch(**({'executable_path':exe} if exe else {}),args=['--no-sandbox'])
        print('Chromium',browser.version,flush=True)
        def cell(page,i):return page.locator(f'[data-cell="{i}"]')
        def drag(page,a,b,touch=False):
            x,y=[cell(page,i).bounding_box() for i in [a,b]];ax,ay=x['x']+x['width']/2,x['y']+x['height']/2;bx,by=y['x']+y['width']/2,y['y']+y['height']/2
            if touch:
                cdp=page.context.new_cdp_session(page)
                for kind,points in [('touchStart',[{'x':ax,'y':ay}]),('touchMove',[{'x':bx,'y':by}]),('touchEnd',[])]:cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':points})
                cdp.detach()
            else:page.mouse.move(ax,ay);page.mouse.down();page.mouse.move(bx,by,steps=6);page.mouse.up()
        for w,h,touch in [(360,800,False),(390,844,True),(430,932,False),(768,1024,False)]:
            ctx=browser.new_context(viewport={'width':w,'height':h},device_scale_factor=1,has_touch=touch,is_mobile=touch,reduced_motion='reduce');page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.clock.install(time=__import__('datetime').datetime(2026,1,1,tzinfo=__import__('datetime').timezone.utc));page.goto(url);expect(page.locator('#energy')).to_have_text('8');expect(cell(page,0)).to_have_attribute('aria-label','1: Чайный лист');page.screenshot(path=out/f'{w}x{h}-initial.png');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');assert cell(page,0).bounding_box()['width']>=44
            drag(page,0,2,touch);expect(page.locator('#message')).to_contain_text('одинаковые');expect(cell(page,0)).to_have_attribute('aria-label','1: Чайный лист');drag(page,0,1,touch);expect(cell(page,1)).to_have_attribute('aria-label','2: Чашка чая');expect(cell(page,0)).to_have_attribute('aria-label','1: Пусто');expect(page.locator('#order')).to_be_enabled();page.locator('#generate').click();expect(page.locator('#energy')).to_have_text('7');page.locator('#order').click();expect(page.locator('#coins')).to_have_text('12');expect(page.locator('#order')).to_be_disabled();page.reload();expect(page.locator('#coins')).to_have_text('12');expect(page.locator('#energy')).to_have_text('7');expect(cell(page,0)).to_have_attribute('aria-label','1: Чайный лист');page.screenshot(path=out/f'{w}x{h}-completed.png');assert not errors,errors;print(f'PASS {w}x{h}, touch={touch}',flush=True);ctx.close()
        ctx=browser.new_context();page=ctx.new_page();page.goto(url);expect(page.locator('#energy')).to_have_text('8');other=ctx.new_page();other.goto(url);expect(other.locator('#energy')).to_have_text('8');page.locator('#generate').click();expect(page.locator('#energy')).to_have_text('7');other.locator('#generate').click();expect(other.locator('#message')).to_contain_text('Не удалось сохранить');expect(other.locator('#energy')).to_have_text('8');other.reload();expect(other.locator('#energy')).to_have_text('7');print('PASS multi-tab CAS',flush=True)
        page.locator('#generate').evaluate('(b)=>{b.click();b.click()}');expect(page.locator('#energy')).to_have_text('6');page.reload();expect(page.locator('#energy')).to_have_text('6');print('PASS overlapping actions',flush=True);ctx.close()
        ctx=browser.new_context();page=ctx.new_page();page.goto(url);expect(page.locator('#energy')).to_have_text('8');cell(page,0).focus();page.keyboard.press('Enter');cell(page,1).focus();page.keyboard.press('Enter');expect(cell(page,1)).to_have_attribute('aria-label','2: Чашка чая');print('PASS keyboard',flush=True);ctx.close()
        browser.close()
finally:
    server.terminate();server.wait(timeout=5)
