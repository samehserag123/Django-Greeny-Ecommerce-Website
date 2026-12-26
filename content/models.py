from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from product.models import Product, unique_slug
from utils.i18n import localized

BODY_HELP = _('Leave an empty line between paragraphs. Start a line with "## " for a heading or "- " for a list item.')


class Text(models.Model):
    """What articles and pages have in common."""
    title = models.CharField(_('title'), max_length=120)
    title_ar = models.CharField(_('title (Arabic)'), max_length=120, blank=True)
    body = models.TextField(_('text'), help_text=BODY_HELP)
    body_ar = models.TextField(_('text (Arabic)'), blank=True, help_text=BODY_HELP)
    slug = models.SlugField(unique=True, blank=True)
    is_published = models.BooleanField(_('published'), default=False)

    class Meta:
        abstract = True

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title, 'text')
        super().save(*args, **kwargs)

    @property
    def display_title(self):
        return localized(self, 'title')

    @property
    def display_body(self):
        return localized(self, 'body')


class Article(Text):
    summary = models.CharField(_('summary'), max_length=200)
    summary_ar = models.CharField(_('summary (Arabic)'), max_length=200, blank=True)
    image = models.ImageField(_('image'), upload_to='articles')
    published_at = models.DateTimeField(_('publish date'), default=timezone.now)
    products = models.ManyToManyField(Product, verbose_name=_('products in this article'), blank=True)

    class Meta:
        ordering = ['-published_at', '-id']
        verbose_name = _('article')
        verbose_name_plural = _('articles')

    @classmethod
    def published(cls):
        """An article dated in the future appears by itself on its day."""
        return cls.objects.filter(is_published=True, published_at__lte=timezone.now())

    @property
    def display_summary(self):
        return localized(self, 'summary')

    def get_absolute_url(self):
        return reverse('content:article', args=[self.slug])


class Page(Text):
    """A plain page linked from the footer, such as the privacy policy."""
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        verbose_name = _('page')
        verbose_name_plural = _('pages')

    def get_absolute_url(self):
        return reverse('content:page', args=[self.slug])
