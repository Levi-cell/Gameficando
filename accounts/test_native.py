from urllib.parse import urlencode

from django.contrib.auth import SESSION_KEY
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings

from .models import User


@override_settings(GOOGLE_LOGIN_ENABLED=False)
class NativeLoginTests(TestCase):
    password = "Citrine-pine-q7#river"
    email = "livia@example.org"
    signup_url = "/accounts/signup/"
    login_url = "/accounts/login/"
    next_page = "/?cronica=interlude&ficha=npc&id=30042"

    def setUp(self):
        cache.clear()
        self.data = {"name": "Livia", "email": "LiVia@example.org",
                     "password1": self.password, "password2": self.password, "next": self.next_page}

    def test_signup_session_logout_login(self):
        r = self.client.post(self.signup_url, self.data)
        login_page = self.login_url + "?" + urlencode({"next": self.next_page})
        self.assertRedirects(r, login_page, fetch_redirect_response=False)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(self.client.get("/accounts/session/").json()["authenticated"])
        self.assertContains(self.client.get(login_page), "Account created successfully. Sign in with your email")
        self.assertNotContains(self.client.get(login_page), "Account created successfully")
        self.assertEqual(self.client.get("/accounts/catalog-access/").status_code, 401)
        user = User.objects.get(email=self.email)
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)
        self.assertEqual(user.name, "Livia")
        self.assertIsNone(user.last_login)
        response = self.client.post(self.login_url, {"login": self.email, "password": self.password})
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/accounts/catalog-access/").status_code, 204)
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))
        self.assertContains(self.client.get("/accounts/"), "Livia")
        self.assertTrue(self.client.get("/accounts/session/").json()["authenticated"])
        self.client.get("/accounts/logout/")
        self.assertIn(SESSION_KEY, self.client.session)
        self.assertRedirects(self.client.post("/accounts/logout/"), self.login_url)
        self.assertEqual(self.client.get("/accounts/catalog-access/").status_code, 401)
        status = self.client.get("/accounts/session/")
        self.assertIn("no-store", status.headers["Cache-Control"])
        self.assertEqual(status.json(), {"authenticated": False})
        self.client.post(self.login_url, {"login": self.email, "password": "wrong"})
        self.assertNotIn(SESSION_KEY, self.client.session)
        login = self.client.post(self.login_url, {
            "login": self.email.upper(), "password": self.password, "remember": "on", "next": self.next_page,
        })
        self.assertRedirects(login, self.next_page, fetch_redirect_response=False)
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_bad_credentials_and_duplicate_registration(self):
        for fields in [
            {"password2": "Something-else"},
            {"password1": "xyz", "password2": "xyz"},
            {"password1": "918273648562", "password2": "918273648562"},
            {"email": "no-at"},
        ]:
            response = self.client.post(self.signup_url, {**self.data, **fields})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
            self.assertFalse(User.objects.exists())
        user = User.objects.create_user(email=self.email, password="Existing-51!auth")
        self.client.post(self.signup_url, self.data)
        self.assertNotIn(SESSION_KEY, self.client.session)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Existing-51!auth"))
        self.assertEqual(User.objects.count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([User(email=self.email.upper())])

    def test_csrf_and_external_next(self):
        browser = Client(enforce_csrf_checks=True)
        for path in [self.signup_url, self.login_url, "/accounts/logout/"]:
            self.assertEqual(browser.post(path, self.data).status_code, 403)
        result = self.client.post(self.signup_url, {**self.data, "next": "https://example.org/"})
        self.assertRedirects(result, self.login_url)
        for destination in ("https://example.org/", "/accounts/", "/accounts/logout/", "/data/catalog.js"):
            with self.subTest(destination=destination):
                r = self.client.post(self.login_url, {"login": self.email, "password": self.password,
                                                      "next": destination})
                self.assertRedirects(r, "/", fetch_redirect_response=False)
                self.client.logout()
        self.assertNotIn("https://example.org", result["Location"])

    def test_anonymous_and_disabled_google(self):
        self.assertEqual(self.client.get("/accounts/").status_code, 302)
        for path in (self.login_url, self.signup_url):
            page = self.client.get(path)
            self.assertContains(page, "Sign in with Google" if path == self.login_url else "Sign up with Google")
            self.assertNotContains(page, "Back to catalog")
            self.assertNotContains(page, 'href="/"')
            self.assertContains(self.client.get(path), "Google sign-in is temporarily unavailable")
        self.assertEqual(self.client.post("/accounts/google/login/")["Location"], self.login_url)
        self.assertEqual(self.client.get("/accounts/password/reset/").status_code, 404)
        self.assertEqual(self.client.get("/accounts/google/login/token/").status_code, 404)
        self.assertEqual(self.client.get("/.env").status_code, 404)

    def test_inactive_user_cannot_sign_in(self):
        User.objects.create_user(self.email, self.password, is_active=False)
        self.client.post(self.login_url, {"login": self.email, "password": self.password})
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_remember_unchecked_and_rate_limit(self):
        User.objects.create_user(self.email, self.password)
        self.client.post(self.login_url, {"login": self.email, "password": self.password})
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.client.logout()
        for _ in range(5):
            self.client.post(self.login_url, {"login": self.email, "password": "invalid"})
        self.client.post(self.login_url, {"login": self.email, "password": self.password})
        self.assertNotIn(SESSION_KEY, self.client.session)


@override_settings(ROOT_URLCONF="accounts.test_browser")
class CatalogAccessTests(TestCase):
    def test_anonymous_catalog_is_private_including_downloads(self):
        for path in ("/", "/?cronica=c4&tipo=item", "/index.html", "/biblioteca.js",
                     "/data/catalog.js", "/data/interlude.js", "/data/c4.js.gz",
                     "/acervo/catalogos-por-edicao.zip", "/assets/field-guide.js"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith("/accounts/login/"))
                self.assertIn("no-store", response.headers["Cache-Control"])
        for path in ("/biblioteca.css", "/assets/aden.webp", "/assets/aden-sigil.svg",
                     "/assets/accounts.js", "/assets/accounts.css"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_proxy_login_destination(self):
        for path in ("/data/c4.js", "//example.org", "https://example.org", "/?x=" + "a" * 1024):
            response = self.client.get("/accounts/catalog-access/", HTTP_X_ORIGINAL_URI=path)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response["X-Aden-Login"], "/accounts/login/")
        path = "/?cronica=c4&tipo=item"
        response = self.client.get("/accounts/catalog-access/", HTTP_X_ORIGINAL_URI=path)
        self.assertEqual(response["X-Aden-Login"], "/accounts/login/?" + urlencode({"next": path}))

    def test_signed_in_then_signed_out(self):
        self.client.force_login(User.objects.create_user("reader@example.org", "Bookworm12!?"))
        for path in ("/", "/index.html", "/data/catalog.js", "/biblioteca.js"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertIn("no-store", response.headers["Cache-Control"])
        self.client.post("/accounts/logout/")
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get("/data/catalog.js").status_code, 302)
