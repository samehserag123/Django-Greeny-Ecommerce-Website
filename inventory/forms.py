from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Branch


class MoveForm(forms.Form):
    KINDS = [('received', _('Received: add')), ('count', _('Stock count: set the real number')),
             ('damaged', _('Damaged or lost: take away')), ('transfer', _('Transfer to another branch'))]
    kind = forms.ChoiceField(label=_('What happened?'), choices=KINDS)
    quantity = forms.IntegerField(label=_('Quantity'), min_value=0, max_value=1_000_000)
    branch = forms.ModelChoiceField(label=_('Branch'), queryset=Branch.objects.none(), empty_label=None)
    to_branch = forms.ModelChoiceField(label=_('To branch (transfers only)'), queryset=Branch.objects.none(), required=False)
    note = forms.CharField(label=_('Note'), max_length=200, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        branches = Branch.objects.filter(is_active=True)
        for name in ('branch', 'to_branch'):
            self.fields[name].queryset = branches
        if len(branches) < 2:
            self.fields['kind'].choices = self.KINDS[:-1]
            del self.fields['to_branch']
            self.fields['branch'].initial = branches[0] if branches else None

    def clean(self):
        data = super().clean()
        kind = data.get('kind')
        if kind and kind != 'count' and data.get('quantity') == 0:
            self.add_error('quantity', _('Enter 1 or more.'))
        if kind == 'transfer' and (not data.get('to_branch') or data['to_branch'] == data.get('branch')):
            self.add_error('to_branch', _('Choose a different branch.'))
        return data
