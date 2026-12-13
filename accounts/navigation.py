from django.urls import reverse


def catalog_destination(target):
    return target if target and target.startswith("/?") else "/"


def sign_in_url(target):
    target = catalog_destination(target)
    return reverse("account_login", query={"next": target} if target != "/" else None)
