"""Offline regression checks for the scheduled project refresh."""

import json
import socket
import unittest
from unittest.mock import call, patch

from scripts import discover as projects


def repository(name, **fields):
    return {
        "name": name, "owner": {"login": "whimsyman"}, "visibility": "public",
        "private": False, "fork": False, "created_at": "2026-11-10T10:00:00Z",
        "has_pages": False, **fields,
    }


def listing(*repos):
    return 200, {}, json.dumps(repos).encode()


def website(title="Studio", extra=""):
    html = f"<html><head><title>{title}</title>{extra}</head><body>Project</body></html>"
    return 200, {"Content-Type": "text/html; charset=utf-8"}, html.encode()


class ProjectDiscoveryTests(unittest.TestCase):
    @patch.object(projects, "_get")
    def test_pagination_and_exclusions(self, get):
        excluded = [
            repository("internal", visibility="internal"),
            repository("private", private=True),
            repository("external", owner={"login": "someone"}),
            repository("fork", fork=True), repository("disabled", disabled=True),
            repository("justloofy-home"),
        ]
        get.side_effect = [
            listing(*excluded, *[repository("justloofy-home")] * (100 - len(excluded))),
            listing(repository("WhimsyMods", has_pages=True)),
        ]
        self.assertEqual([r["name"] for r in projects._repositories()], ["WhimsyMods"])
        self.assertEqual(get.call_args_list, [
            call(projects.API + "&page=1"), call(projects.API + "&page=2")
        ])

    @patch.object(projects, "_get")
    def test_newest_first_custom_domain_and_non_pages_homepage(self, get):
        get.side_effect = [
            listing(
                repository("WhimsyMods", has_pages=True),
                repository("studio", homepage="studio.example", has_pages=True),
                repository("studio-web", homepage="http://studio.example/",
                           created_at="2026-11-10T10:10:00Z", pushed_at="2026-11-15T06:15:30Z"),
            ),
            website("Studio — Workspace", '<meta name="description" content="Edit &amp; share.">'),
            (301, {"Location": "http://mods.justloofy.dev"}, b""),
            website("Whimsy Mods"),
            website("Duplicate"),
        ]
        result = projects.discover()
        self.assertEqual(result[0], {
            "repo": "studio-web", "name": "Studio", "description": "Edit & share.",
            "url": "https://studio.example/", "created": "2026-11-10",
            "updated": "2026-11-15T06:15:30Z",
        })
        self.assertEqual(len(result), 2)
        self.assertEqual(result[1]["url"], "https://mods.justloofy.dev/")
        self.assertEqual(result[1]["updated"], "")
        self.assertEqual(result[1]["name"], "Whimsy Mods")
        self.assertEqual(get.call_args_list[1:4], [
            call("https://studio.example/"), call("https://whimsyman.github.io/WhimsyMods/"),
            call("https://mods.justloofy.dev/"),
        ])
        self.assertEqual(get.call_count, 5)

    @patch.object(projects, "_get")
    def test_dead_homepage_falls_back_to_pages_and_plain_text(self, get):
        get.side_effect = [
            listing(repository("cool-tool-docs", has_pages=True, homepage="https://gone.example",
                               description="A <b>new</b> tool.\n Try it.")),
            socket.gaierror("Cannot resolve"), website("Home"),
        ]
        project, = projects.discover()
        self.assertEqual(project["name"], "Cool Tool")
        self.assertEqual(project["description"], "A new tool. Try it.")
        self.assertEqual(project["url"], "https://whimsyman.github.io/cool-tool-docs/")

    @patch.object(projects, "_get")
    def test_rejects_errors_readmes_downloads_and_unrelated_redirects(self, get):
        cases = [
            (404, {}, b""), (200, {"Content-Type": "application/pdf"}, b"download"),
            website("Site not found"), website(""), website("Just a moment…"),
            website("README", '<meta name="generator" content="Jekyll"><div class="container-lg px-3 my-5 markdown-body">'),
            (302, {"Location": "https://unrelated.example"}, b""),
        ]
        for response in cases:
            with self.subTest(response=response):
                get.return_value = response
                self.assertIsNone(projects._live_site("https://site.example"))
        self.assertEqual(get.call_count, len(cases))

    def test_invalid_destinations(self):
        for url in (
            "http://localhost", "https://127.0.0.1", "https://[::1]/", "file:///etc/",
            "https://user@site.example/", "https://site.example:8000/", "https://justloofy.dev/",
            "https://github.com/whimsyman/WhimsyMods", "https://forums.example.com/thread",
            "https://www.reddit.com/", "https://other.github.io/app/",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                projects.project_url(url)
        self.assertEqual(projects.project_url("http://Xenon.justloofy.dev"), "https://xenon.justloofy.dev/")

    @patch.object(projects, "_get", return_value=(301, {"Location": "http://10.0.0.1/"}, b""))
    def test_validates_redirect_before_connecting(self, get):
        with self.assertRaises(ValueError):
            projects._live_site("https://whimsyman.github.io/Example/")
        get.assert_called_once()

    @patch("socket.getaddrinfo")
    def test_mixed_dns_answers_fail_closed(self, resolve):
        public = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("185.199.108.153", 443))
        resolve.return_value = [public]
        self.assertEqual(projects.public_addresses("site.example"), ("185.199.108.153",))
        for ip in ("10.0.0.2", "127.0.0.1", "169.254.169.254", "::1", "fc00::1", "224.0.0.1"):
            resolve.return_value = [public, (None, None, None, "", (ip, 443))]
            with self.subTest(ip=ip), self.assertRaises(ValueError):
                projects.public_addresses("site.example")

    @patch.object(projects, "_get")
    def test_api_failures_and_empty_catalogue_stop_deployment(self, get):
        for response in ((403, {}, b""), listing(), listing(repository("desktop"))):
            get.return_value = response
            with self.assertRaises(RuntimeError):
                projects.discover()

    @patch.object(projects, "_get")
    def test_deployment_and_embedded_image_metadata(self, get):
        date = "Thu, 17 Dec 2026 15:01:00 GMT"
        for host, policy, image, expected in [
            ("xenon.justloofy.dev", {}, "/share.png", "https://xenon.justloofy.dev/share.png"),
            ("new.example", {"X-Frame-Options": "DENY"}, "logo.jpg", "https://new.example/logo.jpg"),
            ("new.example", {"Content-Security-Policy": "frame-ancestors 'none'"}, "https://other.example/b.png", ""),
            ("new.example", {}, "logo.png", None),
        ]:
            with self.subTest(host=host, policy=policy):
                status, headers, html = website(extra=f'<meta property="og:image" content="{image}">')
                get.side_effect = [
                    listing(repository("Studio", homepage=host)),
                    (status, {**headers, **policy, "Last-Modified": date}, html),
                ]
                project, = projects.discover()
                self.assertEqual(project.get("poster"), expected)
                self.assertEqual(project["published"], date)


if __name__ == "__main__":
    unittest.main()
