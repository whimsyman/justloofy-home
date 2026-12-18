"""Publish ordinary HTML and local screenshots, independent of client JavaScript."""
import argparse
import asyncio
import hashlib
import io
import re
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image
from playwright.async_api import async_playwright, TimeoutError as BrowserTimeout

from scripts.discover import discover, public_addresses, project_url

ROOT = Path(__file__).resolve().parents[1]
PREVIEWS = ROOT / "assets" / "previews"
START = "<!-- projects:start -->"
END = "<!-- projects:end -->"
VIEWPORT = {"width": 1200, "height": 684}


def preview_name(project):
    # A repository name can contain punctuation, but never becomes a path.
    repo = project["repo"].lower()
    if not re.fullmatch(r"[a-z0-9_.-]+", repo):
        raise ValueError(f"Unexpected repository name {repo!r}")
    return f"{repo}.webp"


def version(project):
    key = f"{project['url']}|{project['updated']}"
    if project.get("published"):
        key += f"|{project['published']}"
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def html_for_card(project, revision, lazy):
    title = escape(project["name"])
    desc = escape(project["description"])
    href = escape(project["url"], quote=True)
    domain = escape(urlsplit(project["url"]).hostname)
    poster = f' data-poster="{escape(project["poster"], quote=True)}"' if "poster" in project else ""
    src = preview_name(project)
    loading = ' loading="lazy"' if lazy else ''
    return f'''        <li data-version="{revision}">
          <a class="project" href="{href}" target="_blank" rel="noopener">
            <div class="preview"{poster}>
              <span class="browser" aria-hidden="true">{domain}</span>
              <img src="assets/previews/{src}" width="{VIEWPORT['width']}" height="{VIEWPORT['height']}" alt=""{loading} decoding="async">
            </div>
            <div class="caption">
              <h3>{title} <svg class="icon" aria-hidden="true"><use href="#arrow"/></svg></h3>
              <p>{desc}</p>
            </div>
          </a>
        </li>'''


async def capture(browser, url):
    """Render a public page with a fresh profile and no saved sign-in or downloads."""
    project_url(url)
    context = await browser.new_context(
        viewport=VIEWPORT, color_scheme="dark", reduced_motion="reduce",
        accept_downloads=False, service_workers="block", locale="en-US",
        timezone_id="UTC",
    )
    allowed = set()

    async def public_request(route):
        try:
            endpoint = urlsplit(route.request.url)
            if endpoint.scheme != "https" or endpoint.port not in (None, 443) or endpoint.username:
                return await route.abort()
            if endpoint.hostname not in allowed:
                await asyncio.to_thread(public_addresses, endpoint.hostname)
                allowed.add(endpoint.hostname)
        except (OSError, ValueError):
            return await route.abort()
        await route.continue_()

    try:
        await context.route("**/*", public_request)
        page = await context.new_page()
        response = await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        if response is None or not response.ok:
            raise ValueError("No successful document response")
        try:
            await page.wait_for_load_state("load", timeout=9000)
        except BrowserTimeout:
            pass  # An optional embed may still be loading.
        await page.locator("body").wait_for(state="visible", timeout=7500)
        if urlsplit(url).hostname == "capflare.justloofy.dev":
            await page.wait_for_function(
                "() => !document.body.innerText.includes('Checking markets')",
                timeout=30000,
            )
        await page.wait_for_timeout(1600)  # allow client rendering and redirects
        await page.evaluate("document.fonts.ready")
        await page.locator("#splash").wait_for(state="hidden", timeout=8000)
        if urlsplit(project_url(page.url)).hostname != urlsplit(url).hostname:
            raise ValueError("Unexpected redirect to another website")
        content = (await page.locator("body").inner_text()).strip()
        if len(content) < 12 and not await page.locator("canvas, video").count():
            raise ValueError("Blank page")
        png = await page.screenshot(animations="disabled", caret="hide", timeout=10000)
        output = io.BytesIO()
        with Image.open(io.BytesIO(png)) as screenshot:
            screenshot.save(output, "WEBP", method=6, quality=92)
        return output.getvalue()
    finally:
        await context.close()


async def refresh(projects, force, channel):
    home = ROOT / "index.html"
    template = home.read_text()
    before, section = template.split(START)
    prior, after = section.split(END)
    if not projects:
        raise ValueError("No verified sites. Leaving the published gallery intact.")
    PREVIEWS.mkdir(exist_ok=True)
    existing = {key: revision for revision, key in re.findall(
        r'<li data-version="(\w+)">\s*<a class="project" href="([^"]+)"', prior)}
    revisions, pictures = {}, {}
    pending = []
    for project in projects:
        url = project["url"]
        path = PREVIEWS / preview_name(project)
        revisions[url] = version(project)
        if force or existing.get(escape(url)) != revisions[url] or not path.exists():
            pending.append(project)

    async def update(browser, project, slots):
        url = project["url"]
        path = PREVIEWS / preview_name(project)
        async with slots:
            try:
                pictures[path] = await asyncio.wait_for(capture(browser, url), 70)
                print(f"Captured {url}", flush=True)
            except Exception as exc:
                old = existing.get(escape(url))
                if not old or not path.exists():
                    print(f"Skipping {url} until a preview is available: {exc}", file=sys.stderr)
                    del revisions[url]
                    return
                print(f"Keeping previous preview of {url}: {exc}", file=sys.stderr)
                revisions[url] = old

    if pending:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(channel=channel)
            try:
                slots = asyncio.Semaphore(3)
                await asyncio.gather(*(update(browser, p, slots) for p in pending))
            finally:
                await browser.close()

    cards = [html_for_card(p, revisions[p["url"]], i >= 2)
             for i, p in enumerate(projects) if p["url"] in revisions]
    if not cards:
        raise ValueError("No usable screenshots. Leaving the gallery intact.")
    markup = before + START + "\n" + "\n".join(cards) + "\n        " + END + after
    for path, picture in pictures.items():
        path.write_bytes(picture)
    if markup != template:
        home.write_text(markup)
    # Only retire generated images that were referenced by the old gallery.
    active = {preview_name(p) for p in projects}
    for filename in re.findall(r'src="assets/previews/([a-zA-Z0-9_.-]+\.webp)"', prior):
        if filename not in active:
            (PREVIEWS / filename).unlink(missing_ok=True)
    print(f"{len(cards)} live sites, {len(pictures)} new screenshots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Retake all previews")
    parser.add_argument("--channel", help="Use an installed browser such as chrome")
    args = parser.parse_args()
    asyncio.run(refresh(discover(), args.force, args.channel))
