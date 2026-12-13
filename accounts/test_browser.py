import os
import secrets
import unittest

from django.test import LiveServerTestCase, override_settings
from django.urls import include, path


urlpatterns = [path("", include("aden.urls")), path("", include("aden.catalog"))]


@unittest.skipUnless(os.environ.get("ADEN_BROWSER_TESTS") == "1", "Optional Playwright checks")
@override_settings(ALLOWED_HOSTS=["localhost", "127.0.0.1", "testserver"], DEBUG=True,
                   STATIC_URL="/static/", MEDIA_URL="/media/", ROOT_URLCONF="accounts.test_browser",
                   GOOGLE_LOGIN_ENABLED=False)
class AccountBrowserTests(LiveServerTestCase):
    host = "127.0.0.1"

    def test_guest_to_account_and_back(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            try:
                context = browser.new_context(viewport={"width": 390, "height": 844})
                page = context.new_page()
                page.set_default_timeout(14000)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                path = "/?cronica=c4&tipo=item"
                email = "e2e@example.org"
                password = secrets.token_urlsafe(18)
                page.goto(self.live_server_url + path)
                self.assertIn("/accounts/login/", page.url)
                self.assertEqual(page.locator(".backlink, #explore").count(), 0)
                page.get_by_role("link", name="Create account", exact=True).click()
                self.assertEqual(page.locator(".backlink").count(), 0)
                page.locator("#id_name").fill("Aden Traveler")
                page.locator("#id_email").fill(email)
                page.locator("#id_password1").fill(password)
                page.locator(".reveal").first.click()
                self.assertEqual(page.locator("#id_password1").get_attribute("type"), "text")
                page.locator(".reveal").first.click()
                page.locator("#id_password2").fill(password)
                page.get_by_role("button", name="Create account", exact=True).click()
                page.get_by_text("Account created successfully.", exact=False).wait_for()
                self.assertIn("/accounts/login/", page.url)
                self.assertFalse(page.request.get(self.live_server_url + "/accounts/session/").json()["authenticated"])
                page.locator("#id_login").fill(email)
                page.locator("#id_password").fill(password)
                page.get_by_role("button", name="Sign in", exact=True).click()
                page.get_by_role("link", name="My account", exact=True).wait_for()
                page.locator("#results .record-row").first.wait_for(timeout=30000)
                self.assertIn("cronica=c4", page.url)
                self.assertIn("tipo=item", page.url)
                other = context.new_page()
                other.goto(self.live_server_url + "/?cronica=interlude&tipo=item")
                other.locator("#results .record-row").first.wait_for(timeout=30000)
                page.bring_to_front()
                page.get_by_role("link", name="My account", exact=True).click()
                page.get_by_role("heading", name="Aden Traveler").wait_for()
                page.get_by_role("button", name="Sign out", exact=True).click()
                page.set_viewport_size({"width": 1366, "height": 820})
                page.locator("#id_login").wait_for()
                self.assertIn("/accounts/login/", page.url)
                other.bring_to_front()
                other.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
                other.locator("#id_login").wait_for()
                self.assertEqual(other.locator("#explore").count(), 0)
                other.close()
                page.go_back()
                page.locator("#id_login").wait_for()
                self.assertEqual(page.locator("#explore").count(), 0)
                page.locator("#id_login").fill(email.upper())
                page.locator("#id_password").fill(password)
                page.get_by_label("Remember me").check()
                page.get_by_role("button", name="Sign in", exact=True).click()
                page.get_by_role("link", name="My account", exact=True).wait_for()
                page.locator("#results .record-row").first.wait_for(timeout=30000)
                self.assertEqual(errors, [])
            finally:
                browser.close()
