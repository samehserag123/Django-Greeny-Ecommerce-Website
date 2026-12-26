from django import forms
from django.utils.translation import gettext_lazy as _

from inventory.models import Branch

from .models import Shift


class OpenShiftForm(forms.ModelForm):
    class Meta:
        model = Shift
        fields = ['branch', 'opening_cash']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        branches = Branch.objects.filter(is_active=True)
        self.fields['branch'].queryset = branches
        self.fields['branch'].empty_label = None
        if len(branches) == 1:
            self.fields['branch'].initial = branches[0]
            self.fields['branch'].widget = forms.HiddenInput()


class CloseShiftForm(forms.ModelForm):
    counted_cash = forms.DecimalField(label=_('Cash in the drawer now'), min_value=0, max_digits=12, decimal_places=2)

    class Meta:
        model = Shift
        fields = ['counted_cash', 'note']


class SalesFilter(forms.Form):
    """Reads the address of the sales list; anything invalid is ignored."""
    day_from = forms.DateField(label=_('From'), required=False, widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    day_to = forms.DateField(label=_('To'), required=False, widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    branch = forms.ModelChoiceField(label=_('Branch'), required=False, queryset=Branch.objects.all(), empty_label=_('All'))
    q = forms.CharField(label=_('Invoice, phone or serial number'), required=False, max_length=60)
