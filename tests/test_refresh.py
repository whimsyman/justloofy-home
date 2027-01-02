"""Exercise gallery updates in a temporary site without a browser or network."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from scripts import refresh


def project(name, **overrides):
    return {
        "repo": name, "name": name, "description": f"Explore {name}.",
        "url": f"https://{name.lower()}.example/", "created": "2026-01-01",
        "updated": "2026-01-02T10:00:00Z", **overrides,
    }


class RefreshTests(IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.images = root / "assets" / "previews"
        self.images.mkdir(parents=True)
        self.home = root / "index.html"
        self.home.write_text(f"<ul>{refresh.START}\n{refresh.END}</ul>")
        self.enterContext(patch.object(refresh, "ROOT", root))
        self.enterContext(patch.object(refresh, "PREVIEWS", self.images))
        self.enterContext(patch.object(refresh, "print", create=True))
        playwright = self.enterContext(patch.object(refresh, "async_playwright"))
        self.browser = AsyncMock()
        self.launch = AsyncMock(return_value=self.browser)
        playwright.return_value.__aenter__.return_value.chromium.launch = self.launch
        self.capture = self.enterContext(patch.object(refresh, "capture", return_value=b"preview"))
        self.site = project("Studio", url="https://studio.example/?day=1&mode=dark")
        self.image = self.images / "studio.webp"

    async def publish(self, *sites, force=False):
        await refresh.refresh(sites, force=force, channel=None)
        return self.home.read_text()

    async def test_new_project_appears_first_and_metadata_is_escaped(self):
        await self.publish(self.site)
        new = project("Fresh", description='Tools & <script>alert("x")</script>')
        new["name"] = "Fresh <Beta>"
        self.capture.reset_mock()
        html = await self.publish(new, self.site)
        self.capture.assert_awaited_once_with(self.browser, new["url"])
        self.assertLess(html.index("Fresh &lt;Beta&gt;"), html.index("Studio"))
        self.assertIn('href="https://studio.example/?day=1&amp;mode=dark"', html)
        self.assertIn("Tools &amp; &lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn('src="assets/previews/fresh.webp"', html)
        self.assertEqual((self.images / "fresh.webp").read_bytes(), b"preview")
        self.assertTrue(html.startswith("<ul>") and html.endswith("</ul>"))

    async def test_cache_hits_skip_browser_even_when_copy_changes(self):
        original = await self.publish(self.site)
        self.launch.reset_mock()
        self.capture.reset_mock()
        self.assertEqual(await self.publish(self.site), original)
        updated = await self.publish({**self.site, "description": "New copy."})
        self.assertIn("New copy.", updated)
        self.launch.assert_not_awaited()
        self.capture.assert_not_awaited()

    async def test_missing_image_and_forced_update_retake_previews(self):
        await self.publish(self.site)
        self.image.unlink()
        self.capture.side_effect = [b"restored", b"forced"]
        await self.publish(self.site)
        self.assertEqual(self.image.read_bytes(), b"restored")
        await self.publish(self.site, force=True)
        self.assertEqual(self.image.read_bytes(), b"forced")

    async def test_themed_fallbacks_refresh_and_retire_together(self):
        for repo, host in (("WhimsyMods", "mods.justloofy.dev"), ("ide-downloads", "ide.justloofy.dev")):
            with self.subTest(repo=repo):
                await self.check_themed_fallbacks(project(repo, url=f"https://{host}/"))

    async def check_themed_fallbacks(self, site):
        stem = site["repo"].lower()
        day, night = [self.images / f"{stem}.{theme}.webp" for theme in ("day", "night")]
        self.capture.side_effect = [b"day", b"night"]
        html = await self.publish(site)
        self.assertIn(f'href="{site["url"]}"', html)
        for theme in ("day", "night"):
            self.assertIn(f'{stem}.{theme}.webp" data-preview-theme="{theme}"', html)
            self.capture.assert_any_await(
                self.browser, f'{site["url"]}?preview={refresh.version(site)}&theme={theme}')
        self.capture.reset_mock()
        self.assertEqual(html, await self.publish(site))
        self.capture.assert_not_awaited()

        changed = dict(site, updated="2026-01-03T12:00:00Z")
        self.capture.side_effect = [b"new day", TimeoutError()]
        self.assertEqual(html, await self.publish(changed))
        self.assertEqual((day.read_bytes(), night.read_bytes()), (b"day", b"night"))
        self.capture.side_effect = [b"new day", b"new night"]
        self.assertNotEqual(html, await self.publish(changed))
        self.assertEqual((day.read_bytes(), night.read_bytes()), (b"new day", b"new night"))

        self.capture.side_effect = [b"other"]
        await self.publish(self.site)
        self.assertFalse(day.exists() or night.exists())

    async def test_deployment_without_repo_push_and_poster_handling(self):
        await self.publish(self.site)
        self.capture.reset_mock()
        changed = dict(self.site, published="Thu, 17 Dec 2026 15:01:00 GMT")
        html = await self.publish(dict(changed, poster="https://studio.example/logo.png?v=2&day=1"))
        self.assertIn('data-poster="https://studio.example/logo.png?v=2&amp;day=1"', html)
        self.assertIn('data-poster=""', await self.publish(dict(changed, poster="")))
        self.assertNotIn('data-poster', await self.publish(changed))
        self.capture.assert_awaited_once()

    async def test_capture_outage_preserves_old_version_then_retries(self):
        original = await self.publish(self.site)
        updated = {**self.site, "updated": "2026-01-03T10:00:00Z"}
        self.capture.side_effect = [TimeoutError(), b"new preview"]
        self.assertEqual(await self.publish(updated), original)
        self.assertEqual(self.image.read_bytes(), b"preview")
        recovered = await self.publish(updated)
        self.assertIn(f'data-version="{refresh.version(updated)}"', recovered)
        self.assertEqual(self.image.read_bytes(), b"new preview")

    async def test_new_project_waits_for_first_successful_capture(self):
        original = await self.publish(self.site)
        new = project("Fresh")
        self.capture.side_effect = [TimeoutError(), b"new preview"]
        self.assertEqual(await self.publish(new, self.site), original)
        self.assertFalse((self.images / "fresh.webp").exists())
        self.assertIn("Fresh", await self.publish(new, self.site))
        self.assertEqual((self.images / "fresh.webp").read_bytes(), b"new preview")

    async def test_empty_discovery_or_total_capture_failure_cannot_erase_gallery(self):
        original = await self.publish(self.site)
        self.capture.side_effect = TimeoutError()
        for sites in ((), (project("Fresh"),)):
            with self.subTest(sites=sites), self.assertRaises(ValueError):
                await self.publish(*sites)
            self.assertEqual(self.home.read_text(), original)
            self.assertEqual(self.image.read_bytes(), b"preview")

    async def test_removal_only_retires_images_from_previous_gallery(self):
        await self.publish(self.site, project("Fresh"))
        unrelated = self.images / "other.webp"
        unrelated.write_bytes(b"unrelated")
        html = await self.publish(self.site)
        self.assertNotIn("Fresh", html)
        self.assertFalse((self.images / "fresh.webp").exists())
        self.assertEqual(unrelated.read_bytes(), b"unrelated")
        self.assertTrue(self.image.exists())
