"""Cart and order rules. Prices and totals are always worked out here, never taken from the browser."""
import datetime

import stripe
from django.conf import settings
from django.db import transaction
from django.db.models import F

from settings.models import DeliveryFee

from .models import Cart, CartDetail, Coupon, Order, OredrDetail

MAX_QUANTITY = 99


def get_active_cart(user):
    cart = Cart.objects.filter(user=user, status='Inprogress').order_by('-id').first()
    return cart or Cart.objects.create(user=user, status='Inprogress')


def set_quantity(cart, product, quantity):
    quantity = max(1, min(quantity, MAX_QUANTITY))
    CartDetail.objects.update_or_create(cart=cart, product=product, defaults={
        'quantity': quantity,
        'price': product.price,
        'total': round(product.price * quantity, 2),
    })


def add_product(cart, product, quantity):
    line = CartDetail.objects.filter(cart=cart, product=product).first()
    set_quantity(cart, product, quantity + (line.quantity if line else 0))


def refresh_lines(cart):
    """Lines at today's prices, without products that are no longer sold."""
    lines = []
    for line in cart.cart_detail.select_related('product').order_by('id'):
        if line.product is None or not line.product.is_active:
            line.delete()
            continue
        total = round(line.product.price * line.quantity, 2)
        if (line.price, line.total) != (line.product.price, total):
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
    """Turn the active cart into an order. Returns None if the cart is empty."""
    cart = Cart.objects.select_for_update().filter(user=user, status='Inprogress').order_by('-id').first()
    lines = refresh_lines(cart) if cart else []
    if not lines:
        return None
    # Taking the coupon this way means two buyers can't both use the last one.
    if coupon and not Coupon.objects.filter(pk=coupon.pk, quantity__gt=0).update(quantity=F('quantity') - 1):
        coupon = None
    amounts = totals(lines, coupon)
    order = Order.objects.create(
        user=user, cart=cart, coupon=coupon, payment_method=payment_method,
        status='Pending' if payment_method == 'card' else 'Recieved',
        discount=amounts['discount'], delivery_fee=amounts['delivery_fee'], **details)
    OredrDetail.objects.bulk_create([
        OredrDetail(order=order, product=line.product, quantity=line.quantity, price=line.price, total=line.total)
        for line in lines])
    # A card order keeps the cart open until the payment succeeds.
    if payment_method != 'card':
        close_cart(order)
    return order


def cancel_pending(order):
    """Give up on an unpaid card order and put its coupon back."""
    if Order.objects.filter(pk=order.pk, status='Pending').update(status='Cancelled') and order.coupon_id:
        Coupon.objects.filter(pk=order.coupon_id).update(quantity=F('quantity') + 1)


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
        success_url=success_url,
        cancel_url=cancel_url,
    )


@transaction.atomic
def confirm_payment(session):
    """Mark the session's order as paid. Safe to call twice; returns the order, or None if unpaid."""
    if session['payment_status'] != 'paid':
        return None
    order_id = (session['metadata'] or {}).get('order_id')
    order = Order.objects.select_for_update().filter(pk=order_id, payment_method='card').first()
    if order and not order.is_paid:
        order.is_paid = True
        order.status = 'Recieved'
        order.save()
        close_cart(order)
    return order
