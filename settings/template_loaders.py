from django.conf import settings
from django.template.loaders import cached, filesystem

from .themes import current_theme


class ThemeLoader(filesystem.Loader):
    """Looks only in the folder of the current theme."""
    def get_dirs(self):
        return [settings.BASE_DIR / 'templates' / 'themes' / current_theme()]


class CachedLoader(cached.Loader):
    """Django's template cache, kept separately for each theme."""
    def cache_key(self, template_name, skip=None):
        return f'{current_theme()}:{super().cache_key(template_name, skip)}'
