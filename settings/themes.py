"""Which look a page uses.

A theme is a folder in templates/themes/ whose files replace the normal ones of the same name;
anything it does not have falls back to the normal template. "modern" is the normal set itself.
The visitor's own choice (a cookie) wins over the store's default (Company.theme in the admin).
"""
from contextvars import ContextVar

from django.utils.translation import gettext_lazy as _

THEMES = (
    ('modern', _('Modern')),
    ('classic', _('Classic')),
)
DEFAULT_THEME = 'modern'
COOKIE = 'theme'

_request = ContextVar('theme_request', default=None)


def store_details(request):
    """The store's Company row, read once per request."""
    if not hasattr(request, '_store_details'):
        from .models import Company
        request._store_details = Company.objects.order_by('id').last()
    return request._store_details


def current_theme():
    request = _request.get()
    if request is None:
        return DEFAULT_THEME
    if not hasattr(request, '_theme'):
        company = store_details(request)
        theme = company.theme if company else DEFAULT_THEME
        if company is None or company.allow_theme_switch:
            theme = request.COOKIES.get(COOKIE, theme)
        request._theme = theme if theme in dict(THEMES) else DEFAULT_THEME
    return request._theme


class ThemeMiddleware:
    """Lets the template loaders know which request they are working for."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _request.set(request)
        try:
            return self.get_response(request)
        finally:
            _request.reset(token)
