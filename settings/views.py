from django.db.models import Count, F, Q
from django.shortcuts import render

from product.models import Brand, Category, ProductReview
from product.views import active_products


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
