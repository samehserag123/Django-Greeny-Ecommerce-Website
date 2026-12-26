import stripe
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from product.models import Product
from utils.requests import is_ajax, safe_next

from . import emails, services
from .cart_context_processor import cart_summary
from .forms import CheckoutForm
from .models import CartDetail, Order


def read_quantity(request):
    try:
        return max(1, int(request.POST.get('quantity', 1)))
    except ValueError:
        return 1


@login_required
def order_list(request):
    orders = (Order.objects.filter(user=request.user).order_by('-order_time')
              .prefetch_related('order_detail__product'))
    return render(request, 'orders/order_list.html', {'orders': orders})


@require_POST
def add_to_cart(request):
    product_id = request.POST.get('productid', '')
    product = get_object_or_404(Product, pk=product_id if product_id.isdigit() else 0, is_active=True)
    if not request.user.is_authenticated:
        login_url = f"{reverse('login')}?next={product.get_absolute_url()}"
        return JsonResponse({'login': login_url}, status=401) if is_ajax(request) else redirect(login_url)

    wanted = read_quantity(request)
    added = services.add_product(services.get_active_cart(request.user), product, wanted)
    if added == wanted:
        message = _('Added to your cart.')
    elif product.sold_out:
        message = _('This product is sold out.')
    else:
        message = _('Only %(n)d available, and that is what your cart has now.') % {'n': product.max_quantity}
    if is_ajax(request):
        return JsonResponse({'message': message, 'count': cart_summary(request)['cart_count'], 'ok': added == wanted})
    (messages.success if added == wanted else messages.warning)(request, message)
    return redirect(safe_next(request, reverse('orders:cart')))


def current_lines(request):
    """The cart's lines, telling the buyer if any had to change."""
    cart = services.get_active_cart(request.user)
    lines = services.refresh_lines(cart)
    if cart.changed:
        messages.warning(request, _('Some products ran out, so we updated your cart. Please check it.'))
    return lines, cart.changed


def session_coupon(request):
    """The coupon applied earlier, dropped from the session once it stops being valid."""
    code = request.session.get('coupon')
    coupon = services.find_coupon(code) if code else None
    if code and coupon is None:
        del request.session['coupon']
    return coupon


@login_required
def cart(request):
    lines, _changed = current_lines(request)
    coupon = session_coupon(request)
    return render(request, 'orders/cart.html', {
        'lines': lines, 'coupon': coupon, **services.totals(lines, coupon)})


@require_POST
@login_required
def update_line(request, pk):
    line = get_object_or_404(CartDetail, pk=pk, cart__user=request.user, cart__status='Inprogress',
                             product__isnull=False)
    if 'remove' in request.POST:
        line.delete()
    else:
        services.set_quantity(line.cart, line.product, read_quantity(request))
    return redirect('orders:cart')


@require_POST
@login_required
def apply_coupon(request):
    if 'remove' in request.POST:
        request.session.pop('coupon', None)
        return redirect('orders:cart')
    coupon = services.find_coupon(request.POST.get('code'))
    if coupon:
        request.session['coupon'] = coupon.code
        messages.success(request, _('The discount code was applied.'))
    else:
        messages.error(request, _('This discount code is wrong or has expired.'))
    return redirect('orders:cart')


@login_required
def checkout(request):
    lines, changed = current_lines(request)
    if changed:
        return redirect('orders:cart')
    if not lines:
        messages.info(request, _('Your cart is empty.'))
        return redirect('orders:cart')
    coupon = session_coupon(request)

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            by_card = request.POST.get('payment_method') == 'card' and bool(settings.STRIPE_SECRET_KEY)
            try:
                order = services.place_order(request.user, form.cleaned_data, 'card' if by_card else 'cod', coupon)
            except services.OutOfStock:
                order = None  # The cart page explains what changed.
            if order is None:
                return redirect('orders:cart')
            if by_card:
                return start_card_payment(request, order)
            request.session.pop('coupon', None)
            emails.order_placed(request, order)
            return redirect('orders:order_success', code=order.code)
    else:
        address = request.user.user_address.last()
        number = request.user.user_phones.last()
        form = CheckoutForm(initial={
            'full_name': request.user.get_full_name(),
            'phone': number.number if number else '',
            'city': address.city if address else '',
            'address': address.one_line if address else '',
        })
    return render(request, 'orders/checkout.html', {
        'form': form, 'lines': lines, 'coupon': coupon,
        'card_enabled': bool(settings.STRIPE_SECRET_KEY),
        **services.totals(lines, coupon)})


def start_card_payment(request, order):
    success = request.build_absolute_uri(reverse('orders:payment_success'))
    cancel = request.build_absolute_uri(reverse('orders:payment_cancel', args=[order.code]))
    try:
        session = services.create_payment_session(
            order, success + '?session_id={CHECKOUT_SESSION_ID}', cancel,
            _('Order %(code)s') % {'code': order.code})
    except stripe.error.StripeError:
        services.cancel_order(order, 'Pending')
        messages.error(request, _('Card payment is not available right now. Try again or pay on delivery.'))
        return redirect('orders:checkout')
    return redirect(session.url)


@login_required
def payment_success(request):
    try:
        session = stripe.checkout.Session.retrieve(
            request.GET.get('session_id', ''), api_key=settings.STRIPE_SECRET_KEY)
        order = services.confirm_payment(session)
    except (stripe.error.StripeError, ValueError):
        order = None
    if order is None or order.user_id != request.user.id:
        messages.error(request, _('We could not confirm this payment.'))
        return redirect('orders:order_list')
    request.session.pop('coupon', None)
    if order.just_paid:
        emails.order_placed(request, order)
    return redirect('orders:order_success', code=order.code)


@require_POST
@login_required
def cancel(request, code):
    order = get_object_or_404(Order, code=code, user=request.user)
    if services.cancel_order(order, 'Recieved'):
        messages.success(request, _('Your order was cancelled.'))
        emails.status_changed(request, order)
    else:
        messages.error(request, _('This order can no longer be cancelled here. Please contact us.'))
    return redirect('orders:order_list')


@login_required
def payment_cancel(request, code):
    services.cancel_order(get_object_or_404(Order, code=code, user=request.user), 'Pending')
    messages.info(request, _('Payment was cancelled. Your cart is still here.'))
    return redirect('orders:cart')


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """Confirms paid orders even when the buyer closes the page before coming back."""
    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponse(status=404)
    try:
        event = stripe.Webhook.construct_event(
            request.body, request.headers.get('Stripe-Signature', ''), settings.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponse(status=400)
    if event['type'] == 'checkout.session.completed':
        order = services.confirm_payment(event['data']['object'])
        if order and order.just_paid:
            emails.order_placed(request, order)
    elif event['type'] == 'checkout.session.expired':
        services.cancel_expired(event['data']['object'])
    return HttpResponse(status=200)


@login_required
def order_success(request, code):
    order = get_object_or_404(Order, code=code, user=request.user)
    return render(request, 'orders/success.html', {'order': order})
