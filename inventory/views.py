from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from product.models import LOW_STOCK, Product
from product.views import search_products

from . import services
from .forms import MoveForm
from .models import Branch


def manages_stock(view):
    return login_required(permission_required('inventory.manage_stock', raise_exception=True)(view))


@manages_stock
def stock_list(request):
    query, low = request.GET.get('q', '').strip(), request.GET.get('low') == '1'
    products = search_products(Product.objects.filter(is_active=True), query).order_by('name', 'id')
    if low:
        products = products.filter(levels__quantity__lte=LOW_STOCK, levels__branch__is_active=True).distinct()
    page = Paginator(products.prefetch_related('levels'), 30).get_page(request.GET.get('page'))
    branches = list(Branch.objects.filter(is_active=True))
    for product in page:
        levels = {level.branch_id: level.quantity for level in product.levels.all()}
        product.balances = [None if product.stock is None else levels.get(branch.pk, 0) for branch in branches]
    kept = request.GET.copy()
    kept.pop('page', None)
    return render(request, 'inventory/stock_list.html', {
        'page_obj': page, 'branches': branches, 'query': query, 'low': low, 'low_limit': LOW_STOCK,
        'querystring': kept.urlencode()})


@manages_stock
def stock_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = MoveForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        details = {'user': request.user, 'note': data['note']}
        try:
            if data['kind'] == 'count':
                services.count(product, data['branch'], data['quantity'], **details)
            elif data['kind'] == 'transfer':
                services.transfer(product, data['branch'], data['to_branch'], data['quantity'], **details)
            else:
                sign = -1 if data['kind'] == 'damaged' else 1
                services.move(product, data['branch'], sign * data['quantity'], data['kind'], start=sign > 0, **details)
        except services.NotEnough as error:
            form.add_error('quantity', _('This branch only has %(n)d.') % {'n': error.available})
        else:
            messages.success(request, _('The stock was updated.'))
            return redirect('inventory:product', pk=pk)
    return render(request, 'inventory/stock_product.html', {
        'product': product, 'form': form,
        'levels': product.levels.select_related('branch').order_by('branch'),
        'page_obj': Paginator(product.movements.select_related('branch', 'user', 'order', 'sale'), 30)
        .get_page(request.GET.get('page'))})
