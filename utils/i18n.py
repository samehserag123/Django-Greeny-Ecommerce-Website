from django.utils.translation import get_language


def localized(obj, field):
    """Return `<field>_ar` when the page is Arabic and it is filled in, else `field`."""
    if (get_language() or '').startswith('ar'):
        value = getattr(obj, f'{field}_ar', '')
        if value:
            return value
    return getattr(obj, field)
