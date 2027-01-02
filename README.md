# [justloofy.dev](https://justloofy.dev/)

Steven’s homepage and the [Xenon](https://justloofy.dev/xenon/) team page. Browse live project previews in a grid or list, search the gallery by title, description or domain, and switch between day and night.

[![Steven’s pixel-art coding room with a lavender cat asleep by the keyboard](assets/share.jpg)](https://justloofy.dev/)

## Adding a project

Publish a site with GitHub Pages or set the **Website** field in the About section of a public repository owned by `whimsyman`. Give the site a descriptive page title and a short description. The next refresh checks that it serves a live HTTPS page before taking a screenshot. A project appears after its first successful capture.

The refresh skips forks, duplicate URLs, source links, default README pages and unreachable sites. New projects appear first. Repositories listed in `HIDDEN` in `scripts/discover.py` never appear. A change to the site’s deployment date, repository push time or URL triggers a fresh fallback screenshot. A failed recapture keeps the last working image and retries on the next refresh.

## Live previews

Cards start with a local screenshot. As they come into view, the browser checks each project and loads a sandboxed preview at the same desktop dimensions. The browser checks visible previews every minute and when the tab becomes active. A changed `Last-Modified` or exposed `ETag` triggers a reload of just that preview. Sites without either header get a new version every ten minutes. Hosting caches can delay detection.

The Whimsy Mods and Developer tools previews follow the homepage theme. The refresh saves day and night screenshots together. Switching themes shows the matching screenshot until each embedded page confirms it has rendered that theme. Opening either project still uses its regular URL and keeps its own theme preference.

Xenon blocks embedding, so the gallery loads its own published Open Graph image and checks that image for changes. Sites with framing restrictions can supply a same-origin `og:image` for the same behavior. Sites that disallow cross-origin checks keep their local screenshots. Screenshots also work with JavaScript disabled or browser data saving enabled.

## Project discovery and fallback updates

A local Codex schedule runs `bash scripts/publish.sh` every 12 hours when the host Mac and Codex are available. It uses Git, the GitHub CLI signed into the repository owner’s account, uv and Chrome. The site stays available on GitHub Pages between runs.

The script fetches `origin/main`, runs tests and regenerates the gallery in a temporary Git worktree. Only changes to `index.html` and generated WebP previews are committed. After a push it checks the deployed HTML. Run `bash scripts/publish.sh --check` for a dry run against the published branch.

## Development

Run `python3 -m http.server 8000 --bind 127.0.0.1` and open [localhost:8000](http://localhost:8000/). Visitors receive static HTML with links and WebP images. The project list also works with JavaScript disabled.

Use [uv](https://docs.astral.sh/uv/) and installed Google Chrome to test and regenerate the gallery.

```sh
uv run --python 3.13 --with-requirements scripts/requirements.txt -m unittest discover -s tests
uv run --python 3.13 --with-requirements scripts/requirements.txt tests/browser_previews.py
uv run --python 3.13 --with-requirements scripts/requirements.txt -m scripts.refresh --channel chrome
```

Add `--force` to retake every screenshot. To use bundled Chromium, run `uv run --python 3.13 --with-requirements scripts/requirements.txt -m playwright install chromium` and omit `--channel chrome`.

- Edit the intro, Xenon and About sections in `index.html`. The two project comments mark the generated section.
- The Xenon page is plain HTML in `xenon/index.html`, with its layout in `xenon/xenon.css`. Update the “Last updated” line when its facts change.
- Change individual titles and descriptions in `scripts/discover.py`. The default copy comes from the page and repository metadata.
- Edit both themes in `style.css`. `theme.js` switches them on every page. The layout, music, search and sorting controls live in `site.js`.
- The day and night coding rooms in `assets` each have a portrait layout for screens up to 640 pixels wide. Run `node scripts/rooms.mjs` with Node 24+ to redraw the source pixels. With FFmpeg on PATH, `node scripts/rooms.mjs ../WhimsyMods/public/assets` also renders the matching workshop for Whimsy Mods.
- Run `uv run --python 3.13 --with-requirements scripts/requirements.txt -m scripts.share` to render the two 1200 × 630 link previews from the local pages.
- The local fonts are Pixelify Sans and Nunito. See `assets/fonts` for licenses. The GitHub icon comes from [Simple Icons](https://simpleicons.org/).

GitHub Pages serves the root of `main`. Keep `CNAME` set to `justloofy.dev`.
