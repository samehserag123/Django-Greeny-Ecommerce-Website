"""Selling at the till. Prices, discounts and totals are worked out here, never taken from the browser."""
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from inventory import services as stock
from product.models import MAX_QUANTITY, Product

from .models import Sale, SaleLine, Shift

CENT = Decimal('0.01')


class Refused(Exception):
    """The sale can't be made; the message is for the cashier."""


def money(value):
    return Decimal(str(value)).quantize(CENT, ROUND_HALF_UP)


def open_shift(user):
    return Shift.objects.filter(cashier=user, closed_at__isnull=True).select_related('branch').first()


@transaction.atomic
def sell(user, key, items, discount, method, received, seen_total, customer_name='', customer_phone=''):
    """`items` is a list of (product id, quantity, serial). `seen_total` is what the cashier told the customer."""
    # Holding the shift keeps it from being closed in the middle of a sale, and makes a repeated request wait.
    shift = Shift.objects.select_for_update().filter(cashier=user, closed_at__isnull=True).first()
    if shift is None:
        raise Refused(_('Open a shift first.'))
    repeated = Sale.objects.filter(key=key, shift__cashier=user).first()
    if repeated:
        return repeated
    products = Product.objects.filter(is_active=True).in_bulk([item[0] for item in items])
    if not items or any(pk not in products or not 0 < quantity <= MAX_QUANTITY for pk, quantity, _serial in items):
        raise Refused(_('A product in this sale is not available any more. Search for it again.'))

    lines = []
    for pk, quantity, serial in items:
        product, price = products[pk], money(products[pk].price)
        lines.append(SaleLine(product=product, name=product.name, name_ar=product.name_ar, price=price,
                              quantity=quantity, total=price * quantity, serial=serial))
    subtotal = sum(line.total for line in lines)
    if not 0 <= discount <= subtotal:
        raise Refused(_('The discount is not correct.'))
    if discount > (subtotal * shift.branch.max_discount / 100).quantize(CENT, ROUND_HALF_UP) \
            and not user.has_perm('sales.manage_sales'):
        raise Refused(_('Your discount limit is %(n)d%%. Ask the manager.') % {'n': shift.branch.max_discount})
    total = subtotal - discount
    if total != seen_total:
        raise Refused(_('A price has changed. Check the new total.'))
    if method == 'card':
        received = total
    elif received < total:
        raise Refused(_('The cash received is less than the total.'))

    sale = Sale.objects.create(
        key=key, shift=shift, subtotal=subtotal, discount=discount, total=total, method=method, received=received,
        customer_name=customer_name, customer_phone=customer_phone)
    for line in lines:
        line.sale = sale
    SaleLine.objects.bulk_create(lines)
    try:
        # Always in the same order, so two sales can't each hold what the other waits for.
        for line in sorted(lines, key=lambda line: line.product_id):
            stock.move(line.product, shift.branch, -line.quantity, 'sale', sale=sale, user=user)
    except stock.NotEnough as error:
        raise Refused(_('%(name)s: only %(n)d left in this branch.')
                      % {'name': error.product.display_name, 'n': error.available})
    return sale


@transaction.atomic
def void(sale, user, reason):
    """Cancel a mistaken sale while its shift is open, so the drawer still adds up."""
    shift = Shift.objects.select_for_update().get(pk=sale.shift_id)
    if shift.closed_at or not Sale.objects.filter(pk=sale.pk, voided_at__isnull=True).update(
            voided_at=timezone.now(), voided_by=user, void_reason=reason):
        return False
    stock.undo('sale_undone', user=user, sale=sale)
    return True


@transaction.atomic
def close_shift(shift, counted_cash, note):
    shift = Shift.objects.select_for_update().get(pk=shift.pk)
    if shift.closed_at is None:
        shift.expected_cash = shift.opening_cash + shift.totals()['cash']
        shift.counted_cash, shift.note, shift.closed_at = counted_cash, note, timezone.now()
        shift.save()
    return shift
