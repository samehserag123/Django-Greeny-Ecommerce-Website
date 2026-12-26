"""The visitor's saved products: a wishlist (kept with the account) and a comparison (kept in the session)."""
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from utils.requests import is_ajax, safe_next

from .models import Product, WishlistItem
from .views import active_products

COMPARE_LIMIT = 4


def wishlist_ids(request):
    if not request.user.is_authenticated:
        return []
    return list(WishlistItem.objects.filter(user=request.user, product__is_active=True)
                .order_by('-id').values_list('product_id', flat=True))


def compare_ids(request):
    return request.session.get('compare', [])


def in_order(ids):
    found = active_products().prefetch_related('specs').in_bulk(ids)
    return [found[pk] for pk in ids if pk in found]


def answer(request, message, on, count, ok=True):
    if is_ajax(request):
        return JsonResponse({'message': message, 'on': on, 'count': count, 'ok': ok})
    (messages.success if ok else messages.error)(request, message)
    return redirect(safe_next(request, reverse('home')))


@require_POST
def toggle_wishlist(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    if not request.user.is_authenticated:
        login_url = f"{reverse('login')}?next={product.get_absolute_url()}"
        return JsonResponse({'login': login_url}, status=401) if is_ajax(request) else redirect(login_url)
    item, added = WishlistItem.objects.get_or_create(user=request.user, product=product)
    if not added:
        item.delete()
    return answer(request, _('Saved to your wishlist.') if added else _('Removed from your wishlist.'),
                  added, len(wishlist_ids(request)))


@login_required
def wishlist(request):
    return render(request, 'product/wishlist.html', {'products': in_order(wishlist_ids(request))})


@require_POST
def toggle_compare(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    # Products hidden since they were added must not take up a place.
    ids = [p.pk for p in in_order(compare_ids(request))]
    added = product.pk not in ids
    if added and len(ids) >= COMPARE_LIMIT:
        return answer(request, _('You can compare up to %(n)d products. Remove one first.') % {'n': COMPARE_LIMIT},
                      False, len(ids), ok=False)
    ids = ids + [product.pk] if added else [pk for pk in ids if pk != product.pk]
    request.session['compare'] = ids
    return answer(request, _('Added to the comparison.') if added else _('Removed from the comparison.'),
                  added, len(ids))


def compare(request):
    products = in_order(compare_ids(request))
    # Lines are matched by their English name; a product without one gets an empty cell.
    names = {}
    for product in products:
        for spec in product.specs.all():
            names.setdefault(spec.name, spec.display_name)
    rows = []
    for name, label in names.items():
        rows.append((label, [next((s.display_value for s in p.specs.all() if s.name == name), '') for p in products]))
    return render(request, 'product/compare.html', {'products': products, 'rows': rows})
