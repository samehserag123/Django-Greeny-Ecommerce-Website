from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from settings.seo import product_data

from .forms import ProductReviewForm
from .models import Brand, Category, Product

PAGE_SIZE = 12

SORTS = {
    'newest': ['-id'],
    'price_asc': ['price', '-id'],
    'price_desc': ['-price', '-id'],
}


def active_products():
    """Everything a product card needs, without one query per card."""
    return (Product.objects.filter(is_active=True)
            .select_related('brand', 'category')
            .prefetch_related('product_review'))


def to_price(value):
    try:
        price = float(value)
    except (TypeError, ValueError):
        return None
    return price if 0 <= price < 1e12 else None


def search_products(products, query):
    for word in query.split():
        products = products.filter(
            Q(name__icontains=word) | Q(name_ar__icontains=word)
            | Q(brand__name__icontains=word) | Q(brand__name_ar__icontains=word)
            | Q(category__name__icontains=word) | Q(category__name_ar__icontains=word))
    return products


def product_list(request, brand=None):
    params = request.GET
    products = active_products()
    query = params.get('q', '').strip()
    category = Category.objects.filter(slug=params.get('category', '')).first()
    min_price, max_price = to_price(params.get('min_value')), to_price(params.get('max_value'))
    on_sale = params.get('sale') == '1'
    sort = params.get('sort') if params.get('sort') in SORTS else 'newest'

    if brand:
        products = products.filter(brand=brand)
    elif params.get('brand'):
        products = products.filter(brand__slug=params['brand'])
    products = search_products(products, query)
    if category:
        products = products.filter(category=category)
    if min_price is not None:
        products = products.filter(price__gte=min_price)
    if max_price is not None:
        products = products.filter(price__lte=max_price)
    if on_sale:
        products = products.filter(old_price__gt=F('price'))

    page = Paginator(products.order_by(*SORTS[sort]), PAGE_SIZE).get_page(params.get('page'))
    kept = params.copy()
    kept.pop('page', None)

    return render(request, 'product/product_list.html', {
        'page_obj': page,
        'brand': brand,
        'canonical': category.get_absolute_url() if category and not brand else request.path,
        'brands': Brand.objects.filter(is_active=True, product_brand__is_active=True).distinct().order_by('name'),
        'category': category,
        'query': query,
        'sort': sort,
        'on_sale': on_sale,
        'min_value': params.get('min_value', '') if min_price is not None else '',
        'max_value': params.get('max_value', '') if max_price is not None else '',
        'selected_brand': params.get('brand', ''),
        'querystring': kept.urlencode(),
    })


def get_product(slug):
    product = active_products().prefetch_related('product_images', 'specs').filter(slug=slug).first()
    if product is None:
        raise Http404
    return product


def product_detail(request, slug):
    product = get_product(slug)
    related = active_products().exclude(pk=product.pk)
    if product.category:
        related = related.filter(category=product.category)
    return render(request, 'product/product_detail.html', {
        'product': product,
        'share_title': product.display_name,
        'share_image': product.image.url,
        'structured_data': product_data(request, product),
        'reviews': product.product_review.select_related('user').order_by('-data')[:50],
        'related_products': related.order_by('-id')[:4],
    })


@require_POST
@login_required
def add_review(request, slug):
    product = get_product(slug)
    form = ProductReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.user = request.user
        review.product = product
        review.save()
        messages.success(request, _('Thank you, your review was added.'))
    else:
        messages.error(request, _('Choose a rating and write your review.'))
    return redirect(product)


def brand_list(request):
    brands = Brand.objects.filter(is_active=True).annotate(
        items=Count('product_brand', filter=Q(product_brand__is_active=True))).order_by('-items', 'name')
    page = Paginator(brands, 24).get_page(request.GET.get('page'))
    return render(request, 'product/brand_list.html', {'page_obj': page})


def brand_detail(request, slug):
    brand = Brand.objects.filter(slug=slug, is_active=True).first()
    if brand is None:
        raise Http404
    return product_list(request, brand=brand)


@staff_member_required
def Product_list_debug(request):
    data = Product.objects.annotate(new_column=F('price') * 1.5)
    return render(request, 'product/product_test.html', {'data': data})
