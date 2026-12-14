# [justloofy.dev](https://justloofy.dev/)

Steven’s personal site. Each project opens its live website.

[![Steven’s homepage with a pixel-art cat overlooking the city](assets/art/share.jpg)](https://justloofy.dev/)

## Local preview

Run `python3 -m http.server 8000 --bind 127.0.0.1` in this directory and open [localhost:8000](http://localhost:8000/). There’s no build step.

## Editing

- Update the introduction, project cards and profile links in `index.html`.
- Edit the themes and responsive layouts in `style.css`. The project pictures and About illustration share a two-column, three-row sprite in `assets/art/projects.webp`.
- `site.js` saves theme and layout preferences locally. The optional instrumental loop, *Lanterns*, only plays on request.
- All fonts and artwork are served locally. Licenses for Outfit and DM Sans are in `assets/fonts`. The GitHub mark comes from [Simple Icons](https://simpleicons.org/).

GitHub Pages publishes the root of `main`. Keep `CNAME` set to `justloofy.dev` when updating the site.
