from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 940})
    page.set_default_timeout(8000)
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
    assert page.locator("h1").inner_text() == "Command centre"
    coverage = page.locator(".forecastCoverage")
    coverage.locator("summary").click()
    coverage.get_by_label("Show all pairs").check()
    assert coverage.locator("tbody tr").count() == 28
    coverage.locator('button[aria-label^="EURUSD 12 bars"]').click()
    assert "EUR/USD" in page.locator(".instrument h2").inner_text()
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 940})
    coverage.locator("summary").click()
    page.get_by_text("H4 capture audit", exact=True).click()
    page.get_by_text("Joint tracking began", exact=False).wait_for()
    breakdown = page.locator(".currencyBreakdown")
    breakdown.locator("summary").click()
    breakdown.get_by_role("button", name="Clear double costs").click()
    breakdown.get_by_role("button", name="All ranked").click()
    links = breakdown.locator("td button")
    if links.count():
        pair = links.first.inner_text().split()[-1]
        links.first.click()
        assert pair in page.locator(".instrument h2").inner_text()
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 940})
    breakdown.locator("summary").click()
    blotter = page.locator(".commandBlotter")
    blotter.locator("summary").click()
    blotter.get_by_role("button", name="Active lifecycle", exact=False).click()
    blotter.get_by_label("Lifecycle horizon").select_option("12")
    blotter.get_by_label("Lifecycle engine").select_option("all")
    blotter.get_by_role("button", name="Ranked M11", exact=False).click()
    exp_csv = page.request.get(
        "http://127.0.0.1:8765/api/command/export?scope=forecasts&format=csv"
    )
    assert exp_csv.ok and len(exp_csv.text().splitlines()) == 85
    exp_prosp = page.request.get(
        "http://127.0.0.1:8765/api/command/export?scope=prospective&format=json"
    )
    assert exp_prosp.ok and exp_prosp.json()["scope"] == "prospective"
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 940})
    blotter.get_by_text("Open unified monitor →", exact=True).click()
    page.locator(".unified").wait_for()
    page.locator(".unified table").last.locator("tbody .pairLink").first.click()
    assert page.locator("h1").inner_text() == "Command centre"
    page.get_by_role("button", name="12 bars", exact=True).click()
    page.get_by_label("Inspect EURUSD").click()
    page.get_by_label("Pin EURUSD", exact=True).click()
    page.get_by_role("button", name="M11 by horizon", exact=True).click()
    page.get_by_label("Search pairs").fill("EUR/USD")
    cells = page.locator(".rosterRows .horizonCell")
    assert cells.count() == 3
    cells.first.click()
    assert "EUR/USD" in page.locator(".instrument h2").inner_text()
    assert page.locator(".rosterHead .pos").inner_text().casefold() == "6 bars"
    assert "6 bars" in page.locator(".instrument .cmdStats").inner_text().casefold()
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 940})
    page.get_by_label("Search pairs").fill("")
    for label in ["Aligned", "Conflict", "Single"]:
        page.locator(".roster").get_by_role("button", name=label, exact=True).click()
        assert all(
            s == label for s in page.locator(".comparePair small").all_text_contents()
        )
    page.get_by_role("button", name="By engine", exact=True).click()
    page.get_by_role("button", name="Pinned", exact=True).click()
    page.get_by_label("Inspect EURUSD").click()
    page.get_by_role("button", name="36H4").click()
    page.get_by_role("button", name="± ATR").click()
    page.get_by_role("button", name="30 bars", exact=True).click()
    history = page.get_by_role("region", name="Pair history")
    history.get_by_text("EUR/USD · M11", exact=True).wait_for()
    history.get_by_text("Prospective ledger", exact=False).wait_for()
    lifecycle = history.get_by_role("region", name="Forecast lifecycle")
    lifecycle.wait_for()
    history.get_by_role("button", name="Historical replay").click()
    lifecycle.wait_for(state="hidden")
    history.locator("tbody tr").first.wait_for()
    history.get_by_label("History engine").select_option("M13 selected")
    history.get_by_text("EUR/USD · M13 selected", exact=True).wait_for()
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 940})
    page.get_by_role("button", name="6 bars", exact=True).click()
    history.get_by_text("Prospective ledger", exact=False).wait_for()
    assert history.get_by_label("History engine").input_value() == "M11"
    page.locator(".overlay").wait_for(state="hidden")
    page.reload()
    page.get_by_label("Unpin EURUSD", exact=True).click()
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 940})
    page.get_by_role("button", name="Baseline", exact=True).click()
    page.locator(".dual").first.wait_for()
    assert page.locator(".dual > div").count() == 2
    page.get_by_label("Forecast engine").select_option("core")
    page.get_by_text("Core watchlist", exact=True).wait_for()
    page.get_by_label("Forecast engine").select_option("baseline")
    page.get_by_role("button", name="Changed", exact=True).click()
    assert page.locator("tbody tr").count() == page.locator("tbody tr .warn").count()
    page.get_by_text("Top 3", exact=True).first.click()
    assert page.locator("tbody tr").count() <= 3
    page.get_by_text("D1 · Medium swing").click()
    for name in ["Benchmarks", "Forward record", "Data health"]:
        page.get_by_role("button", name=name, exact=True).click()
        assert page.locator("h1").inner_text() == name
    assert page.locator("tbody tr").count() == 33
    page.get_by_role("button", name="Issues only").click()
    assert page.locator("tbody tr").count() == page.locator("tbody tr .warn").count()
    page.get_by_role("button", name="Gold", exact=False).first.click()
    page.get_by_text("No verified spot candles", exact=True).wait_for(timeout=5000)
    page.get_by_label("Find instrument").fill("EUR/USD")
    page.locator(".grid tbody button").first.click()
    page.get_by_role("button", name="H4 · Short swing").click()
    page.get_by_role("button", name="Prediction lab", exact=True).click()
    page.get_by_text("Independent forecasts", exact=True).wait_for()
    study = page.request.get("http://127.0.0.1:8765/api/horizons").json()
    if study["batch"].get("rows"):
        panel = page.locator(".horizons")
        for n in (30, 12, 6):
            panel.get_by_role("button", name=f"{n} bars", exact=True).click()
            assert panel.locator("tbody tr").count() == sum(
                r["bars"] == n for r in study["batch"]["rows"]
            )
        panel.get_by_text("Forward results", exact=True).click()
        panel.get_by_text("Historical replay", exact=True).click()
        adaptive = page.request.get(
            "http://127.0.0.1:8765/api/horizons?adaptive=true"
        ).json()
        if adaptive["batch"].get("rows"):
            page.get_by_text("M11 · Adaptive forecasts", exact=True).click()
            panel.get_by_text("Adaptive H4 forecasts", exact=True).wait_for()
            panel.get_by_text("12 bars", exact=True).click()
            panel.get_by_text("Earlier replay", exact=True).click()
            if adaptive["replay"].get("earlier", {}).get("12"):
                panel.get_by_text("prior 360 bars", exact=False).wait_for()
            panel.get_by_text("Forward results", exact=True).click()
        trial = page.request.get("http://127.0.0.1:8765/api/trial12").json()
        if trial["report"].get("start"):
            page.get_by_text("M12 · Forward study", exact=True).click()
            page.get_by_text("12-bar prospective entry study", exact=True).wait_for()
            assert page.locator(".trial table").count() == 2
            assert page.locator(".trial table").last.locator(
                "tbody tr"
            ).count() == 2 + 2 * len(trial["development"].get("windows", {}))
        opp = page.request.get("http://127.0.0.1:8765/api/opportunities").json()
        if opp["batch"].get("rows"):
            page.get_by_text("M13 · Opportunities", exact=True).click()
            study = page.locator(".opportunities")
            study.get_by_text("Pre-entry selection", exact=True).wait_for()
            for n in (12, 30):
                study.get_by_text(f"{n} bars", exact=True).click()
                table = study.locator("table").first
                assert table.locator("tbody tr").count() == sum(
                    r["bars"] == n for r in opp["batch"]["rows"]
                )
                if table.locator("tbody tr").count():
                    table.locator("tbody button").last.click()
                    assert "selected" in table.locator("tbody tr").last.get_attribute(
                        "class"
                    )
        rotation = page.request.get("http://127.0.0.1:8765/api/rotation").json()[
            "batch"
        ]
        if rotation.get("rows"):
            page.get_by_text("M14 · Rotation", exact=True).click()
            panel = page.locator(".rotation")
            panel.get_by_text("Currency leadership", exact=True).wait_for()
            assert panel.locator("table").first.locator("tbody tr").count() == len(
                rotation["leaders"]
            )
            panel.get_by_label("Regime filter").select_option(label="New moves")
            assert panel.locator("table").nth(1).locator("tbody tr").count() == sum(
                bool(r["direction"]) for r in rotation["rows"]
            )
            panel.get_by_label("Regime filter").select_option(label="All")
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Rotation sample").select_option("earlier")
            panel.get_by_label("Rotation sample").select_option("forward")
        regimes = page.request.get("http://127.0.0.1:8765/api/regime-lab").json()
        if regimes.get("batch"):
            page.get_by_text("M15 · Regime lab", exact=True).click()
            panel = page.locator(".regimeLab")
            panel.get_by_text("Engine performance by regime", exact=True).wait_for()
            assert panel.locator("table").first.locator("tbody tr").count() == 6
            for n in (12, 30, 6):
                panel.get_by_text(f"{n} bars", exact=True).click()
                assert panel.locator("table").last.locator("tbody tr").count() == sum(
                    r["n"] == n for r in regimes["batch"]["rows"]
                )
            panel.get_by_label("Market condition").select_option(label="Compression")
            panel.get_by_label("Comparison period").select_option("earlier")
            panel.get_by_label("Comparison period").select_option("forward")
        confidence = page.request.get("http://127.0.0.1:8765/api/confidence").json()
        if confidence.get("batch"):
            page.get_by_text("M16 · Confidence", exact=True).click()
            panel = page.locator(".confidence")
            panel.get_by_text("Forecast confidence", exact=True).wait_for()
            assert panel.locator("table").first.locator("tbody tr").count() == 9
            assert panel.locator("table").nth(1).locator("tbody tr").count() == 6
            panel.get_by_text("6 bars · Exhaustion risk", exact=True).click()
            assert panel.locator("table").first.locator("tbody td").nth(
                1
            ).inner_text() == str(confidence["test"]["Exhaustion risk"]["All"]["calls"])
            panel.get_by_label("Currency history").select_option("JPY")
            panel.get_by_text("30 bars · Moving average", exact=True).click()
            panel.get_by_label("Confidence sample").select_option("forward")
        if page.request.get("http://127.0.0.1:8765/api/reversal").json().get("batch"):
            page.get_by_text("M17 · Reversals", exact=True).click()
            panel = page.locator(".reversal")
            panel.get_by_text("Exhaustion reversals", exact=True).wait_for()
            assert panel.locator("table").first.locator("tbody tr").count() == 4
            panel.get_by_label("Reversal sample").select_option("forward")
        if page.request.get("http://127.0.0.1:8765/api/exits").json().get("batch"):
            page.get_by_text("M18 · Exits", exact=True).click()
            panel = page.locator(".exitStudy")
            panel.get_by_text("Adaptive exit study", exact=True).wait_for()
            assert panel.locator("table").first.locator("tbody tr").count() == 6
            panel.get_by_label("Exit sample").select_option("forward")
        if (
            page.request.get("http://127.0.0.1:8765/api/persistence")
            .json()
            .get("batch")
        ):
            page.get_by_text("M19 · Persistence", exact=True).click()
            panel = page.locator(".persistence")
            panel.get_by_text("Reversal persistence", exact=True).wait_for()
            assert panel.locator("tbody tr").count() == 11
            panel.get_by_label("Persistence sample").select_option("forward")
        if (
            page.request.get("http://127.0.0.1:8765/api/continuation")
            .json()
            .get("batch")
        ):
            page.get_by_text("M20 · Breakouts", exact=True).click()
            panel = page.locator(".continuation")
            panel.get_by_text("Trend continuation and breakouts", exact=True).wait_for()
            assert panel.locator("table").last.locator("tbody tr").count() == 3
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Breakout sample").select_option("forward")
        if page.request.get("http://127.0.0.1:8765/api/quality").json().get("batch"):
            page.get_by_text("M21 · Setup quality", exact=True).click()
            panel = page.locator(".quality")
            panel.get_by_text("Pullback and breakout quality", exact=True).wait_for()
            assert panel.locator("table").last.locator("tbody tr").count() == 3
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Quality sample").select_option("forward")
        if page.request.get("http://127.0.0.1:8765/api/retest").json().get("batch"):
            page.get_by_text("M22 · Retests", exact=True).click()
            panel = page.locator(".retests")
            panel.get_by_text("Breakout entry study", exact=True).wait_for()
            panel.get_by_label("Breakout cohort").select_option("Stretched")
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Entry evaluation").select_option("forward")
            assert panel.locator("table").last.locator("tbody tr").count() == 4
        if (
            page.request.get("http://127.0.0.1:8765/api/followthrough")
            .json()
            .get("batch")
        ):
            page.get_by_text("M23 · Follow-through", exact=True).click()
            panel = page.locator(".followthrough")
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Follow-through sample").select_option("forward")
            assert panel.locator("table").first.locator("tbody tr").count() == 4
        if page.request.get("http://127.0.0.1:8765/api/capture").json().get("batch"):
            page.get_by_text("M24 · Profit capture", exact=True).click()
            panel = page.locator(".capture")
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Capture sample").select_option("forward")
            assert panel.locator("table").first.locator("tbody tr").count() == 7
        if page.request.get("http://127.0.0.1:8765/api/duration").json().get("batch"):
            page.get_by_text("M25 · Trend duration", exact=True).click()
            panel = page.locator(".duration")
            panel.get_by_text("6 bars", exact=True).click()
            panel.get_by_label("Duration sample").select_option("forward")
            assert panel.locator("table").first.locator("tbody tr").count() == 7
        if page.request.get("http://127.0.0.1:8765/api/cross").json().get("batch"):
            page.get_by_text("M26 · Cross-engine", exact=True).click()
            panel = page.locator(".crossStudy")
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Currency leg").select_option("JPY")
            panel.get_by_text("Agreement", exact=True).first.wait_for()
            panel.get_by_label("Cross sample").select_option("forward")
        if page.request.get("http://127.0.0.1:8765/api/edge-audit").json().get("batch"):
            page.get_by_text("M27 · Reliability", exact=True).click()
            panel = page.locator(".edgeAudit")
            panel.get_by_label("Forecast engine").select_option("M13 selected")
            panel.get_by_label("Market regime").select_option("Trend")
            panel.get_by_label("Audit sample").select_option("forward")
            panel.get_by_text("6 bars", exact=True).click()
            assert panel.get_by_label("Forecast engine").input_value() == "M11"
            assert panel.locator("table").first.locator("tbody tr").count() == 4
        if page.request.get("http://127.0.0.1:8765/api/legs").json().get("batch"):
            page.get_by_text("M28 · Currency direction", exact=True).click()
            panel = page.locator(".legStudy")
            panel.get_by_label("Direction cohort").select_option("JPY")
            panel.get_by_text("Confirmed currency", exact=True).first.wait_for()
            panel.get_by_label("Direction cohort").select_option("Exhaustion risk")
            panel.get_by_label("Direction sample").select_option("forward")
            panel.get_by_text("6 bars", exact=True).click()
        if page.request.get("http://127.0.0.1:8765/api/move-lab").json().get("batch"):
            page.get_by_text("M29 · Delayed entry", exact=True).click()
            panel = page.locator(".moveStudy")
            panel.get_by_label("Signal family").select_option("Exhaustion")
            panel.get_by_text("30 bars", exact=True).click()
            panel.get_by_label("Movement sample").select_option("forward")
            assert panel.locator("table").first.locator("tbody tr").count() == 5
        if (
            page.request.get("http://127.0.0.1:8765/api/consolidation")
            .json()
            .get("batch")
        ):
            page.get_by_text("M31 · Forecast dashboard", exact=True).click()
            panel = page.locator(".unified")
            panel.locator(".rolling").wait_for()
            if panel.get_by_label("Qualifying only").count():
                panel.get_by_label("Qualifying only").check()
                assert (
                    not panel.locator(".rankTable tbody")
                    .get_by_text("Cost sensitive")
                    .count()
                )
                panel.get_by_label("Qualifying only").uncheck()
            panel.get_by_label("Evidence sample").select_option("forward")
            panel.get_by_label("Forecast horizon").select_option("30")
            panel.get_by_label("Evidence sample").select_option("test")
            assert panel.locator(".evidenceBody tr").count() == 4
            assert panel.locator("table").last.locator("tbody tr").count() == 28
        page.set_viewport_size({"width": 390, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": 1440, "height": 940})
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
    page.get_by_label("Instrument", exact=True).select_option("EURUSD")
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
    page.get_by_role("button", name="Evidence", exact=True).click()
    page.locator(".receipt code").wait_for(timeout=8000)
    assert page.get_by_label("Inspect instrument").input_value() == "EURUSD"
    expected = page.request.get("http://127.0.0.1:8765/api/evidence/EURUSD/H4").json()
    assert page.locator(".receipt code").inner_text() == expected["records"][0]["input"]
    assert (
        page.locator(".evidence .grid section").first.locator("tbody tr").count() == 10
    )
    page.locator(".receipt canvas").first.wait_for()
    page.locator(".receipt .overlay").wait_for(state="hidden")
    page.screenshot(path="runtime/evidence.png", full_page=True)
    history = page.locator(".evidence .grid section").last.locator("tbody button")
    if history.count() > 1:
        history.nth(1).click()
        assert (
            page.locator(".receipt code").inner_text()
            == expected["records"][1]["input"]
        )
        history.first.click()
    page.get_by_label("Evidence universe").select_option("pair")
    page.get_by_label("Forecast engine").select_option("core")
    page.locator(".evidence .engineDetail").wait_for(timeout=8000)
    page.get_by_label("Forecast engine").select_option("macro")
    page.locator(".receipt").wait_for(timeout=8000)
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    study = page.request.get("http://127.0.0.1:8765/api/validation").json()
    if study["state"] == "Published":
        page.get_by_role("button", name="Validation", exact=True).click()
        page.get_by_text("Independent holdout", exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": 1440, "height": 940})
        table = page.locator(".validation table").first
        assert table.locator("tbody tr").count() == len(
            [r for r in study["rows"] if r["frame"] == "H4"]
        )
        table.get_by_role("button", name="Crosses · Shortlist").click()
        assert page.locator(".validation table").nth(2).locator("tbody tr").count() == 8
        page.screenshot(path="runtime/validation.png")
        page.get_by_role("button", name="Prospective", exact=True).click()
        page.locator(".validation summary").click()
        assert study["key"][:12] in page.locator(".validation summary").inner_text()
        page.get_by_text("D1 · Medium swing").click()
        page.get_by_text("Independent holdout", exact=True).wait_for()
        assert table.locator("tbody tr").count() == len(
            [r for r in study["rows"] if r["frame"] == "D1"]
        )
    audit = page.request.get("http://127.0.0.1:8765/api/integrity").json()
    if "rows" in audit:
        page.get_by_role("button", name="Diagnostics", exact=True).click()
        page.get_by_label("Audit instrument").select_option("EURUSD")
        page.get_by_label("Session boundary").select_option("UTC")
        page.get_by_label("Session filter").select_option("Withheld")
        page.locator(".audit td.warn").first.wait_for()
        page.get_by_label("Session boundary").select_option("New York")
        page.locator(".audit .grid").last.locator("tbody button").first.wait_for()
        page.get_by_label("Session boundary").select_option("UTC")
        page.locator(".audit .grid").last.locator("tbody button").first.wait_for()
        page.screenshot(path="runtime/integrity.png")
        page.get_by_role("button", name="Research diagnostics", exact=True).click()
        page.get_by_role("button", name="H4 · Short swing").click()
        page.get_by_label("Diagnostic sample").select_option(
            label="Crosses · Shortlist"
        )
        page.get_by_role("button", name="Currency", exact=True).click()
        assert page.locator(".audit table tbody tr").count() == 7
        page.get_by_role("button", name="Rolling", exact=True).click()
        assert page.locator(".audit table tbody tr").count() == 3
        page.set_viewport_size({"width": 390, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    independent = page.request.get("http://127.0.0.1:8765/api/independent").json()
    if "rows" in independent:
        page.goto("http://127.0.0.1:8765/?view=diagnostics&daily=1")
        page.get_by_label("Verification status").wait_for()
        page.locator(".audit .chart canvas").first.wait_for()
        page.locator(".audit .overlay").wait_for(state="hidden")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": 1440, "height": 940})
        page.screenshot(path="runtime/independent.png")
        page.get_by_label("Verification status").select_option("Verified")
        assert (
            page.locator(".verifiedLedger tbody tr").count()
            == independent["rows"]["EURUSD"]["accepted"]
        )
        page.get_by_label("Verification status").select_option("Excluded")
        assert page.locator(".verifiedLedger td.pos").count() == 0
        export = page.request.get("http://127.0.0.1:8765/api/independent/export")
        assert (
            export.ok and len(export.text().splitlines()) == independent["accepted"] + 1
        )
    assert not errors, errors
    browser.close()
    print("Browser smoke passed")
