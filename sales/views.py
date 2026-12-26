import json
import uuid
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from inventory.models import StockLevel
from product.models import Product
from product.views import search_products

from . import services
from .forms import CloseShiftForm, OpenShiftForm, SalesFilter
from .models import Sale, Shift, sale_totals


def uses_till(view):
    return login_required(permission_required('sales.use_till', raise_exception=True)(view))


def is_manager(user):
    return user.has_perm('sales.manage_sales')


@uses_till
def till(request):
    shift = services.open_shift(request.user)
    if shift is None:
        form = OpenShiftForm(request.POST or None)
        if request.method == 'POST' and form.is_valid():
            form.instance.cashier = request.user
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                pass  # The button was pressed twice; the shift is already open.
            return redirect('sales:till')
        return render(request, 'sales/open_shift.html', {'form': form})
    return render(request, 'sales/till.html', {
        'shift': shift,
        'till_settings': {
            'symbol': settings.CURRENCY_SYMBOL,
            'search': reverse('sales:search'), 'sell': reverse('sales:sell'),
            'store': f'till-{shift.pk}',
            'text': {
                'left': _('Left: %s'), 'empty': _('No products found'), 'only': _('Only %s left in this branch.'),
                'remove': _('Remove'), 'serial': _('Serial number or IMEI'), 'quantity': _('Quantity'),
                'failed': _('No connection. The sale may not be saved: press the button again, it will not be repeated.'),
            },
        }})


@uses_till
def search(request):
    shift = services.open_shift(request.user)
    if shift is None:
        return JsonResponse({'error': _('Open a shift first.')}, status=409)
    query = request.GET.get('q', '').strip()
    products = Product.objects.filter(is_active=True)
    exact = None
    if query:
        code = Q(barcode=query)
        if query.isdigit() and len(query) < 10:
            code |= Q(sku=int(query))
        # A scanned code must mean one product; two with the same number are listed for the cashier to choose.
        found = list(products.filter(code)[:2])
        exact = found[0].pk if len(found) == 1 else None
        products = products.filter(code) if found else search_products(products, query)
    products = list(products.order_by('-id')[:40])
    levels = dict(StockLevel.objects.filter(branch=shift.branch, product__in=products).values_list('product', 'quantity'))
    return JsonResponse({'exact': exact, 'products': [{
        'id': p.pk, 'name': p.display_name, 'price': str(services.money(p.price)), 'image': p.image.url if p.image else '',
        'stock': None if p.stock is None else levels.get(p.pk, 0)} for p in products]})


@uses_till
@require_POST
def sell(request):
    try:
        data = json.loads(request.body)
        details = {
            'key': uuid.UUID(data['key']),
            'items': [(int(i['id']), int(i['quantity']), str(i.get('serial', '')).strip()[:200]) for i in data['items']],
            'method': {'cash': 'cash', 'card': 'card'}[data['method']],
            **{name: services.money(data[name] or 0) for name in ('discount', 'received', 'seen_total')},
            'customer_name': str(data.get('customer_name', '')).strip()[:120],
            'customer_phone': str(data.get('customer_phone', '')).strip()[:20],
        }
        if not 0 <= details['received'] < Decimal(10) ** 10:
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError, InvalidOperation):
        return JsonResponse({'error': _('Check the numbers in this sale.')}, status=400)
    try:
        sale = services.sell(request.user, **details)
    except services.Refused as error:
        return JsonResponse({'error': str(error)}, status=409)
    return JsonResponse({'number': sale.number, 'total': str(sale.total), 'change': str(sale.change),
                         'invoice': reverse('sales:invoice', args=[sale.pk])})


def visible_sales(user):
    sales = Sale.objects.select_related('shift__cashier', 'shift__branch')
    return sales if is_manager(user) else sales.filter(shift__cashier=user)


@uses_till
def invoice(request, pk):
    sale = get_object_or_404(visible_sales(request.user).prefetch_related('lines'), pk=pk)
    return render(request, 'sales/invoice.html', {
        'sale': sale, 'can_void': is_manager(request.user) and not sale.voided_at and not sale.shift.closed_at})


@uses_till
@require_POST
def void(request, pk):
    if not is_manager(request.user):
        raise PermissionDenied
    sale = get_object_or_404(Sale, pk=pk)
    reason = request.POST.get('reason', '').strip()[:200]
    if not reason:
        messages.error(request, _('Write the reason first.'))
    elif services.void(sale, request.user, reason):
        messages.success(request, _('The sale was cancelled and its products went back to stock.'))
    else:
        messages.error(request, _('This sale can no longer be cancelled: it is already cancelled or its shift is closed.'))
    return redirect('sales:invoice', pk=pk)


@uses_till
def sale_list(request):
    sales = visible_sales(request.user)
    today = timezone.localdate()
    initial = {'day_from': today, 'day_to': today}
    form = SalesFilter({**initial, **request.GET.dict()} if request.GET else initial)
    form.is_valid()
    data = form.cleaned_data
    query = (data.get('q') or '').strip()
    if query:
        # Looking for one invoice, whatever its day.
        number = query.upper().lstrip('S')
        match = Q(customer_phone__icontains=query) | Q(lines__serial__icontains=query)
        if number.isdigit() and len(number) < 12:
            match |= Q(pk=int(number))
        sales = sales.filter(match).distinct()
    else:
        if data.get('day_from'):
            sales = sales.filter(created_at__date__gte=data['day_from'])
        if data.get('day_to'):
            sales = sales.filter(created_at__date__lte=data['day_to'])
    if data.get('branch'):
        sales = sales.filter(shift__branch=data['branch'])
    kept = request.GET.copy()
    kept.pop('page', None)
    # Joining the lines repeats a sale, so totals are taken from the plain list of matching sales.
    totals = sale_totals(Sale.objects.filter(pk__in=sales.order_by().values('pk')))
    return render(request, 'sales/sale_list.html', {
        'form': form, 'totals': totals, 'querystring': kept.urlencode(),
        'page_obj': Paginator(sales, 30).get_page(request.GET.get('page'))})


@uses_till
def shift_list(request):
    shifts = Shift.objects.select_related('cashier', 'branch')
    if not is_manager(request.user):
        shifts = shifts.filter(cashier=request.user)
    return render(request, 'sales/shift_list.html', {'page_obj': Paginator(shifts, 30).get_page(request.GET.get('page'))})


@uses_till
def shift(request, pk):
    item = get_object_or_404(Shift.objects.select_related('cashier', 'branch'), pk=pk)
    manager = is_manager(request.user)
    if item.cashier_id != request.user.pk and not manager:
        raise PermissionDenied
    form = None
    if item.closed_at is None:
        form = CloseShiftForm(request.POST or None)
        if request.method == 'POST' and form.is_valid():
            services.close_shift(item, form.cleaned_data['counted_cash'], form.cleaned_data['note'])
            messages.success(request, _('The shift is closed.'))
            return redirect('sales:shift', pk=pk)
    # The cashier counts the drawer before seeing what should be in it.
    return render(request, 'sales/shift.html', {
        'shift': item, 'form': form, 'totals': item.totals() if item.closed_at or manager else None})
