import datetime
import hashlib
import hmac
import json
import time
from unittest import mock

import stripe
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings

from inventory import services as stock
from product.tests import make_product
from settings.models import DeliveryFee

from . import services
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


class StockTests(ShoppingTestCase):
    def setUp(self):
        super().setUp()
        self.set_stock(3)

    def set_stock(self, number):
        stock.count(self.product, stock.online_branch(), number)

    def stock(self):
        self.product.refresh_from_db()
        return self.product.stock

    def test_cart_never_holds_more_than_the_stock(self):
        self.add(2)
        self.add(2)
        self.assertEqual(CartDetail.objects.get().quantity, 3)
        self.set_stock(1)
        response = self.client.get('/orders/checkout')
        self.assertRedirects(response, '/orders/cart')
        self.assertEqual(CartDetail.objects.get().quantity, 1)
        self.set_stock(0)
        self.client.get('/orders/cart')
        self.assertFalse(CartDetail.objects.exists())
        self.add()
        self.assertFalse(CartDetail.objects.exists())

    def test_losing_the_last_piece_during_checkout_makes_no_order(self):
        self.add(3)
        self.client.post('/orders/cart/coupon', {'code': 'TEN'})
        lines = services.refresh_lines(services.get_active_cart(self.user))
        self.set_stock(2)
        # The other buyer's order lands after this cart was read.
        with mock.patch('orders.services.refresh_lines', return_value=lines), self.assertRaises(services.OutOfStock):
            cart = Cart.objects.get()
            cart.changed = False
            with mock.patch('orders.services.Cart.objects') as carts:
                carts.select_for_update().filter().order_by().first.return_value = cart
                services.place_order(self.user, DETAILS, coupon=self.coupon)
        self.assertEqual((Order.objects.count(), self.stock(), Coupon.objects.get().quantity), (0, 2, 1))

    def test_buyer_can_cancel_until_it_is_processed(self):
        self.add(2)
        self.client.post('/orders/checkout', DETAILS)
        order = Order.objects.get()
        self.assertEqual(self.stock(), 1)
        url = f'/orders/cancel/{order.code}'
        self.client.force_login(User.objects.create_user('other'))
        self.assertEqual(self.client.post(url).status_code, 404)
        self.client.force_login(self.user)
        Order.objects.update(status='Processed')
        self.client.post(url)
        self.assertEqual(self.stock(), 1)
        Order.objects.update(status='Recieved')
        for _ in range(2):
            self.client.post(url)
        order.refresh_from_db()
        self.assertEqual((order.status, self.stock()), ('Cancelled', 3))

    def test_admin_status_change_moves_stock_and_emails_the_buyer(self):
        User.objects.filter(pk=self.user.pk).update(email='buyer@example.com')
        self.add(2)
        self.client.post('/orders/checkout', DETAILS, HTTP_ACCEPT_LANGUAGE='ar')
        order = Order.objects.get()
        self.client.force_login(User.objects.create_superuser('boss'))
        form = {'code': order.code, 'user': self.user.pk, 'cart': order.cart_id, 'payment_method': 'cod',
                'discount': 0, 'delivery_fee': 40, 'order_time_0': '2026-01-01', 'order_time_1': '10:00',
                'order_detail-TOTAL_FORMS': 0, 'order_detail-INITIAL_FORMS': 0}
        for status, left in [('Cancelled', 3), ('Processed', 1), ('Processed', 1)]:
            response = self.client.post(f'/admin/orders/order/{order.pk}/change/', {**form, 'status': status})
            self.assertEqual((response.status_code, self.stock()), (302, left))
        self.assertEqual(len(mail.outbox), 3)  # placed, cancelled, processed; saving again sends nothing
        self.assertIn('استلمنا طلبك', mail.outbox[0].subject)


class OrderEmailTests(ShoppingTestCase):
    @override_settings(ORDERS_EMAIL='shop@example.com')
    def test_buyer_and_store_are_told(self):
        User.objects.filter(pk=self.user.pk).update(email='buyer@example.com')
        self.add(2)
        self.client.post('/orders/checkout', {**DETAILS, 'notes': 'Ring & wait'}, HTTP_ACCEPT_LANGUAGE='en')
        buyer, store = mail.outbox
        self.assertEqual((buyer.to, store.to), (['buyer@example.com'], ['shop@example.com']))
        self.assertIn('Total: $240 (', buyer.body)
        self.assertIn('Ring & wait', buyer.body)
        self.assertIn('http://testserver/orders/', buyer.body)
        self.assertIn('/admin/orders/order/', store.body)

    def test_mail_failure_does_not_lose_the_order(self):
        User.objects.filter(pk=self.user.pk).update(email='buyer@example.com')
        self.add()
        with mock.patch('orders.emails.send_mail', side_effect=OSError), self.assertLogs('orders.emails', 'ERROR'):
            response = self.client.post('/orders/checkout', DETAILS)
        self.assertRedirects(response, f'/orders/done/{Order.objects.get().code}')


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

    def test_expired_payment_page_frees_the_stock_and_a_late_payment_takes_it_again(self):
        stock.count(self.product, stock.online_branch(), 1)
        order, _ = self.start()
        session = {'payment_status': 'unpaid', 'metadata': {'order_id': str(order.pk)}}
        seen = []
        for _ in range(2):
            services.cancel_expired(session)
            self.product.refresh_from_db()
            seen.append(self.product.stock)
        self.come_back(order, 'paid')
        self.product.refresh_from_db()
        self.assertEqual((seen, self.product.stock, order.status), ([1, 1], 0, 'Recieved'))
