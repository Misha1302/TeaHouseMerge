"""Exercise the campaign UI and persistence through real pointer/keyboard actions."""
import os
from playwright.sync_api import expect, sync_playwright
from e2e import serve, game, cell, drag, center, board, energy, coins, stored_progress, OUT

def campaign_cycle(browser, url, width, height, touch):
    with game(browser,width,height,touch,record_video=True) as page:
        page.goto(url)
        energy(page,60)
        coins(page,0)
        expect(page.locator("#app")).not_to_have_attribute("inert","")
        expect(page.locator("#board [data-cell]")).to_have_count(36)
        expect(cell(page,29)).to_be_disabled()
        expect(page.locator("#order")).to_be_disabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        prefix=OUT / f"campaign-{width}x{height}"
        page.screenshot(path=f"{prefix}-initial.png",full_page=True)
        if width == 320:
            page.locator("#collection-open").click()
            expect(page.locator("#collection-summary")).to_have_text("5 из 10 находок")
            expect(page.locator(".collection-item .item-art")).to_have_count(5)
            expect(page.locator(".collection-art-box.unknown")).to_have_count(5)
            expect(page.locator("#collection-history")).to_be_hidden()
            expect(page.locator(".collection-claim:disabled")).to_have_count(2)
            page.screenshot(path=str(OUT / "campaign-collection-320-initial.png"),full_page=True)
            page.locator("#collection-close").click()
        initial=board(page)
        if touch:
            drag(page,0,2,touch=True)
        else:
            ax,ay=center(cell(page,0)); bx,by=center(cell(page,2))
            page.mouse.move(ax,ay);page.mouse.down();page.mouse.move(bx,by,steps=4)
            expect(cell(page,2)).to_have_class("cell drop-invalid")
            page.mouse.up()
        expect(page.locator("#message")).to_contain_text("одинаковые")
        assert board(page)==initial
        drag(page,0,29,touch=touch)
        expect(page.locator("#message")).to_contain_text("клетка недоступна")
        assert board(page)==initial
        if touch:
            drag(page,0,1,touch=True,cancel=True)
            assert board(page)==initial
        else:
            ax,ay=center(cell(page,0)); bx,by=center(cell(page,1))
            page.mouse.move(ax,ay); page.mouse.down(); page.mouse.move(bx,by,steps=4)
            expect(page.locator(".drag-ghost")).to_be_visible()
            expect(cell(page,0)).to_have_class("cell drag-source")
            expect(cell(page,1)).to_have_class("cell drop-target")
            page.mouse.move(1,1,steps=4); page.mouse.up()
            expect(page.locator(".drag-ghost")).to_have_count(0)
            assert board(page)==initial
        drag(page,0,1,touch=touch)
        expect(cell(page,1)).to_have_attribute("data-kind","cup")
        expect(page.locator("#collection-count")).to_have_text("6/10")
        expect(page.locator("#order")).to_be_enabled()
        if touch:
            page.locator("#order").tap()
        else:
            page.locator("#order").click()
        coins(page,12)
        expect(page.locator("#order-name")).to_have_text("Тёплый завтрак")
        page.locator("#tab-room").click()
        expect(page.locator("#room-view")).to_be_visible()
        expect(page.locator("#room-scene")).to_have_attribute("data-stage","0")
        expect(page.locator("#repair")).to_be_enabled()
        page.screenshot(path=f"{prefix}-before-repair.png",full_page=True)
        page.locator("#repair").click()
        coins(page,0)
        expect(page.locator("#room-scene")).to_have_attribute("data-stage","1")
        expect(page.locator("#dialogue")).to_contain_text("другой свет")
        page.reload()
        expect(page.locator("#room-view")).to_be_visible()
        expect(page.locator("#room-scene")).to_have_attribute("data-stage","1")
        expect(page.locator("#dialogue")).to_contain_text("другой свет")
        page.screenshot(path=f"{prefix}-repaired.png",full_page=True)
        page.locator("#next-dialogue").click()
        expect(page.locator("#dialogue")).to_contain_text("приготовим")
        page.locator("#next-dialogue").click()
        expect(page.locator("#next-dialogue")).to_be_hidden()
        page.locator("#tab-board").click()
        expect(cell(page,29)).to_be_enabled()
        expect(cell(page,34)).to_be_disabled()
        page.locator("#generate").click()
        energy(page,59)
        expect(cell(page,0)).to_have_attribute("data-kind","leaf")
        page.locator("#generate-secondary").click()
        energy(page,58)
        expect(cell(page,1)).to_have_attribute("data-kind","flour")
        page.locator("#order").click()
        coins(page,18)
        expect(page.locator("#order-name")).to_have_text("Чайная пауза")
        page.reload()
        energy(page,58)
        coins(page,18)
        expect(cell(page,29)).to_be_enabled()
        expect(page.locator("#order-name")).to_have_text("Чайная пауза")
    print(f"PASS campaign {width}x{height} merge, two orders, repair, dialogue, unlock, both generators, reload",flush=True)

