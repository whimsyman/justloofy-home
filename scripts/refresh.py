"""Publish ordinary HTML and local screenshots, independent of client JavaScript."""
import argparse
import asyncio
import hashlib
import io
import re
import sys
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from PIL import Image
from playwright.async_api import async_playwright, TimeoutError as BrowserTimeout

from scripts.discover import discover, public_addresses, project_url

ROOT = Path(__file__).resolve().parents[1]
PREVIEWS = ROOT / "assets" / "previews"
START = "<!-- projects:start -->"
END = "<!-- projects:end -->"
VIEWPORT = {"width": 1200, "height": 684}
THEMED_PREVIEWS = {
    "mods.justloofy.dev": (".panorama", "#mods"),
    "ide.justloofy.dev": (".hero", ".tools article"),
}


def preview_themes(project):
    return ("day", "night") if urlsplit(project["url"]).hostname in THEMED_PREVIEWS else ("",)


def preview_name(project, theme=""):
    # A repository name can contain punctuation, but never becomes a path.
    repo = project["repo"].lower()
    if not re.fullmatch(r"[a-z0-9_.-]+", repo):
        raise ValueError(f"Unexpected repository name {repo!r}")
    return f"{repo}.{theme}.webp" if theme else f"{repo}.webp"


def version(project):
    key = f"{project['url']}|{project['updated']}"
    if project.get("published"):
        key += f"|{project['published']}"
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def preview_sources(project):
    """Use the same theme parameters as the live gallery, without changing the link."""
    parts = urlsplit(project["url"])
    sources = {}
    for theme in preview_themes(project):
        url = project["url"]
        if theme:
            params = parse_qs(parts.query, keep_blank_values=True)
            params.update(preview=version(project), theme=theme)
            url = parts._replace(query=urlencode(params, doseq=True)).geturl()
        sources[preview_name(project, theme)] = url
    return sources


def html_for_card(project, revision, lazy):
    title = escape(project["name"])
    desc = escape(project["description"])
    href = escape(project["url"], quote=True)
    domain = escape(urlsplit(project["url"]).hostname)
    poster = f' data-poster="{escape(project["poster"], quote=True)}"' if "poster" in project else ""
    loading = ' loading="lazy"' if lazy else ''
    images = []
    for theme in preview_themes(project):
        src = preview_name(project, theme)
        variant = f' data-preview-theme="{theme}"' if theme else ""
        images.append(f'<img src="assets/previews/{src}"{variant} width="{VIEWPORT["width"]}" '
                      f'height="{VIEWPORT["height"]}" alt=""{loading} decoding="async">')
    snapshots = "\n              ".join(images)
    return f'''        <li data-version="{revision}">
          <a class="project" href="{href}" target="_blank" rel="noopener">
            <div class="preview"{poster}>
              {snapshots}
            </div>
            <div class="caption">
              <h3>{title}</h3>
              <p>{desc}</p>
              <span class="domain">{domain}</span>
            </div>
          </a>
        </li>'''


async def capture(browser, url):
    """Render a public page with a fresh profile and no saved sign-in or downloads."""
    project_url(url)
    parts = urlsplit(url)
    theme = parse_qs(parts.query).get("theme", [None])[0] if parts.hostname in THEMED_PREVIEWS else None
    context = await browser.new_context(
        viewport=VIEWPORT, color_scheme="light" if theme == "day" else "dark", reduced_motion="reduce",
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
        if theme:
            for selector in THEMED_PREVIEWS[parts.hostname]:
                await page.locator(selector).first.wait_for(state="visible", timeout=8000)
        if parts.hostname == "capflare.justloofy.dev":
            await page.wait_for_function(
                "() => !document.body.innerText.includes('Checking markets')",
                timeout=30000,
            )
        await page.wait_for_timeout(1600)  # allow client rendering and redirects
        await page.evaluate("document.fonts.ready")
        await page.locator("#splash").wait_for(state="hidden", timeout=8000)
        if theme:
            if parts.hostname == "mods.justloofy.dev":
                cards = page.locator("#results .mod-card")
                if await cards.count():
                    await cards.first.wait_for(state="visible", timeout=8000)
                expected = "html.light" if theme == "day" else "html:not(.light)"
                artwork = ".panorama img"
            else:
                expected = f'html[data-theme="{theme}"]'
                artwork = f'.hero [data-sky="{theme}"] img'
            if not await page.locator(expected).count():
                raise ValueError(f"Expected {theme} theme on {parts.hostname}")
            # Never replace a working pair with a partial or broken banner.
            image = page.locator(artwork).first
            await image.wait_for(state="visible", timeout=8000)
            if not await image.evaluate("img => img.complete && img.naturalWidth > 0"):
                raise ValueError(f"Missing {theme} artwork on {parts.hostname}")
        if urlsplit(project_url(page.url)).hostname != parts.hostname:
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
    template = home.read_text(encoding="utf-8")
    before, section = template.split(START)
    prior, after = section.split(END)
    if not projects:
        raise ValueError("No verified sites. Leaving the published gallery intact.")
    PREVIEWS.mkdir(exist_ok=True)
    existing = {key: revision for revision, key in re.findall(
        r'<li data-version="(\w+)">\s*<a class="project" href="([^"]+)"', prior)}
    revisions, pictures = {}, {}
    pending = []
    active = set()
    for project in projects:
        url = project["url"]
        sources = {PREVIEWS / name: src for name, src in preview_sources(project).items()}
        active.update(sources)
        revisions[url] = version(project)
        if force or existing.get(escape(url)) != revisions[url] or not all(path.exists() for path in sources):
            pending.append((url, sources))

    async def update(browser, url, sources, slots):
        async with slots:
            try:
                # Keep day and night from the same deployment, even if one capture fails.
                captured = {}
                for path, source in sources.items():
                    captured[path] = await asyncio.wait_for(capture(browser, source), 70)
                pictures.update(captured)
                print(f"Captured {url}", flush=True)
            except Exception as exc:
                old = existing.get(escape(url))
                if not old or not all(path.exists() for path in sources):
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
                await asyncio.gather(*(update(browser, url, sources, slots) for url, sources in pending))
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
        home.write_text(markup, encoding="utf-8")
    # Only retire generated images that were referenced by the old gallery.
    for filename in re.findall(r'src="assets/previews/([a-zA-Z0-9_.-]+\.webp)"', prior):
        path = PREVIEWS / filename
        if path not in active:
            path.unlink(missing_ok=True)
    print(f"{len(cards)} live sites, {len(pictures)} new screenshots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Retake all previews")
    parser.add_argument("--channel", help="Use an installed browser such as chrome")
    args = parser.parse_args()
    asyncio.run(refresh(discover(), args.force, args.channel))
