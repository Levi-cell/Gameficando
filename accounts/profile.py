from django import forms


class ProfileForm(forms.Form):
    name = forms.CharField(label="Name or nickname", max_length=100, required=False,
                           widget=forms.TextInput(attrs={"autocomplete": "nickname"}))

    def signup(self, request, user):
        name = self.cleaned_data.get("name")
        if name:
            user.name = name
            user.save(update_fields=["name"])