def complete_campaign(browser, url):
    # An independent player policy uses only visible item kinds and actual button actions.
    # The test has no reducer imports or storage mutations.
    predecessor={"cup":"leaf","pot":"cup","tea-tray":"pot","tea-set":"tea-tray",
                 "dough":"flour","bun":"dough","pastry":"bun","cake":"pastry"}
    with game(browser,390,844,False,record_video=True,virtual_timers=True) as page:
        page.goto(url)
        energy(page,60)
        database="teahouse-garden"
        def locations(kind):
            return [int(x) for x in page.locator(f'#board [data-kind="{kind}"]').evaluate_all("nodes=>nodes.map(x=>x.dataset.cell)")]
        def spawn(kind):
            before=int(page.locator("#energy").inner_text())
            if before==0:
                page.clock.fast_forward(1_800_000)
                energy(page,60)
                before=60
            page.locator("#generate-secondary" if kind=="flour" else "#generate").press("Enter")
            energy(page,before-1)
        def merge_pair(kind):
            a,b=locations(kind)[:2]
            expected=next(k for k,v in predecessor.items() if v==kind)
            cell(page,a).press("Enter")
            cell(page,b).press("Enter")
            expect(cell(page,b)).to_have_attribute("data-kind",expected)
        def build_one(kind):
            if kind not in predecessor:
                before=len(locations(kind))
                while len(locations(kind))==before: spawn(kind)
                return
            prior=predecessor[kind]
            while len(locations(prior))<2: build_one(prior)
            merge_pair(prior)
        def ensure(kind):
            while not locations(kind): build_one(kind)
        orders=[(["cup"],12),(["bun"],18),(["pot","dough"],24),(["tea-tray","pastry"],36),
                (["tea-set","cake"],60),(["cup","bun"],20),(["cup","dough"],28),
                (["bun","tea-tray"],46),(["pot","pastry"],54)]
        repair_costs={1:12,3:36,5:60}
        balance=0
        for n,(kinds,reward) in enumerate(orders,1):
            for k in kinds: ensure(k)
            expect(page.locator("#order")).to_be_enabled()
            page.locator("#order").press("Enter")
            balance+=reward
            coins(page,balance)
            if n in repair_costs:
                page.locator("#tab-room").press("Enter")
                expect(page.locator("#repair")).to_be_enabled()
                page.locator("#repair").press("Enter")
                balance-=repair_costs[n]
                coins(page,balance)
                stage=str(len([x for x in repair_costs if x<=n]))
                expect(page.locator("#room-scene")).to_have_attribute("data-stage",stage)
                page.screenshot(path=str(OUT / f"campaign-complete-stage-{stage}.png"),full_page=True)
                if stage == "1":
                    expect(page.locator("#decor-control")).to_be_hidden()
                if stage == "2":
                    expect(page.locator("#decor-control")).to_be_visible()
                    page.locator("#decor-open").press("Enter")
                    page.locator('[data-choice="bonsai"]').press("Enter")
                    expect(page.locator(".placed-decor")).to_have_attribute("data-decor","bonsai")
                    expect(page.locator("#decor-dialog")).to_be_hidden()
                if stage == "3":
                    expect(page.locator(".placed-decor")).to_have_attribute("data-decor","bonsai")
                first_line=page.locator("#dialogue").inner_text()
                page.locator("#next-dialogue").press("Enter")
                expect(page.locator("#dialogue")).not_to_have_text(first_line)
                page.locator("#next-dialogue").press("Enter")
                expect(page.locator("#next-dialogue")).to_be_hidden()
                page.locator("#tab-board").press("Enter")
        expect(page.locator("#order-name")).to_have_text("Все заказы выполнены")
        expect(page.locator("#order")).to_be_disabled()
        coins(page,190)
        assert page.locator(".cell.locked").count()==0
        page.reload()
        coins(page,190)
        expect(page.locator("#order-name")).to_have_text("Все заказы выполнены")
        page.locator("#tab-room").press("Enter")
        expect(page.locator("#room-scene")).to_have_attribute("data-stage","3")
        page.screenshot(path=str(OUT / "campaign-complete-final.png"),full_page=True)
        page.locator("#collection-open").press("Enter")
        expect(page.locator("#collection-summary")).to_have_text("10 из 10 находок")
        expect(page.locator(".collection-art-box.unknown")).to_have_count(0)
        page.screenshot(path=str(OUT / "campaign-collection-complete.png"),full_page=True)
        tea=page.locator('[data-collection-id="tea-chain"]')
        bakery=page.locator('[data-collection-id="bakery-chain"]')
        tea.press("Enter")
        coins(page,200)
        expect(tea).to_be_disabled()
        bakery.press("Enter")
        coins(page,210)
        expect(bakery).to_be_disabled()
        page.screenshot(path=str(OUT / "campaign-collection-claimed.png"),full_page=True)
        page.reload()
        coins(page,210)
        page.locator("#collection-open").press("Enter")
        expect(tea).to_be_disabled()
        expect(bakery).to_be_disabled()
    print("PASS album full discovery and both claims exactly once across reload",flush=True)
    print("PASS full campaign via real UI: all nine orders, three repairs, final balance 190, all cells unlocked, reload",flush=True)

