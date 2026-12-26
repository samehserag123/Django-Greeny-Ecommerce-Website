from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from product.views import active_products

from .models import Article, Page


def blog(request):
    page = Paginator(Article.published(), 9).get_page(request.GET.get('page'))
    return render(request, 'content/blog.html', {'page_obj': page})


def article(request, slug):
    item = get_object_or_404(Article.published(), slug=slug)
    return render(request, 'content/article.html', {
        'article': item,
        'share_title': item.display_title,
        'share_image': item.image.url,
        'products': active_products().filter(article=item),
    })


def page(request, slug):
    return render(request, 'content/page.html', {'page': get_object_or_404(Page, slug=slug, is_published=True)})
