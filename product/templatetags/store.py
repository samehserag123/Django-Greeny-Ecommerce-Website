from django import template
from django.conf import settings
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

# 24x24 outline icons.
ICONS = {
    'cart': '<circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M2 3h3l2.6 12.2a1.5 1.5 0 0 0 1.5 1.2h8.6a1.5 1.5 0 0 0 1.5-1.2L21 7H6"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5"/>',
    'search': '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    'menu': '<path d="M4 7h16M4 12h16M4 17h16"/>',
    'close': '<path d="M6 6l12 12M18 6 6 18"/>',
    'globe': '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3.5 6 3.5 9s-.5 6-3.5 9c-3-3-3.5-6-3.5-9S9 6 12 3Z"/>',
    'truck': '<path d="M2 6h12v11H2zM14 10h4l4 4v3h-8z"/><circle cx="7" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
    'cash': '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="3"/>',
    'card': '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20M6 15h4"/>',
    'phone': '<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2Z"/>',
    'mail': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    'pin': '<path d="M12 21s7-6 7-11a7 7 0 0 0-14 0c0 5 7 11 7 11Z"/><circle cx="12" cy="10" r="2.5"/>',
    'trash': '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
    'check': '<path d="m5 12 5 5 9-10"/>',
    'palette': '<path d="M12 3a9 9 0 0 0 0 18c1.5 0 2-1 2-2 0-1.500-1-1.500-1-2.500s.8-1.500 2-1.500h2.500A3.500 3.500 0 0 0 21 11.500C21 6.800 17 3 12 3Z"/><circle cx="7.500" cy="11.500" r="1"/><circle cx="11" cy="7.500" r="1"/><circle cx="15.500" cy="8.500" r="1"/>',
    'arrow': '<path d="M5 12h14M13 6l6 6-6 6"/>',
}
STAR = 'M12 2.6l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4l-5.8 3.1 1.1-6.5L2.6 9.4l6.5-.9z'


@register.simple_tag
def icon(name):
    # The arrow points along the reading direction, so it flips in Arabic.
    return format_html(
        '<svg class="icon{}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{}</svg>',
        ' flip' if name in ('arrow', 'truck') else '', mark_safe(ICONS[name]))


@register.simple_tag
def stars(rate):
    full = int(rate + 0.5)
    shapes = ''.join(
        f'<svg viewBox="0 0 24 24" class="{"on" if n <= full else ""}"><path d="{STAR}"/></svg>' for n in range(1, 6))
    return format_html('<span class="stars" aria-hidden="true">{}</span>', mark_safe(shapes))


@register.filter
def money(value):
    """The same in both languages, and kept left-to-right inside Arabic text."""
    if value is None:
        return ''
    text = f'{value:,.2f}'
    if text.endswith('.00'):
        text = text[:-3]
    return format_html('<bdi dir="ltr">{}{}</bdi>', settings.CURRENCY_SYMBOL, text)
