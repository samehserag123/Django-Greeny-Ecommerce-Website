from django import forms

from .models import Order


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['full_name', 'phone', 'city', 'address', 'notes']
        widgets = {
            'full_name': forms.TextInput(attrs={'autocomplete': 'name', 'dir': 'auto'}),
            'phone': forms.TextInput(attrs={'autocomplete': 'tel', 'type': 'tel', 'dir': 'ltr'}),
            'city': forms.TextInput(attrs={'autocomplete': 'address-level2', 'dir': 'auto'}),
            'address': forms.TextInput(attrs={'autocomplete': 'street-address', 'dir': 'auto'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ['full_name', 'phone', 'city', 'address']:
            self.fields[name].required = True
