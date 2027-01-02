"""Find live project websites from Whimsyman's public GitHub repositories."""

import ipaddress
import json
import re
import socket
import ssl
import time
from contextlib import closing
from html import unescape
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from itertools import count
from textwrap import shorten
from urllib.parse import urljoin, urlsplit


OWNER = "whimsyman"
PAGES = f"{OWNER}.github.io"
API = f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100"

# Copy is keyed by public repository name. New projects need no entry here.
COPY = {
    "ide-downloads": ("Developer tools", "Download six IDEs and the Relay AI workspace for Windows, macOS and Linux."),
    "Send": ("Send", "Send files up to 5 GB with a link that expires when you choose."),
    "scl": ("Schedule I layouts", "Compare floor plans, shopping lists and worker assignments for each property in Schedule I."),
    "SDC": ("SDC", "Makes a Steam Deck running Windows work as an Xbox or PlayStation controller, or a mouse and keyboard."),
    "supercomputing": ("Hearth", "Could you keep a supercomputer at home? A 3D model you can take apart, with the wiring and cooling worked out."),
    "Xenon": ("Xenon", "Learn to code by writing it. Your code is compiled and tested in every task."),
    "WhimsyMods": ("Whimsy Mods", "My Minecraft mods. Keystone helps you build, Bloodlines turns you into something else."),
    "aeris-docs": ("AERIS", "A C# library for menus and tools in the terminal, and small Windows apps."),
    "TradeSheets": ("TradeSheets", "Trading lessons for beginners, with charts you can play with and practice trades."),
    "capflare": ("Capflare", "Watches small crypto coins for sudden jumps in price and volume."),
}
# Public sites that Steven doesn't want on the homepage.
HIDDEN = ("vanta",)
NON_SITES = (
    "github.com", "githubusercontent.com", "gitlab.com", "bitbucket.org", "codeberg.org",
    "reddit.com", "discord.com", "discord.gg", "stackoverflow.com", "discourse.org",
    "youtube.com", "youtu.be", "twitter.com", "x.com", "facebook.com", "instagram.com",
)


def project_url(value: str) -> str:
    """Normalize a candidate or redirect. DNS is checked separately at connection time."""
    if not value or re.search(r'[\s\\<>"\x00-\x1f\x7f]', value):
        raise ValueError("Invalid website URL")
    parts = urlsplit(value)
    host = (parts.hostname or "").rstrip(".").encode("idna").decode("ascii")
    if (parts.scheme not in ("http", "https") or parts.username is not None
            or parts.port not in (None, 443 if parts.scheme == "https" else 80)
            or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]*", host)):
        raise ValueError("Expected a public website hostname")
    if (host in ("justloofy.dev", "www.justloofy.dev", "github.io")
            or any(host == h or host.endswith("." + h) for h in NON_SITES)
            or re.search(r"(^|\.)(forums?|community|discuss|localhost|local|internal)(\.|$)", host)
            or re.search(r"/(forums?|discussions?)(/|$)", parts.path, re.I)
            or (host.endswith(".github.io") and (host != PAGES or parts.path in ("", "/")))):
        raise ValueError("Not a project website")
    return parts._replace(scheme="https", netloc=host, path=parts.path or "/").geturl()


def public_addresses(host: str) -> tuple[str, ...]:
    """Reject the entire hostname if any DNS answer is non-public."""
    answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    addresses = {ipaddress.ip_address(answer[4][0]) for answer in answers}
    if not addresses or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in addresses):
        raise ValueError("Expected globally routable addresses")
    return tuple(str(ip) for ip in sorted(addresses, key=lambda ip: (ip.version, int(ip))))


def _get(url):
    """HTTPS only. Connect to the validated IP while checking TLS against the hostname."""
    parts = urlsplit(url)
    host = parts.hostname
    path = parts._replace(scheme="", netloc="", fragment="").geturl()
    context = ssl.create_default_context()
    for attempt in range(2):
        try:
            addresses = public_addresses(host)
            address = addresses[attempt % len(addresses)]
            with closing(HTTPSConnection(host, context=context, timeout=7)) as connection:
                with socket.create_connection((address, 443), timeout=7) as raw:
                    connection.sock = context.wrap_socket(raw, server_hostname=host)
                    connection.request("GET", path, headers={"User-Agent": "justloofy.dev"})
                    response = connection.getresponse()
                    if response.status >= 500 or response.status == 429:
                        raise OSError(f"HTTP {response.status} from {host}")
                    limit = 4_000_000 if host == "api.github.com" else 300_000
                    body = response.read(limit) if response.status == 200 else b""
                    return response.status, response.headers, body
        except ssl.SSLCertVerificationError:
            raise
        except (OSError, HTTPException) as exc:
            if attempt or (isinstance(exc, socket.gaierror) and exc.errno != socket.EAI_AGAIN):
                raise
            time.sleep(0.5)


