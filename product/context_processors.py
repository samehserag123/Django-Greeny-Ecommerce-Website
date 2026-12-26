from content.models import Page

from .lists import compare_ids, wishlist_ids
from .models import Category


def navigation(request):
    saved = {'wishlist_ids': [], 'compare_ids': []}
    if hasattr(request, 'user'):
        saved = {'wishlist_ids': wishlist_ids(request), 'compare_ids': compare_ids(request)}
    return {
        'nav_categories': Category.objects.all(),
        'footer_pages': Page.objects.filter(is_published=True),
        **saved,
    }
