import json

from django import template
from django.conf import settings
from django.utils.html import escape, format_html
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
    'heart': '<path d="M12 20.500S3.500 15.500 3.500 9.300A4.700 4.700 0 0 1 12 6.600a4.700 4.700 0 0 1 8.500 2.700c0 6.200-8.500 11.200-8.500 11.200Z"/>',
    'compare': '<path d="M12 4v16M8 20h8M5 7h14M5 7l-3 7h6zM19 7l-3 7h6z"/>',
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
def money_text(value):
    """The same in both languages; for plain text such as emails."""
    text = f'{value:,.2f}'
    return settings.CURRENCY_SYMBOL + (text[:-3] if text.endswith('.00') else text)


@register.filter
def money(value):
    """Kept left-to-right inside Arabic text."""
    return '' if value is None else format_html('<bdi dir="ltr">{}</bdi>', money_text(value))


@register.filter
def prose(text):
    """Plain text from the admin as paragraphs, "## " headings and "- " lists. Everything else is escaped."""
    html, paragraph, items = [], [], []

    def flush():
        if paragraph:
            html.append(f"<p>{'<br>'.join(paragraph)}</p>")
        if items:
            html.append(f"<ul>{''.join(items)}</ul>")
        paragraph.clear()
        items.clear()

    for line in text.splitlines():
        line = escape(line.strip())
        if line.startswith('- '):
            if paragraph:
                flush()
            items.append(f'<li>{line[2:]}</li>')
            continue
        if items or not line or line.startswith('## '):
            flush()
        if line.startswith('## '):
            html.append(f'<h2>{line[3:]}</h2>')
        elif line:
            paragraph.append(line)
    flush()
    return mark_safe(''.join(html))


@register.simple_tag
def json_ld(data):
    text = json.dumps(data, ensure_ascii=False)
    for char in '<>&':
        text = text.replace(char, f'\\u{ord(char):04x}')
    return mark_safe(f'<script type="application/ld+json">{text}</script>')


@register.simple_tag(takes_context=True)
def absolute(context, path):
    return context['request'].build_absolute_uri(path)
