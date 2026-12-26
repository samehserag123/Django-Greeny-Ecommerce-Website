"""Order emails, in the language the order was made in."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import gettext as _, override

from settings.themes import store_details

logger = logging.getLogger(__name__)

STATUSES = ['Processed', 'Shipped', 'Delivered', 'Cancelled']


def deliver(subject, body, address):
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [address])
    except Exception:
        # The order is already saved: a mail server problem must not look like a failed order.
        logger.exception('Could not send an order email')


def order_placed(request, order):
    if order.user and order.user.email:
        with override(order.language):
            deliver(_('We received your order %(code)s') % {'code': order.code}, body(request, order, 'placed'),
                    order.user.email)
    if settings.ORDERS_EMAIL:
        with override(settings.ORDERS_EMAIL_LANGUAGE):
            deliver(_('New order %(code)s') % {'code': order.code}, body(request, order, 'store'),
                    settings.ORDERS_EMAIL)


def status_changed(request, order):
    if order.status in STATUSES and order.user and order.user.email:
        with override(order.language):
            deliver(_('Your order %(code)s: %(status)s') % {'code': order.code, 'status': order.get_status_display()},
                    body(request, order, 'status'), order.user.email)


def body(request, order, kind):
    path = reverse('admin:orders_order_change', args=[order.pk]) if kind == 'store' else reverse('orders:order_list')
    return render_to_string('orders/email/order.txt', {
        'order': order, 'kind': kind, 'company': store_details(request),
        'link': request.build_absolute_uri(path)})
