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
        self.assertRedirects(r, self.next_page, fetch_redirect_response=False)
        user = User.objects.get(email=self.email)
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)
        self.assertEqual(user.name, "Livia")
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))
        self.assertContains(self.client.get("/accounts/"), "Livia")
        self.assertTrue(self.client.get("/accounts/session/").json()["authenticated"])
        self.client.get("/accounts/logout/")
        self.assertIn(SESSION_KEY, self.client.session)
        self.client.post("/accounts/logout/")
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
        self.assertRedirects(result, "/", fetch_redirect_response=False)
        self.assertNotIn("https://example.org", result["Location"])

    def test_anonymous_and_disabled_google(self):
        self.assertEqual(self.client.get("/accounts/").status_code, 302)
        for path in (self.login_url, self.signup_url):
            self.assertContains(self.client.get(path), "Continue with Google")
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
