from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _

from .models import UserAddress, UserNumbers


class SignupForm(UserCreationForm):
    email = forms.EmailField(label=_('Email'))

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_('An account with this email already exists.'))
        return email


class NameForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']


class PhoneForm(forms.ModelForm):
    class Meta:
        model = UserNumbers
        fields = ['number', 'type']


class AddressForm(forms.ModelForm):
    class Meta:
        model = UserAddress
        fields = ['type', 'city', 'region', 'street', 'appartment', 'notes']
