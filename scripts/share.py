"""Render both Open Graph cards from the site's local HTML, fonts and artwork."""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CARD_STYLE = """
body > :not(.masthead, .scene, main), main > :not(.scene),
.masthead #navigation, .controls, .cta { display: none; }
.masthead { background: transparent; border: 0; position: absolute; inset: 78px auto auto 64px; }
.bar { width: auto; min-height: 0; }
.brand { font-size: 36px; }
.scene { height: 630px; border: 0; background-position-x: 73%; }
.intro { width: auto; padding: 146px 0 0 64px; display: block; }
.greeting { width: 550px; }
.greeting h1 { font-size: 73px; }
.greeting p { font-size: 27px; width: 490px; line-height: 1.35; text-wrap: balance; }
"""


def render(browser):
    page = browser.new_page(viewport={"width": 1200, "height": 630})

    def local_only(route):
        if route.request.resource_type == "script":
            return route.abort()
        url = urlsplit(route.request.url)
        asset = (ROOT / url.path.lstrip("/")).resolve()
        if url.hostname == "justloofy.dev" and asset.is_relative_to(ROOT) and asset.is_file():
            return route.fulfill(path=asset)
        route.abort()

    page.route("**/*", local_only)
    for source, output in (("index.html", "share.jpg"), ("xenon/index.html", "share-xenon.jpg")):
        page.goto(f"https://justloofy.dev/{source}")
        page.add_style_tag(content=CARD_STYLE)
        page.evaluate("document.fonts.ready")
        page.screenshot(path=ROOT / "assets" / output, type="jpeg", quality=94)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(channel="chrome") as browser:
            render(browser)
