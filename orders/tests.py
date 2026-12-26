import datetime
import hashlib
import hmac
import json
import time
from unittest import mock

import stripe
from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from product.tests import make_product
from settings.models import DeliveryFee

from .models import Cart, CartDetail, Coupon, Order

DETAILS = {'full_name': 'Mona', 'phone': '0100', 'city': 'Cairo', 'address': '1 Nile St', 'notes': ''}


class ShoppingTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('buyer')
        self.client.force_login(self.user)
        self.product = make_product(price=100)
        DeliveryFee.objects.create(fee=40)
        self.coupon = Coupon.objects.create(
            code='TEN', value=10, quantity=1, to_date=datetime.date.today() + datetime.timedelta(days=1))

    def add(self, quantity=1):
        return self.client.post('/orders/add-to-cart', {'productid': self.product.id, 'quantity': quantity})


class CartTests(ShoppingTestCase):
    def test_guest_is_sent_to_sign_in(self):
        self.client.logout()
        self.assertRedirects(self.add(), '/accounts/login/?next=/products/phone')

    def test_adding_twice_adds_up_and_price_changes_are_followed(self):
        self.add(2)
        self.add(1)
        self.product.price = 120
        self.product.save()
        response = self.client.get('/orders/cart')
        self.assertEqual((response.context['subtotal'], response.context['total']), (360, 400))

    def test_cannot_edit_another_users_cart(self):
        self.add()
        line = CartDetail.objects.get()
        self.client.force_login(User.objects.create_user('other'))
        self.assertEqual(self.client.post(f'/orders/cart/line/{line.id}', {'remove': 1}).status_code, 404)

    def test_expired_coupon_is_refused(self):
        self.add()
        Coupon.objects.update(to_date=datetime.date(2020, 1, 1))
        self.client.post('/orders/cart/coupon', {'code': 'TEN'})
        self.assertEqual(self.client.get('/orders/cart').context['discount'], 0)


class CheckoutTests(ShoppingTestCase):
    def test_cash_order(self):
        self.add(2)
        self.client.post('/orders/cart/coupon', {'code': 'ten'})
        response = self.client.post('/orders/checkout', {**DETAILS, 'payment_method': 'cod'})
        order = Order.objects.get()
        self.assertRedirects(response, f'/orders/done/{order.code}')
        self.assertEqual((order.subtotal, order.discount, order.total), (200, 20, 220))
        self.assertEqual((order.status, order.is_paid, order.city), ('Recieved', False, 'Cairo'))
        self.assertEqual(Cart.objects.get().status, 'Completed')
        self.assertEqual(Coupon.objects.get().quantity, 0)
        # Sending the form again must not make a second order.
        self.client.post('/orders/checkout', DETAILS)
        self.assertEqual(Order.objects.count(), 1)

    def test_address_is_required(self):
        self.add()
        self.assertEqual(self.client.post('/orders/checkout', {**DETAILS, 'address': ''}).status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_order_is_private(self):
        self.add()
        self.client.post('/orders/checkout', DETAILS)
        self.client.force_login(User.objects.create_user('other'))
        self.assertEqual(self.client.get(f'/orders/done/{Order.objects.get().code}').status_code, 404)
        self.assertEqual(self.client.get('/orders/api/buyer/orders').status_code, 403)


@override_settings(STRIPE_SECRET_KEY='sk_test_x', STRIPE_WEBHOOK_SECRET='whsec_x')
class CardPaymentTests(ShoppingTestCase):
    def start(self):
        self.add()
        self.client.post('/orders/cart/coupon', {'code': 'TEN'})
        with mock.patch('stripe.checkout.Session.create') as create:
            create.return_value.url = 'https://checkout.stripe.com/x'
            self.client.post('/orders/checkout', {**DETAILS, 'payment_method': 'card'})
        return Order.objects.get(), create

    def come_back(self, order, status):
        session = {'payment_status': status, 'metadata': {'order_id': str(order.pk)}}
        with mock.patch('stripe.checkout.Session.retrieve', return_value=session):
            self.client.get('/orders/payment/success?session_id=cs_x')
        order.refresh_from_db()

    def test_amount_is_set_by_the_server_and_order_waits_for_payment(self):
        order, create = self.start()
        self.assertEqual(create.call_args.kwargs['line_items'][0]['price_data']['unit_amount'], 13000)
        self.assertEqual((order.status, Cart.objects.get().status), ('Pending', 'Inprogress'))
        self.come_back(order, 'unpaid')
        self.assertFalse(order.is_paid)
        self.come_back(order, 'paid')
        self.assertEqual((order.is_paid, order.status, Cart.objects.get().status), (True, 'Recieved', 'Completed'))

    def test_cancelling_returns_the_coupon_once(self):
        order, _ = self.start()
        for _ in range(2):
            self.client.get(f'/orders/payment/cancel/{order.code}')
        order.refresh_from_db()
        self.assertEqual((order.status, Coupon.objects.get().quantity), ('Cancelled', 1))

    def test_stripe_error_keeps_the_cart(self):
        self.add()
        with mock.patch('stripe.checkout.Session.create', side_effect=stripe.error.APIConnectionError('down')):
            response = self.client.post('/orders/checkout', {**DETAILS, 'payment_method': 'card'})
        self.assertRedirects(response, '/orders/checkout')
        self.assertEqual(Order.objects.get().status, 'Cancelled')

    def test_webhook_needs_a_valid_signature(self):
        order, _ = self.start()
        body = json.dumps({'object': 'event', 'type': 'checkout.session.completed', 'data': {'object': {
            'object': 'checkout.session', 'payment_status': 'paid', 'metadata': {'order_id': str(order.pk)}}}})
        now = int(time.time())
        good = hmac.new(b'whsec_x', f'{now}.{body}'.encode(), hashlib.sha256).hexdigest()
        for signature, status, paid in [('bad', 400, False), (good, 200, True)]:
            response = self.client.post('/orders/payment/webhook', body, content_type='application/json',
                                        HTTP_STRIPE_SIGNATURE=f't={now},v1={signature}')
            order.refresh_from_db()
            self.assertEqual((response.status_code, order.is_paid), (status, paid))
