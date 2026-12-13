"""Google OAuth integration tests. Only the external HTTP responses are mocked."""

import base64
import hashlib
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount, SocialToken
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse


@override_settings(
    GOOGLE_LOGIN_ENABLED=True,
    SOCIALACCOUNT_PROVIDERS={
        "google": {
            "APP": {"client_id": "test-id", "secret": "test-secret", "key": ""},
            "SCOPE": ["openid", "email", "profile"],
            "AUTH_PARAMS": {"access_type": "online", "prompt": "select_account"},
            "OAUTH_PKCE_ENABLED": True,
        }
    },
)
class GoogleFlowTests(TestCase):
    email = "alex@example.com"
    password = "Aden-native-test-95!"
    uid = "123456789012345678901"
    connect_path = "/accounts/connect-google/"

    def setUp(self):
        http = patch("requests.sessions.Session.request", autospec=True, side_effect=self.google)
        self.http = http.start()
        self.addCleanup(http.stop)
        self.login_path = reverse("google_login")
        self.callback_path = reverse("google_callback")

    def google(self, session, method, url, **kwargs):
        response = Mock(status_code=200, ok=True, headers={"content-type": "application/json"})
        if method.upper() == "POST" and url == GoogleOAuth2Adapter.access_token_url:
            data = kwargs["data"]
            self.assertEqual(data["code"], "test-code")
            self.assertEqual(data["client_id"], "test-id")
            self.assertEqual(data["redirect_uri"], self.redirect_uri)
            digest = hashlib.sha256(data["code_verifier"].encode("ascii")).digest()
            self.assertEqual(base64.urlsafe_b64encode(digest).decode().rstrip("="), self.challenge)
            response.json.return_value = {
                "access_token": "mock-access-token",
                "refresh_token": "mock-refresh-token",
                "expires_in": 3600,
            }
        elif method.upper() == "GET" and url == GoogleOAuth2Adapter.identity_url:
            self.assertEqual(kwargs["headers"]["Authorization"], "Bearer mock-access-token")
            response.json.return_value = {
                "id": self.uid,
                "email": self.email,
                "verified_email": getattr(self, "verified", True),
                "name": "Alex Example",
            }
        else:
            self.fail(f"Unexpected external request: {method} {url}")
        return response

    def start(self, *, connect=False, signup=False):
        if connect:
            response = self.client.post(self.connect_path, {"password": self.password})
        else:
            response = self.client.post(self.login_path, {"intent": "signup" if signup else "login"})
        self.assertEqual(response.status_code, 302)
        redirect = urlsplit(response["Location"])
        self.assertEqual(redirect.hostname, "accounts.google.com")
        params = parse_qs(redirect.query)
        self.assertEqual(params["client_id"], ["test-id"])
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.challenge = params["code_challenge"][0]
        self.redirect_uri = params["redirect_uri"][0]
        self.assertEqual(urlsplit(self.redirect_uri).path, self.callback_path)
        self.assertTrue(params["state"][0])
        return {"state": params["state"][0], "code": "test-code"}

    def finish(self, **kwargs):
        callback = self.start(**kwargs)
        self.http.reset_mock()
        self.result = self.client.get(self.callback_path, callback)
        self.assertEqual(self.http.call_count, 2)
        self.assertFalse(SocialToken.objects.exists())
        for token in ("mock-access-token", "mock-refresh-token"):
            self.assertNotIn(token, repr(dict(self.client.session.items())))
        return callback

    def native_user(self):
        model = get_user_model()
        fields = {"username": "alex"} if model.USERNAME_FIELD == "username" else {}
        user = model.objects.create_user(email=self.email, password=self.password, **fields)
        EmailAddress.objects.update_or_create(
            user=user, email=self.email, defaults={"primary": True, "verified": True}
        )
        return user

    def test_google_login_requires_csrf(self):
        self.assertEqual(self.login_path, "/accounts/google/login/")
        browser = Client(enforce_csrf_checks=True)
        response = browser.post(self.login_path, {"process": "login"})
        self.assertEqual(response.status_code, 403)
        self.http.assert_not_called()
        self.assertNotIn(SESSION_KEY, browser.session)

    def test_state_is_required_and_bound_to_the_browser(self):
        callback = self.start()
        self.client.get(self.callback_path, {"code": "test-code"})
        self.client.get(self.callback_path, {**callback, "state": "invalid"})
        other = Client()
        other.get(self.callback_path, callback)
        self.http.assert_not_called()
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertNotIn(SESSION_KEY, other.session)
        self.assertFalse(get_user_model().objects.exists())

    def test_google_signup_and_returning_login_reuse_one_user(self):
        self.finish()
        self.assertRedirects(self.result, "/accounts/signup/", fetch_redirect_response=False)
        self.assertFalse(get_user_model().objects.exists())
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.client.get("/accounts/signup/")
        callback = self.finish(signup=True)
        self.assertRedirects(self.result, "/accounts/login/", fetch_redirect_response=False)
        self.assertContains(self.client.get("/accounts/login/"), "Account created successfully. Sign in with Google")
        user = get_user_model().objects.get(email=self.email)
        self.assertFalse(user.has_usable_password())
        self.assertTrue(EmailAddress.objects.filter(user=user, email=self.email, verified=True).exists())
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertIsNone(user.last_login)
        self.assertEqual(self.client.get("/accounts/catalog-access/").status_code, 401)

        self.http.reset_mock()
        self.client.get(self.callback_path, callback)
        self.http.assert_not_called()

        self.finish(signup=True)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.finish()
        self.assertRedirects(self.result, "/", fetch_redirect_response=False)
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))
        self.assertEqual(self.client.get("/accounts/catalog-access/").status_code, 204)
        self.assertEqual(get_user_model().objects.count(), 1)
        account = SocialAccount.objects.get()
        self.assertEqual((account.provider, account.uid, account.user_id), ("google", self.uid, user.pk))

    def test_same_email_cannot_sign_in_or_link_automatically(self):
        user = self.native_user()
        self.finish()
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(SocialAccount.objects.exists())
        self.assertEqual(get_user_model().objects.get().pk, user.pk)

    def test_connect_requires_current_password_then_allows_google_login(self):
        user = self.native_user()
        self.client.force_login(user)
        response = self.client.post(self.connect_path, {"password": "incorrect"})
        self.assertNotEqual(urlsplit(response.get("Location", "")).hostname, "accounts.google.com")
        self.http.assert_not_called()
        self.assertFalse(SocialAccount.objects.exists())

        self.finish(connect=True)
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))
        self.assertEqual(SocialAccount.objects.get(provider="google", uid=self.uid).user_id, user.pk)
        user.refresh_from_db()
        self.assertTrue(user.check_password(self.password))

        self.client.logout()
        self.finish()
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_other_email_cannot_be_linked(self):
        user = self.native_user()
        self.client.force_login(user)
        self.email = "different@example.org"
        self.finish(connect=True)
        self.assertFalse(SocialAccount.objects.exists())
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))

    def test_unverified_google_email_cannot_create_user(self):
        self.verified = False
        self.finish(signup=True)
        self.assertFalse(get_user_model().objects.exists())
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_expired_link_request(self):
        user = self.native_user()
        self.client.force_login(user)
        callback = self.start(connect=True)
        session = self.client.session
        session["aden_link"]["issued"] -= 360
        session.save()
        self.client.get(self.callback_path, callback)
        self.assertFalse(SocialAccount.objects.exists())
