from django.contrib.auth.models import User
from django.test import TestCase

from content.models import Page
from content.tests import make_article
from product.tests import make_product

from .models import Company
from .themes import THEMES

PAGES = ['/', '/products/', '/products/?q=none', '/products/phone', '/products/brands/', '/about/', '/contact/',
         '/faq/', '/blog/', '/blog/guide/', '/pages/privacy/', '/wishlist/', '/compare/', '/orders/', '/orders/cart', '/orders/checkout', '/accounts/profile/', '/accounts/dashboard']


class ThemeTests(TestCase):
    def theme(self, **kwargs):
        return self.client.get('/', **kwargs).context['theme']

    def test_every_page_works_in_both_themes_and_languages(self):
        product = make_product(flag='New')
        self.client.force_login(User.objects.create_user('boss', is_staff=True))
        self.client.post('/orders/add-to-cart', {'productid': product.id})
        self.client.post(f'/wishlist/{product.id}')
        self.client.post(f'/compare/{product.id}')
        make_article('Guide').products.add(product)
        Page.objects.create(title='Privacy', body='x', is_published=True)
        for theme, _ in THEMES:
            self.client.post('/theme/', {'theme': theme})
            for language in ['ar', 'en']:
                for path in PAGES:
                    with self.subTest(theme=theme, language=language, path=path):
                        response = self.client.get(path, HTTP_ACCEPT_LANGUAGE=language)
                        self.assertContains(response, f'<html lang="{language}"')
                        self.assertEqual('classic/classic.css' in response.content.decode(), theme == 'classic')

    def test_visitor_choice_wins_over_the_store_default(self):
        self.assertEqual(self.theme(), 'modern')
        company = Company.objects.create(name='Shop', about='x', theme='classic')
        self.assertEqual(self.theme(), 'classic')
        self.assertRedirects(self.client.post('/theme/', {'theme': 'modern', 'next': '/faq/'}), '/faq/')
        self.assertEqual(self.theme(), 'modern')
        company.allow_theme_switch = False
        company.save()
        response = self.client.get('/')
        self.assertEqual(response.context['theme'], 'classic')
        self.assertNotContains(response, 'theme-switch')

    def test_unknown_theme_and_outside_address_are_ignored(self):
        response = self.client.post('/theme/', {'theme': '../../etc', 'next': 'https://evil.example'})
        self.assertRedirects(response, '/')
        self.client.cookies['theme'] = '../../etc'
        self.assertEqual(self.theme(), 'modern')