def _repositories():
    # Never use the authenticated /user/repos route. Fail the build on a partial list.
    for page in count(1):
        status, _, body = _get(f"{API}&page={page}")
        if status != 200:
            raise RuntimeError(f"GitHub repository listing failed (HTTP {status})")
        repos = json.loads(body)
        if not isinstance(repos, list):
            raise ValueError("Invalid GitHub repository listing")
        for repo in repos:
            if (repo.get("private") is False and repo.get("visibility") == "public"
                    and repo.get("owner", {}).get("login", "").lower() == OWNER
                    and not (repo["fork"] or repo.get("disabled"))
                    and repo["name"].lower() not in ("justloofy-home", PAGES, OWNER, *HIDDEN)):
                yield repo
        if len(repos) < 100:
            return


class _Metadata(HTMLParser):
    title = description = image = ""
    in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            meta = dict(attrs)
            if (meta.get("name") or "").lower() == "description":
                self.description = meta.get("content") or ""
            if (meta.get("property") or "").lower() == "og:image":
                self.image = meta.get("content") or ""

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data

    def poster(self, url):
        """Keep restricted sites on the snapshot unless they publish their own image."""
        if self.image:
            try:
                image = project_url(urljoin(url, self.image))
                if urlsplit(image).hostname == urlsplit(url).hostname:
                    return image
            except ValueError:
                pass
        return ""


def _live_site(candidate):
    url = project_url(candidate)
    for _ in range(6):
        status, headers, body = _get(url)
        if status in (301, 302, 303, 307, 308) and headers.get("Location"):
            target = project_url(urljoin(url, headers["Location"]))
            host, destination = urlsplit(url).hostname, urlsplit(target).hostname
            # GitHub Pages can point at a custom domain. Other sites may add/remove www.
            if host != PAGES and host.removeprefix("www.") != destination.removeprefix("www."):
                return None
            url = target
            continue
        mime = headers.get("Content-Type", "").split(";")[0].strip().lower()
        if status != 200 or mime not in ("text/html", "application/xhtml+xml"):
            return None
        html = body.decode("utf-8", errors="replace")
        if 'class="container-lg px-3 my-5 markdown-body"' in html and "jekyll" in html.lower():
            return None  # GitHub's default README page.
        meta = _Metadata()
        meta.feed(html)
        meta.published = headers.get("Last-Modified")
        # Xenon intentionally hides its content in third-party frames. Respect
        # sites that declare an embedding restriction in their headers as well.
        meta.restricted = (urlsplit(url).hostname == "xenon.justloofy.dev"
                           or bool(headers.get("X-Frame-Options"))
                           or "frame-ancestors" in headers.get("Content-Security-Policy", "").lower())
        if not meta.title.strip() or re.search(
            r"\b(404|not found|access denied|domain for sale|just a moment|sign in to github)\b",
            meta.title, re.I,
        ):
            return None
        return url, meta
    return None


def _plain(text):
    return " ".join(re.sub(r"<[^>]*>", "", unescape(text)).split())


def _copy(repo, meta):
    name = repo["name"]
    if name in COPY:
        return COPY[name]
    slug = re.sub(r"[-_](docs|downloads|website|site)$", "", name, flags=re.I)
    title = _plain(re.split(r"\s+[|·—–-]\s+|:\s+", meta.title.strip())[0])
    if not 1 <= len(title) <= 36 or title.lower() in ("home", "welcome", "index"):
        title = " ".join(s[:1].upper() + s[1:] for s in re.split("[-_]", slug))
    description = _plain(repo.get("description") or meta.description) or f"Explore {title}."
    return title, shorten(description, width=110, placeholder="…")


def discover() -> list[dict]:
    """Return public projects newest first. Individual unavailable sites are skipped."""
    sites = []
    seen = set()
    for repo in sorted(_repositories(), key=lambda r: r["created_at"], reverse=True):
        homepage = (repo.get("homepage") or "").strip()
        if homepage and "://" not in homepage:
            homepage = "https://" + homepage.lstrip("/")
        candidates = [homepage] if homepage else []
        if repo.get("has_pages"):
            candidates.append(f"https://{PAGES}/{repo['name']}/")
        for candidate in candidates:
            try:
                result = _live_site(candidate)
            except (ValueError, OSError, HTTPException):
                continue
            if not result:
                continue
            url, meta = result
            parts = urlsplit(url)
            key = (parts.hostname.removeprefix("www."), parts.path.rstrip("/"))
            if key not in seen:
                seen.add(key)
                name, description = _copy(repo, meta)
                site = {
                    "repo": repo["name"], "url": url, "name": name, "description": description,
                    "created": repo["created_at"][:10], "updated": repo.get("pushed_at") or "",
                }
                if meta.published:
                    site["published"] = meta.published
                if meta.restricted:
                    site["poster"] = meta.poster(url)
                sites.append(site)
            break
    if not sites:
        raise RuntimeError("No live projects discovered. Keeping the previous deployment.")
    return sites


if __name__ == "__main__":
    print(json.dumps(discover(), indent=2, ensure_ascii=False))