def pantry_flow(browser,url):
    with game(browser,390,844,True,record_video=True) as page:
        page.goto(url)
        energy(page,60)
        database="teahouse-garden"
        original=stored_progress(page,database=database)
        item=original["board"][0]
        # A real old-content record, migration occurs on load and must preserve progress.
        prior={k:v for k,v in original.items() if k not in ("pantry","discovery")}
        prior["content"]="garden-1"
        stored_progress(page,prior,database)
        page.reload()
        energy(page,60)
        expected={**original,"discovery":{**original["discovery"],"history":"partial"}}
        assert stored_progress(page,database=database)==expected
        page.locator("#collection-open").tap()
        expect(page.locator("#collection-history")).to_be_visible()
        expect(page.locator("#collection-summary")).to_have_text("5 из 10 находок")
        page.locator("#collection-close").tap()
        cell(page,0).tap()
        expect(cell(page,0)).to_have_class("cell selected")
        page.locator("#pantry-open").tap()
        expect(page.locator("#pantry-dialog")).to_be_visible()
        expect(page.locator("#pantry-store")).to_be_enabled()
        page.locator("#pantry-store").tap()
        expect(page.locator("#pantry-summary")).to_have_text("1 из 6 мест занято")
        expect(page.locator('[data-slot="0"]')).to_have_attribute("data-kind","leaf")
        saved=stored_progress(page,database=database)
        assert saved["pantry"][0]==item and saved["board"][0] is None
        assert saved["nextId"]==original["nextId"] and saved["energy"]==original["energy"]
        page.screenshot(path=str(OUT / "campaign-pantry-stored.png"),full_page=True)
        page.locator("#pantry-close").tap()
        # Direct Garden-2 migration with a stored item; identity/ledger unchanged.
        prior2={k:v for k,v in saved.items() if k!="discovery"}
        prior2["content"]="garden-2"
        stored_progress(page,prior2,database)
        page.reload()
        expect(page.locator("#pantry-count")).to_have_text("1")
        assert stored_progress(page,database=database)==saved
        page.locator("#pantry-open").tap()
        page.locator('[data-slot="0"]').tap()
        expect(page.locator("#pantry-summary")).to_have_text("0 из 6 мест занято")
        page.locator("#pantry-close").tap()
        expect(cell(page,0)).to_have_attribute("data-kind","leaf")
        restored=stored_progress(page,database=database)
        assert restored["board"]==original["board"] and restored["pantry"]==original["pantry"]
        # Explicit discard is separate from storage and cancellation is non-mutating.
        cell(page,14).tap()
        page.locator("#discard").tap()
        expect(page.locator("#discard-dialog")).to_be_visible()
        page.locator("#discard-cancel").tap()
        expect(page.locator("#discard-dialog")).to_be_hidden()
        assert stored_progress(page,database=database)==restored
        page.locator("#discard").tap()
        expect(page.locator("#discard-dialog")).to_be_visible()
        page.screenshot(path=str(OUT / "campaign-discard-confirm.png"),full_page=True)
        page.locator("#discard-confirm").tap()
        expect(cell(page,14)).to_have_attribute("aria-label","15: Пусто")
        post_discard=stored_progress(page,database=database)
        assert post_discard["board"][14] is None and post_discard["pantry"]==restored["pantry"]
        # Corrupt duplicate IDs across board and pantry must not overwrite the existing save.
        bad={**post_discard,"pantry":[item,None,None,None,None,None]}
        stored_progress(page,bad,database)
        page.reload()
        expect(page.locator("#app")).to_have_attribute("inert","")
        expect(page.locator("#message")).to_contain_text("повреждено")
        assert stored_progress(page,database=database)==bad
    print("PASS pantry: persisted ID transfer, recall after reload, real garden-1 migration, independent discard cancel/confirm, duplicate-ID recovery",flush=True)

