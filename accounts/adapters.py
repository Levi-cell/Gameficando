import time

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse, ReauthenticationRequired
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.internal.flows.connect import do_connect
from allauth.socialaccount.models import SocialAccount
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import redirect
from django.utils.crypto import constant_time_compare

from .models import User
from .navigation import catalog_destination, sign_in_url


class AccountAdapter(DefaultAccountAdapter):
    def pre_login(self, request, user, *, signup, redirect_url, signal_kwargs, **kwargs):
        response = super().pre_login(request, user, signup=signup, redirect_url=redirect_url,
                                     signal_kwargs=signal_kwargs, **kwargs)
        if response is not None or not signup:
            return response
        # Both signup paths reach this hook after saving the account, before login().
        google = (signal_kwargs or {}).get("sociallogin") is not None
        method = "Google" if google else "your email and password"
        messages.success(request, f"Account created successfully. Sign in with {method} to open the catalog.")
        return redirect(sign_in_url(redirect_url))

    def post_login(self, request, user, *, redirect_url, **kwargs):
        return super().post_login(request, user, redirect_url=catalog_destination(redirect_url), **kwargs)

    def add_message(self, request, level, message_template=None, *args, **kwargs):
        # The catalog is static and does not consume Django flash messages.
        if message_template in {"account/messages/logged_in.txt", "account/messages/logged_out.txt"}:
            return
        return super().add_message(request, level, message_template, *args, **kwargs)

    def clean_email(self, email):
        return User.objects.normalize_email(super().clean_email(email))


def reject(request, message):
    messages.error(request, message)
    raise ImmediateHttpResponse(redirect("profile" if request.user.is_authenticated else "account_login"))


class GoogleAdapter(DefaultSocialAccountAdapter):
    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        user.name = (data.get("name") or data.get("first_name") or "")[:100]
        user.email = User.objects.normalize_email(user.email)
        return user

    def pre_social_login(self, request, sociallogin):
        # Match returning users by Google UID. Never take over an existing
        # password account on the strength of a matching email address.
        sociallogin.token = None
        account = sociallogin.account
        if account.provider != "google" or not account.uid:
            reject(request, "Google could not verify this account.")
        if sociallogin.state.get("process") == "connect":
            self.link(request, sociallogin)
        joining = (sociallogin.state.get("data") or {}).get("signup")
        if sociallogin.is_existing:
            if joining:
                reject(request, "This Google account is already registered. Sign in with Google.")
            return
        email = self.verified_email(request, sociallogin)
        if User.objects.filter(email__iexact=email).exists():
            reject(request, "Sign in with your password first, then connect Google in My account.")
        if not joining:
            messages.info(request, "Create your account with Google first, then sign in.")
            raise ImmediateHttpResponse(redirect("account_signup"))

    @staticmethod
    def verified_email(request, sociallogin):
        primary = next((e for e in sociallogin.email_addresses if e.verified and e.email), None)
        if primary is None:
            reject(request, "Choose a Google account with a verified email address.")
        return User.objects.normalize_email(primary.email)

    def link(self, request, sociallogin):
        proof = request.session.get("aden_link", {})
        nonce = (sociallogin.state.get("data") or {}).get("aden_link")
        if not (nonce and request.user.is_authenticated
                and constant_time_compare(nonce, proof.get("nonce", ""))
                and proof.get("user") == request.user.pk
                and proof.get("session") == request.session.session_key
                and 0 <= time.time() - proof.get("issued", 0) < 300):
            reject(request, "Confirm your password again before connecting Google.")
        request.session.pop("aden_link", None)
        email = self.verified_email(request, sociallogin)
        try:
            # Serialize concurrent callbacks before testing ownership and saving.
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                if not (user.is_active and user.has_usable_password()
                        and constant_time_compare(proof["hash"], user.get_session_auth_hash())):
                    reject(request, "Confirm your password again before connecting Google.")
                if user.email != email:
                    reject(request, "Choose the Google account that matches your Aden email.")
                if SocialAccount.objects.filter(user=user, provider="google").exists():
                    reject(request, "Google is already connected.")
                request.user = user
                ok, _, _ = do_connect(request, sociallogin)
                if not ok:
                    reject(request, "Google could not be connected.")
        except (User.DoesNotExist, IntegrityError, ValidationError, ReauthenticationRequired):
            reject(request, "Google could not be connected. Confirm your password and try again.")
        messages.success(request, "Google connected. You can now use either sign-in method.")
        raise ImmediateHttpResponse(redirect("profile"))
