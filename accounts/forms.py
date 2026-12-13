from allauth.account.forms import LoginForm as BaseLoginForm, SignupForm as BaseSignupForm
from django import forms


class LoginForm(BaseLoginForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["login"].label = "Email"
        self.fields["login"].widget.attrs.update(placeholder="you@example.com", autocomplete="username")
        self.fields["password"].widget.attrs["placeholder"] = "Your password"


class SignupForm(BaseSignupForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(["name", "email", "password1", "password2"])
        for field in self.fields.values():
            field.widget.attrs.pop("autofocus", None)
        self.fields["name"].widget.attrs["placeholder"] = "Optional"
        self.fields["email"].widget.attrs["placeholder"] = "you@example.com"
        self.fields["password1"].widget.attrs["placeholder"] = "At least 10 characters"
        self.fields["password2"].label = "Confirm password"
        self.fields["password2"].widget.attrs["placeholder"] = "Repeat your password"


class ConnectForm(forms.Form):
    password = forms.CharField(strip=False, max_length=4096, label="Current password",
                               widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
