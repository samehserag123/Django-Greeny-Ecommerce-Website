import datetime

from django.test import TestCase
from django.utils import timezone

from product.templatetags.store import prose

from .models import Article, Page


def make_article(title, **kwargs):
    return Article.objects.create(**{'title': title, 'summary': 's', 'body': 'b', 'image': 'catalog/iphone-14-blue.webp',
                                     'is_published': True, **kwargs})


class ContentTests(TestCase):
    def test_drafts_and_future_articles_are_hidden(self):
        make_article('Ready', title_ar='جاهز')
        make_article('Draft', is_published=False)
        make_article('Later', published_at=timezone.now() + datetime.timedelta(days=1))
        page = self.client.get('/blog/', HTTP_ACCEPT_LANGUAGE='ar')
        self.assertEqual([a.title for a in page.context['page_obj']], ['Ready'])
        self.assertContains(page, 'جاهز')
        self.assertEqual([self.client.get(f'/blog/{s}/').status_code for s in ['ready', 'draft', 'later']],
                         [200, 404, 404])

    def test_only_published_pages_are_linked(self):
        Page.objects.create(title='Privacy', body='x', is_published=True)
        Page.objects.create(title='Terms', body='x')
        self.assertContains(self.client.get('/'), '/pages/privacy/')
        self.assertNotContains(self.client.get('/'), '/pages/terms/')
        self.assertEqual(self.client.get('/pages/terms/').status_code, 404)

    def test_text_format_escapes_html(self):
        self.assertEqual(prose('## Hi\nfirst\nsecond\n\n- a\n- <b>'),
                         '<h2>Hi</h2><p>first<br>second</p><ul><li>a</li><li>&lt;b&gt;</li></ul>')
