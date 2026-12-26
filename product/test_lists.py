from django.contrib.auth.models import User
from django.test import TestCase

from .models import ProductSpec
from .tests import make_product

AJAX = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest', 'HTTP_ACCEPT_LANGUAGE': 'en'}


class WishlistTests(TestCase):
    def test_toggle_and_privacy(self):
        product = make_product()
        url = f'/wishlist/{product.pk}'
        self.assertEqual(self.client.post(url, **AJAX).status_code, 401)
        self.client.force_login(User.objects.create_user('buyer'))
        self.assertEqual(self.client.post(url, **AJAX).json()['count'], 1)
        self.assertContains(self.client.get('/wishlist/'), 'alt="Phone"')
        self.client.force_login(User.objects.create_user('other'))
        self.assertNotContains(self.client.get('/wishlist/'), 'alt="Phone"')
        self.client.post(url, **AJAX)
        self.assertEqual(self.client.post(url, **AJAX).json()['on'], False)


class CompareTests(TestCase):
    def test_lines_match_by_name_and_the_limit_ignores_hidden_products(self):
        products = [make_product(sku=n) for n in range(5)]
        ProductSpec.objects.create(product=products[1], name='Weight', value='170 g')
        for product in products:
            last = self.client.post(f'/compare/{product.pk}', **AJAX).json()
        self.assertEqual((last['ok'], last['count']), (False, 4))
        products[0].is_active = False
        products[0].save()
        self.assertTrue(self.client.post(f'/compare/{products[4].pk}', **AJAX).json()['ok'])
        response = self.client.get('/compare/', HTTP_ACCEPT_LANGUAGE='en')
        self.assertEqual([p.pk for p in response.context['products']], [p.pk for p in products[1:]])
        self.assertEqual(response.context['rows'], [('Weight', ['170 g', '', '', ''])])

    def test_next_cannot_leave_the_site(self):
        response = self.client.post(f'/compare/{make_product().pk}', {'next': 'https://evil.example'})
        self.assertRedirects(response, '/')


class SearchEngineTests(TestCase):
    def test_product_data_is_escaped_and_sold_out_is_shown(self):
        make_product(name='A</script><b>', stock=0)
        page = self.client.get('/products/ascriptb', HTTP_ACCEPT_LANGUAGE='en')
        self.assertContains(page, 'schema.org/OutOfStock')
        self.assertContains(page, 'A\\u003c/script\\u003e')
        self.assertNotContains(page, 'A</script>')
        self.assertNotContains(page, 'data-add')

    def test_sitemap_lists_only_visible_products(self):
        make_product()
        make_product(name='Secret', is_active=False)
        sitemap = self.client.get('/sitemap.xml')
        self.assertContains(sitemap, '/products/phone')
        self.assertNotContains(sitemap, 'secret')
        self.assertContains(self.client.get('/robots.txt'), 'http://testserver/sitemap.xml')