def decor_flow(browser,url,width=390,height=844,touch=True):
    with game(browser,width,height,touch,record_video=True) as page:
        page.goto(url)
        energy(page,60)
        database="teahouse-garden"
        page.locator("#tab-room").click()
        expect(page.locator("#decor-open")).to_be_hidden()
        page.locator("#tab-board").click()
        drag(page,0,1,touch=touch)
        page.locator("#order").click()
        coins(page,12)
        page.locator("#tab-room").click()
        page.locator("#repair").click()
        expect(page.locator("#room-scene")).to_have_attribute("data-stage","1")
        expect(page.locator("#decor-open")).to_be_hidden()
        page.locator("#next-dialogue").click()
        expect(page.locator("#dialogue")).to_contain_text("приготовим")
        page.locator("#next-dialogue").click()
        expect(page.locator("#next-dialogue")).to_be_hidden()
        page.locator("#tab-board").click()
        page.locator("#order").click()
        coins(page,18)
        page.locator("#order").click()
        coins(page,42)
        page.locator("#tab-room").click()
        page.locator("#repair").click()
        coins(page,6)
        expect(page.locator("#decor-control")).to_be_visible()
        expect(page.locator(".placed-decor")).to_be_hidden()
        old=stored_progress(page,database=database)
        assert "decor" not in old
        page.locator("#decor-open").click()
        expect(page.locator(".decor-preview")).to_have_count(3)
        page.screenshot(path=str(OUT / f"decor-{width}-choices.png"),full_page=True)
        page.locator("#decor-close").click()
        expect(page.locator("#decor-dialog")).to_be_hidden()
        assert stored_progress(page,database=database)==old
        for choice,name in [("vase","Цветочная ваза"),("bonsai","Миниатюрный бонсай"),("crane","Золотистый журавль")]:
            page.locator("#decor-open").click()
            page.locator(f'[data-choice="{choice}"]').click()
            expect(page.locator("#decor-choice")).to_have_text(name)
            expect(page.locator(".placed-decor")).to_have_attribute("data-decor",choice)
            expect(page.locator("#decor-dialog")).to_be_hidden()
            assert stored_progress(page,database=database)["decor"]==choice
            rect=page.locator(".placed-decor").bounding_box()
            scene=page.locator("#room-scene").bounding_box()
            assert rect and scene and rect["width"]>30
            assert scene["x"]<=rect["x"]<=rect["x"]+rect["width"]<=scene["x"]+scene["width"]
            assert scene["y"]<=rect["y"]<=rect["y"]+rect["height"]<=scene["y"]+scene["height"]
            page.screenshot(path=str(OUT / f"decor-{width}-{choice}.png"),full_page=True)
        page.reload()
        coins(page,6); energy(page,60)
        expect(page.locator(".placed-decor")).to_have_attribute("data-decor","crane")
        page.locator("#decor-open").click()
        expect(page.locator('[data-choice="crane"]')).to_have_attribute("aria-pressed","true")
        page.locator('[data-choice="none"]').click()
        expect(page.locator(".placed-decor")).to_be_hidden()
        expect(page.locator("#decor-choice")).to_have_text("Без украшения")
        clean=stored_progress(page,database=database)
        assert "decor" not in clean
        # Layout probe with a valid late-campaign save; the full campaign test separately
        # verifies real repair-2 -> repair-3 persistence.
        late={**clean,"progress":{"orders":5,"repairs":3,"line":2},"coins":42,
              "discovery":{**clean["discovery"],"known":["leaf","cup","pot","tea-tray","tea-set","flour","dough","bun","pastry","cake"]}}
        stored_progress(page,late,database)
        page.reload()
        coins(page,42)
        page.locator("#tab-room").click()
        expect(page.locator("#room-scene")).to_have_attribute("data-stage","3")
        page.locator("#decor-open").click()
        page.locator('[data-choice="bonsai"]').click()
        expect(page.locator(".placed-decor")).to_have_attribute("data-decor","bonsai")
        page.screenshot(path=str(OUT / f"decor-{width}-stage3-layout-fixture.png"),full_page=True)
    print(f"PASS decor {width}x{height}: unlock, choice, cancel, free persistence, reload, removal",flush=True)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with serve() as url,sync_playwright() as playwright:
        executable=os.getenv("CHROMIUM_PATH")
        browser=playwright.chromium.launch(**({"executable_path":executable} if executable else {}))
        try:
            for args in [(320,740,True),(360,800,False),(390,844,True),(430,932,False),(768,1024,False)]:
                campaign_cycle(browser,url,*args)
            complete_campaign(browser,url)
            pantry_flow(browser,url)
            decor_flow(browser,url)
        finally:
            browser.close()

if __name__=="__main__":
    main()
