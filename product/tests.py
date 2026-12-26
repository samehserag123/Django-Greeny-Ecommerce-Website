from django.contrib.auth.models import User
from django.test import TestCase

from .models import Brand, Category, Product


def make_product(**kwargs):
    defaults = {'name': 'Phone', 'name_ar': 'موبايل', 'image': 'catalog/iphone-14-blue.webp', 'price': 100,
                'sku': 1, 'subtitle': 'Good phone', 'description': 'Text', 'flag': 'New'}
    return Product.objects.create(**{**defaults, **kwargs})


class SlugTests(TestCase):
    def test_same_name_gets_different_slugs_and_rename_keeps_slug(self):
        first, second = make_product(), make_product()
        self.assertEqual([first.slug, second.slug], ['phone', 'phone-2'])
        first.name = 'Renamed'
        first.save()
        self.assertEqual(first.slug, 'phone')

    def test_arabic_only_name_still_has_a_slug(self):
        self.assertEqual(make_product(name='هاتف', sku=77).slug, 'product-77')


class StorePagesTests(TestCase):
    def setUp(self):
        self.brand = Brand.objects.create(name='Acme', name_ar='أكمي', image='brand/oppo.png')
        self.phones = Category.objects.create(name='Phones', name_ar='موبايلات')
        self.product = make_product(brand=self.brand, category=self.phones)
        self.sale = make_product(name='Watch', name_ar='ساعة', price=50, old_price=80)
        self.hidden = make_product(name='Hidden', name_ar='', is_active=False)

    def names(self, query=''):
        return {p.name for p in self.client.get(f'/products/{query}').context['page_obj']}

    def test_pages_follow_the_chosen_language(self):
        for path in ['/', '/products/', '/products/phone', '/products/brands/', '/products/brands/acme',
                     '/accounts/login/', '/accounts/signup/', '/accounts/password_reset/']:
            with self.subTest(path):
                arabic = self.client.get(path, HTTP_ACCEPT_LANGUAGE='ar')
                self.assertContains(arabic, '<html lang="ar" dir="rtl">')
                self.assertContains(self.client.get(path, HTTP_ACCEPT_LANGUAGE='en'), '<html lang="en" dir="ltr">')
        self.assertContains(self.client.get('/products/', HTTP_ACCEPT_LANGUAGE='ar'), 'alt="موبايل"')
        self.assertContains(self.client.get('/products/', HTTP_ACCEPT_LANGUAGE='en'), 'alt="Phone"')

    def test_filters(self):
        self.assertEqual(self.names(), {'Phone', 'Watch'})
        self.assertEqual(self.names('?q=ساعة'), {'Watch'})
        self.assertEqual(self.names('?q=acme'), {'Phone'})
        self.assertEqual(self.names('?category=phones'), {'Phone'})
        self.assertEqual(self.names('?sale=1'), {'Watch'})
        self.assertEqual(self.names('?min_value=60&max_value=100'), {'Phone'})
        self.assertEqual(self.names('?min_value=abc&page=zzz'), {'Phone', 'Watch'})

    def test_hidden_product_is_not_found(self):
        self.assertEqual(self.client.get('/products/hidden').status_code, 404)

    def test_review_needs_sign_in_and_a_valid_rating(self):
        url = '/products/phone/add-review'
        self.client.post(url, {'rate': 5, 'review': 'x'})
        self.client.force_login(User.objects.create_user('buyer'))
        self.client.post(url, {'rate': 9, 'review': 'x'})
        self.assertEqual(self.product.product_review.count(), 0)
        self.client.post(url, {'rate': 5, 'review': 'x'})
        self.assertEqual(self.product.product_review.count(), 1)

    def test_only_staff_can_change_products_through_the_api(self):
        url = '/products/api/list/cbv/phone'
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(User.objects.create_user('buyer'))
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.force_login(User.objects.create_user('boss', is_staff=True))
        self.assertEqual(self.client.delete(url).status_code, 204)
