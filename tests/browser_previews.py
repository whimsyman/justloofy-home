"""Opt-in gallery test. Run with Python, Playwright and installed Google Chrome."""
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOME = "https://justloofy.dev/"


def check(page):
    requests = defaultdict(list)
    changed = None
    offline = False
    mods_host = "mods.justloofy.dev"
    mods_unavailable = False

    def respond(route):
        url = urlsplit(route.request.url)
        if url.hostname == "justloofy.dev":
            file = (ROOT / url.path.lstrip("/")).resolve()
            if file.is_dir():
                file = file / "index.html"
            if file.is_relative_to(ROOT) and file.is_file():
                return route.fulfill(path=file)
            return route.fulfill(status=404)
        method = route.request.method
        requests[url.hostname].append(method)
        build = "02" if url.hostname == changed else "01"
        headers = {
            "Access-Control-Allow-Origin": "*",
            "Last-Modified": f"Mon, 01 Jun 2026 {build}:00:00 GMT",
        }
        if offline:
            return route.fulfill(status=503, headers=headers)
        if url.hostname == mods_host and method == "GET" and "preview" in parse_qs(url.query):
            if mods_unavailable:
                return route.fulfill(status=503, headers=headers)
            theme = parse_qs(url.query)["theme"][0]
            return route.fulfill(headers=headers, content_type="text/html", body=f"""
                <h1>Mods {theme}</h1>
                <script>parent.postMessage({{type:'whimsy-mods-ready',theme:'{theme}'}}, '*')</script>""")
        if url.path.endswith("/xenon.png"):
            return route.fulfill(path=ROOT / "assets/previews/xenon.webp", headers=headers)
        route.fulfill(headers=headers, content_type="text/html",
                      body="" if method == "HEAD" else f"<h1>Build {build}</h1>")

    page.context.route("**/*", respond)
    page.clock.install()
    page.goto(HOME)
    cards = page.locator(".project")
    for card in cards.all():
        target = urlsplit(card.get_attribute("href"))
        assert target.scheme == "https"
        expect(card.locator(".domain")).to_have_text(target.hostname)
    first = cards.first
    link = first.get_attribute("href")
    visible = [first, cards.nth(1)]
    hosts = [urlsplit(card.get_attribute("href")).hostname for card in visible]
    for card, host in zip(visible, hosts):
        view = "img.live-view" if card.locator("[data-poster]").count() else "iframe"
        expect(card.locator(f".preview.live {view}")).to_be_visible(timeout=12000)
        assert requests[host][:2] == ["HEAD", "GET"]
    assert len(requests) < cards.count(), "Offscreen projects should load on demand"

    # Only a changed site should reload while the visitor keeps the gallery open.
    frame = first.frame_locator(".preview.live iframe.ready")
    expect(frame.locator("h1")).to_have_text("Build 01")
    changed = hosts[0]
    page.clock.fast_forward(61000)
    expect(frame.locator("h1")).to_have_text("Build 02")
    assert requests[hosts[0]].count("GET") == 2
    assert requests[hosts[1]].count("GET") == 1

    with page.expect_popup() as opened:
        first.locator(".preview").click()
    expect(opened.value).to_have_url(link)
    opened.value.close()
    for layout in ("list", "grid"):
        page.locator(f'[data-layout="{layout}"]').click()
        expect(page.locator("html")).to_have_attribute("data-view", layout)
    page.select_option("#order", "name")
    names = cards.locator("h3").all_inner_texts()
    assert names == sorted(names, key=str.casefold)
    expect(first.locator(".preview.live iframe")).to_be_visible(timeout=12000)

    search = page.get_by_role("searchbox")
    search.fill(urlsplit(link).hostname.upper())
    expect(page.locator(".project:visible")).to_have_count(1)
    expect(page.locator(".project:visible")).to_have_attribute("href", link)
    expect(page.locator("#count")).to_have_text("1")
    search.fill("no matching project test 000")
    expect(page.locator("#no-results")).to_be_visible()
    page.get_by_role("button", name="Clear search").click()
    expect(search).to_be_focused()
    expect(page.locator("#count")).to_have_text(str(len(names)))

    # Themed previews swap immediately to the right snapshot, even after a
    # successful HEAD but failed iframe GET. The project link stays clean.
    search.fill(mods_host)
    mods = page.locator(f'a.project[href="https://{mods_host}/"]')
    day = mods.locator('[data-preview-theme="day"]')
    night = mods.locator('[data-preview-theme="night"]')
    rendered = mods.frame_locator("iframe.ready").locator("h1")
    switch = page.locator("#theme")
    expect(day).to_be_visible()
    expect(night).to_be_hidden()
    expect(rendered).to_have_text("Mods day")
    mods_unavailable = True
    with page.expect_response(lambda r: r.request.method == "GET" and r.status == 503):
        switch.evaluate("button => button.click()")
    expect(day).to_be_hidden()
    expect(night).to_be_visible()
    page.clock.fast_forward(21000)
    expect(mods.locator("iframe")).to_have_count(0)
    mods_unavailable = False
    switch.evaluate("button => button.click()")
    expect(rendered).to_have_text("Mods day")
    switch.evaluate("button => button.click()")
    expect(rendered).to_have_text("Mods night")
    expect(mods.locator("iframe")).to_have_count(1)
    switch.evaluate("button => button.click()")
    search.fill("")

    offline = True
    with page.expect_response(lambda r: r.request.method == "HEAD" and r.status == 503):
        page.reload()
    expect(first.locator("iframe")).to_have_count(0)
    expect(first.locator(".preview img")).to_be_visible()
    assert first.locator("img").evaluate("img => img.naturalWidth > 0")

    # The menu works from the keyboard and the theme choice follows navigation.
    page.set_viewport_size({"width": 375, "height": 812})
    page.locator("#theme").click()
    menu = page.locator("#menu")
    menu.click()
    expect(page.locator("#navigation a").first).to_be_focused()
    page.keyboard.press("Escape")
    expect(menu).to_be_focused()
    expect(page.locator("#navigation")).to_be_hidden()
    menu.click()
    page.locator("#navigation").get_by_text("Xenon").click()
    expect(page.locator("h1")).to_have_text("Xenon")
    expect(page.locator("html")).to_have_attribute("data-theme", "night")
    page.locator("#theme").click()
    for path in ("xenon/", "404.html", ""):
        page.goto(HOME + path)
        expect(page.locator("html")).to_have_attribute("data-theme", "day")
        page.evaluate("document.fonts.ready")
        for width in (320, 375, 780, 781, 960, 1200, 1920):
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (path, width)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(channel="chrome") as browser:
            check(browser.new_page(viewport={"width": 1280, "height": 820}))
    print("Live previews, links, layout, search, fallback, theme and mobile navigation passed.")
