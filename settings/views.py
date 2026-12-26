from django.db.models import Count, F, Q
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from product.models import Brand, Category, ProductReview
from product.views import active_products

from .themes import COOKIE, THEMES


def home(request):
    products = active_products()
    return render(request, 'settings/home.html', {
        'categories': Category.objects.annotate(items=Count('products', filter=Q(products__is_active=True))).order_by('order', 'name'),
        'sale': products.filter(old_price__gt=F('price')).order_by('-id')[:4],
        'feature': products.filter(flag='Feature').order_by('-id')[:4],
        'new': products.filter(flag='New').order_by('-id')[:4],
        'brands': Brand.objects.filter(is_active=True).order_by('name')[:8],
        'reviews': (ProductReview.objects.filter(product__is_active=True, rate__gte=4)
                    .select_related('user', 'product').order_by('-data')[:3]),
    })


def info_page(request, template):
    return render(request, f'settings/{template}.html')


@require_POST
def set_theme(request):
    target = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        target = '/'
    response = redirect(target)
    if request.POST.get('theme') in dict(THEMES):
        response.set_cookie(COOKIE, request.POST['theme'], max_age=365 * 24 * 3600, samesite='Lax', httponly=True)
    return response
