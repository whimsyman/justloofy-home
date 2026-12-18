# [justloofy.dev](https://justloofy.dev/)

Steven’s portfolio. The gallery links directly to live websites. Each image is a local screenshot of its destination.

[![Steven and a purple pixel cat sleeping on a computer](assets/share.jpg)](https://justloofy.dev/)

## Adding a project

Publish a site with GitHub Pages or set the **Website** field in the About section of a public repository owned by `whimsyman`. Give the site a descriptive page title and a short description. The next refresh checks that it serves a live HTTPS page before taking a screenshot. A project appears after its first successful capture.

The refresh skips forks, duplicate URLs, source links, default README pages and unreachable sites. New projects appear first. A change to a repository’s last push time or its website URL triggers a fresh screenshot. A failed recapture keeps the last working image and retries on the next refresh.

## Automatic refresh

A local Codex schedule runs `bash scripts/publish.sh` every 12 hours when the host Mac and Codex are available. It uses Git, the GitHub CLI signed into the repository owner’s account, uv and Chrome. The site stays available on GitHub Pages between runs.

The script fetches `origin/main`, runs tests and regenerates the gallery in a temporary Git worktree. Only changes to `index.html` and generated WebP previews are committed. After a push it checks the deployed HTML. Run `bash scripts/publish.sh --check` for a dry run against the published branch.

## Development

Run `python3 -m http.server 8000 --bind 127.0.0.1` and open [localhost:8000](http://localhost:8000/). Visitors receive static HTML with links and WebP images. The project list also works with JavaScript disabled.

Use [uv](https://docs.astral.sh/uv/) and installed Google Chrome to test and regenerate the gallery.

```sh
uv run --python 3.13 --with-requirements scripts/requirements.txt -m unittest discover -s tests
uv run --python 3.13 --with-requirements scripts/requirements.txt -m scripts.refresh --channel chrome
```

Add `--force` to retake every screenshot. To use bundled Chromium, run `uv run --python 3.13 --with-requirements scripts/requirements.txt -m playwright install chromium` and omit `--channel chrome`.

- Edit the intro and About section in `index.html`. The two project comments mark the generated section.
- Change individual titles and descriptions in `scripts/discover.py`. The default copy comes from the page and repository metadata.
- Edit both themes in `style.css`. The layout, music and sorting controls live in `site.js`.
- The local fonts are Outfit and DM Sans. See `assets/fonts` for licenses. The GitHub icon comes from [Simple Icons](https://simpleicons.org/).

GitHub Pages serves the root of `main`. Keep `CNAME` set to `justloofy.dev`.
