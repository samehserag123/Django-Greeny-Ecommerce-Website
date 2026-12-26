"""Cart and order rules. Prices and totals are always worked out here, never taken from the browser."""
import datetime
import time

import stripe
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils.translation import get_language

from inventory import services as stock
from settings.models import DeliveryFee

from .models import Cart, CartDetail, Coupon, Order, OredrDetail

# How long a buyer has to pay by card before the products go back on sale. Stripe's minimum is 30 minutes.
PAYMENT_WINDOW = 35 * 60


class OutOfStock(Exception):
    """The cart asks for more than is left."""


def get_active_cart(user):
    cart = Cart.objects.filter(user=user, status='Inprogress').order_by('-id').first()
    return cart or Cart.objects.create(user=user, status='Inprogress')


def set_quantity(cart, product, quantity):
    """Returns the quantity really set: never more than is in stock, and 0 if the product is sold out."""
    quantity = min(max(quantity, 1), product.max_quantity)
    if not quantity:
        return 0
    CartDetail.objects.update_or_create(cart=cart, product=product, defaults={
        'quantity': quantity,
        'price': product.price,
        'total': round(product.price * quantity, 2),
    })
    return quantity


def add_product(cart, product, quantity):
    """Returns how many were added."""
    line = CartDetail.objects.filter(cart=cart, product=product).first()
    before = line.quantity if line else 0
    return max(0, set_quantity(cart, product, quantity + before) - before)


def refresh_lines(cart):
    """Lines at today's prices, without products that are no longer sold.

    `cart.changed` is set when a line had to be removed or reduced.
    """
    lines, cart.changed = [], False
    for line in cart.cart_detail.select_related('product').order_by('id'):
        if line.product is None or not line.product.is_active or line.product.sold_out:
            line.delete()
            cart.changed = True
            continue
        quantity = min(line.quantity, line.product.max_quantity)
        cart.changed = cart.changed or quantity != line.quantity
        total = round(line.product.price * quantity, 2)
        if (line.quantity, line.price, line.total) != (quantity, line.product.price, total):
            line.quantity = quantity
            line.price, line.total = line.product.price, total
            line.save()
        lines.append(line)
    return lines


def find_coupon(code):
    today = datetime.date.today()
    return Coupon.objects.filter(code__iexact=(code or '').strip(), quantity__gt=0,
                                 from_date__lte=today, to_date__gte=today).first()


def totals(lines, coupon=None):
    subtotal = round(sum(line.total for line in lines), 2)
    percent = min(max(coupon.value, 0), 100) if coupon else 0
    discount = round(subtotal * percent / 100, 2)
    fee = DeliveryFee.objects.order_by('id').last()
    delivery_fee = fee.fee if fee and lines else 0
    return {
        'subtotal': subtotal,
        'discount': discount,
        'delivery_fee': delivery_fee,
        'total': round(subtotal - discount + delivery_fee, 2),
    }


def close_cart(order):
    if order.cart_id:
        Cart.objects.filter(pk=order.cart_id).update(status='Completed')


@transaction.atomic
def place_order(user, details, payment_method='cod', coupon=None):
    """Turn the active cart into an order. Returns None if the cart is empty.

    Raises OutOfStock, changing nothing, if the products ran out since the buyer last saw the cart.
    """
    cart = Cart.objects.select_for_update().filter(user=user, status='Inprogress').order_by('-id').first()
    lines = refresh_lines(cart) if cart else []
    if cart and cart.changed:
        raise OutOfStock
    if not lines:
        return None
    # Taking the coupon this way means two buyers can't both use the last one.
    if coupon and not Coupon.objects.filter(pk=coupon.pk, quantity__gt=0).update(quantity=F('quantity') - 1):
        coupon = None
    amounts = totals(lines, coupon)
    order = Order.objects.create(
        user=user, cart=cart, coupon=coupon, payment_method=payment_method,
        stock_taken=True, language=get_language() or settings.LANGUAGE_CODE,
        status='Pending' if payment_method == 'card' else 'Recieved',
        discount=amounts['discount'], delivery_fee=amounts['delivery_fee'], **details)
    OredrDetail.objects.bulk_create([
        OredrDetail(order=order, product=line.product, quantity=line.quantity, price=line.price, total=line.total)
        for line in lines])
    # Always in the same order, so two orders can't each hold what the other waits for.
    for line in sorted(lines, key=lambda line: line.product_id):
        try:
            stock.move(line.product, stock.online_branch(), -line.quantity, 'order', order=order)
        except stock.NotEnough:
            raise OutOfStock
    # A card order keeps the cart open until the payment succeeds.
    if payment_method != 'card':
        close_cart(order)
    return order


@transaction.atomic
def release_stock(order):
    """Put a cancelled order's products back on sale. Safe to call twice."""
    if Order.objects.filter(pk=order.pk, stock_taken=True).update(stock_taken=False):
        if not stock.undo('order_undone', order=order):
            # Made before stock had a history.
            for line in order.order_detail.filter(product__isnull=False).select_related('product'):
                stock.move(line.product, stock.online_branch(), line.quantity, 'order_undone', order=order)
    order.stock_taken = False


@transaction.atomic
def retake_stock(order):
    """For an order that comes back after it was cancelled. It is already promised, so stock stops at 0."""
    if Order.objects.filter(pk=order.pk, stock_taken=False).update(stock_taken=True):
        for line in order.order_detail.filter(product__isnull=False).select_related('product').order_by('product'):
            stock.move(line.product, stock.online_branch(), -line.quantity, 'order', at_most=True, order=order)
    order.stock_taken = True


@transaction.atomic
def cancel_order(order, status):
    """Cancel an unpaid order that is still in `status`; its coupon and products become available again."""
    if not Order.objects.filter(pk=order.pk, status=status, is_paid=False).update(status='Cancelled'):
        return False
    if order.coupon_id:
        Coupon.objects.filter(pk=order.coupon_id).update(quantity=F('quantity') + 1)
    release_stock(order)
    order.status = 'Cancelled'
    return True


def cancel_expired(session):
    """Stripe closed a payment page that nobody paid on."""
    order = Order.objects.filter(pk=(session['metadata'] or {}).get('order_id'), payment_method='card').first()
    if order:
        cancel_order(order, 'Pending')


def create_payment_session(order, success_url, cancel_url, product_name):
    return stripe.checkout.Session.create(
        api_key=settings.STRIPE_SECRET_KEY,
        mode='payment',
        payment_method_types=['card'],
        line_items=[{
            'quantity': 1,
            'price_data': {
                'currency': settings.CURRENCY_CODE,
                'unit_amount': round(order.total * 100),
                'product_data': {'name': product_name},
            },
        }],
        metadata={'order_id': order.pk},
        expires_at=int(time.time()) + PAYMENT_WINDOW,
        success_url=success_url,
        cancel_url=cancel_url,
    )


@transaction.atomic
def confirm_payment(session):
    """Mark the session's order as paid. Safe to call twice.

    Returns the order, or None if unpaid; `order.just_paid` tells the first call from repeats.
    """
    if session['payment_status'] != 'paid':
        return None
    order_id = (session['metadata'] or {}).get('order_id')
    order = Order.objects.select_for_update().filter(pk=order_id, payment_method='card').first()
    if order:
        order.just_paid = not order.is_paid
    if order and order.just_paid:
        retake_stock(order)
        order.is_paid = True
        order.status = 'Recieved'
        order.save()
        close_cart(order)
    return order
