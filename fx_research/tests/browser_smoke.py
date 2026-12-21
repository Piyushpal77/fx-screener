from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 940})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8765/")
    page.locator("h1").wait_for(timeout=12000)
    page.locator("canvas").first.wait_for()
    page.locator(".overlay").wait_for(state="hidden")
    page.wait_for_function(
        """() => Array.from(document.querySelectorAll('.chart canvas')).some(c=>{
        if(c.width<200 || c.height<100) return false
        const p=c.getContext('2d').getImageData(0,0,c.width,c.height).data
        let n=0
        for(let i=0;i<p.length;i+=4) if(p[i]===65 && p[i+1]===216 && p[i+2]===178) n++
        return n>50
    })""",
        timeout=8000,
    )
    page.screenshot(path="runtime/terminal.png", full_page=True)
    page.get_by_text("Top 3", exact=True).first.click()
    assert page.locator("tbody tr").count() <= 3
    page.get_by_text("D1 · Medium swing").click()
    for name in ["Benchmarks", "Forward record", "Data health"]:
        page.get_by_role("button", name=name, exact=True).click()
        assert page.locator("h1").inner_text() == name
    assert page.locator("tbody tr").count() == 33
    page.get_by_role("button", name="H4 · Short swing").click()
    page.get_by_role("button", name="Prediction lab").click()
    page.get_by_text("Independent forecasts", exact=True).wait_for()
    assert page.locator(".experiment .scroll tbody tr").count() == 33
    page.locator(".experiment .scroll tbody button").first.click()
    page.locator(".engineDetail summary").first.click(timeout=8000)
    page.locator(".engineDetail details").first.get_by_text(
        "0.25 ATR", exact=True
    ).wait_for()
    page.screenshot(path="runtime/engines.png", full_page=True)
    page.get_by_role("button", name="Top 3", exact=True).click()
    assert page.locator(".experiment .scroll tbody tr").count() <= 3
    page.get_by_label("Rank by engine").select_option("macro")
    page.get_by_role("button", name="All instruments", exact=True).click()
    assert page.locator(".experiment .scroll tbody tr").count() == 33
    page.get_by_role("button", name="Entry & exit", exact=True).click()
    page.get_by_text("Entry comparison", exact=True).wait_for()
    assert page.locator(".tradeGrid section").first.locator("tbody tr").count() == 31
    page.screenshot(path="runtime/trades.png")
    choices = page.locator(".tradeGrid .filters button")
    if choices.count():
        choices.first.click()
        page.get_by_role("button", name="Breakeven", exact=True).click()
        page.locator(".tradeGrid tr.selected").get_by_text(
            "Breakeven", exact=True
        ).wait_for()
    page.get_by_label("Overlap").select_option("Single")
    page.get_by_text("Entry comparison", exact=True).wait_for()
    assert not errors, errors
    browser.close()
    print("Browser smoke passed")
