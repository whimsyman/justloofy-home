"""Opt-in gallery test. Run with Python, Playwright and installed Google Chrome."""
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOME = "https://justloofy.dev/"


def check(page):
    requests = defaultdict(list)
    changed = None
    offline = False

    def respond(route):
        url = urlsplit(route.request.url)
        if url.hostname == "justloofy.dev":
            file = (ROOT / (url.path.lstrip("/") or "index.html")).resolve()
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
        if url.path.endswith("/xenon.png"):
            return route.fulfill(path=ROOT / "assets/previews/xenon.webp", headers=headers)
        route.fulfill(headers=headers, content_type="text/html",
                      body="" if method == "HEAD" else f"<h1>Build {build}</h1>")

    page.context.route("**/*", respond)
    page.clock.install()
    page.goto(HOME)
    cards = page.locator(".project")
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

    offline = True
    with page.expect_response(lambda r: r.request.method == "HEAD" and r.status == 503):
        page.reload()
    expect(first.locator("iframe")).to_have_count(0)
    expect(first.locator(".preview img")).to_be_visible()
    assert first.locator("img").evaluate("img => img.naturalWidth > 0")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(channel="chrome") as browser:
            check(browser.new_page(viewport={"width": 1280, "height": 820}))
    print("Live previews, automatic updates, links, layout and fallback passed.")
