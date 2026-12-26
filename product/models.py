from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from taggit.managers import TaggableManager

from utils.i18n import localized

FLAG_TYPES = (
    ('New', _('New')),
    ('Feature', _('Featured')),
    ('Sale', _('Sale')),
)

MAX_QUANTITY = 99  # of one product in one order
LOW_STOCK = 5


def unique_slug(instance, text, fallback):
    """Slug for `text` that no other row of the same model uses."""
    base = slugify(text)[:40].strip('-') or fallback
    others = type(instance).objects.exclude(pk=instance.pk)
    slug, n = base, 2
    while others.filter(slug=slug).exists():
        slug, n = f'{base}-{n}', n + 1
    return slug


class Category(models.Model):
    name = models.CharField(_('name'), max_length=80)
    name_ar = models.CharField(_('name (Arabic)'), max_length=80, blank=True)
    image = models.ImageField(_('image'), upload_to='category', blank=True)
    order = models.PositiveSmallIntegerField(_('order'), default=0)
    slug = models.SlugField(blank=True, unique=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name = _('category')
        verbose_name_plural = _('categories')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name, 'category')
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return localized(self, 'name')

    def get_absolute_url(self):
        return f"{reverse('products:product_list')}?category={self.slug}"


class Product(models.Model):
    name = models.CharField(_('name'), max_length=120)
    name_ar = models.CharField(_('name (Arabic)'), max_length=120, blank=True)
    image = models.ImageField(_('image'), upload_to='products')
    price = models.FloatField(_('price'), validators=[MinValueValidator(0)])
    old_price = models.FloatField(_('price before discount'), null=True, blank=True)
    sku = models.IntegerField(_('sku'))
    barcode = models.CharField(_('barcode'), max_length=40, null=True, blank=True, unique=True)
    subtitle = models.CharField(_('subtitle'), max_length=300)
    subtitle_ar = models.CharField(_('subtitle (Arabic)'), max_length=300, blank=True)
    description = models.TextField(_('description'), max_length=20000)
    description_ar = models.TextField(_('description (Arabic)'), max_length=20000, blank=True)
    flag = models.CharField(_('flag'), choices=FLAG_TYPES, max_length=10)
    category = models.ForeignKey(Category, related_name='products', on_delete=models.SET_NULL,
                                 null=True, blank=True, verbose_name=_('category'))
    brand = models.ForeignKey('Brand', related_name='product_brand', on_delete=models.SET_NULL,
                              null=True, blank=True, verbose_name=_('brand'))
    # What the website can sell; None if this product is not counted. Written by inventory.services only.
    stock = models.PositiveIntegerField(_('stock'), null=True, blank=True, editable=False)
    is_active = models.BooleanField(_('shown in the store'), default=True, db_index=True)
    tags = TaggableManager(blank=True)
    slug = models.SlugField(null=True, blank=True)

    class Meta:
        verbose_name = _('product')
        verbose_name_plural = _('products')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Keep an existing slug: changing it would break links to the product.
        if not self.slug:
            self.slug = unique_slug(self, self.name, f'product-{self.sku}')
        self.barcode = self.barcode or None
        if not self._state.adding and kwargs.get('update_fields') is None and not kwargs.get('force_insert'):
            # Someone may have bought this product while it was open for editing: don't put the old stock back.
            kwargs['update_fields'] = [f.name for f in self._meta.concrete_fields if not f.primary_key and f.name != 'stock']
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('products:product_detail', args=[self.slug])

    @property
    def display_name(self):
        return localized(self, 'name')

    @property
    def display_subtitle(self):
        return localized(self, 'subtitle')

    @property
    def display_description(self):
        return localized(self, 'description')

    @property
    def discount_percent(self):
        if self.old_price and self.old_price > self.price:
            return round((1 - self.price / self.old_price) * 100)
        return 0

    @property
    def sold_out(self):
        return self.stock == 0

    @property
    def max_quantity(self):
        return MAX_QUANTITY if self.stock is None else min(self.stock, MAX_QUANTITY)

    @property
    def few_left(self):
        return self.stock if self.stock and self.stock <= LOW_STOCK else None

    def avg_rate(self):
        # .all() reuses prefetched reviews on listing pages.
        rates = [review.rate for review in self.product_review.all()]
        return round(sum(rates) / len(rates), 1) if rates else 0


class Brand(models.Model):
    name = models.CharField(_('name'), max_length=120)
    name_ar = models.CharField(_('name (Arabic)'), max_length=120, blank=True)
    image = models.ImageField(_('image'), upload_to='brand')
    is_active = models.BooleanField(_('shown in the store'), default=True)
    slug = models.SlugField(null=True, blank=True)

    class Meta:
        verbose_name = _('brand')
        verbose_name_plural = _('brands')

    def __str__(self):
        return str(self.name)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name, 'brand')
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('products:brand_detail', args=[self.slug])

    @property
    def display_name(self):
        return localized(self, 'name')


class ProductReview(models.Model):
    user = models.ForeignKey(User, related_name='review_author', on_delete=models.SET_NULL, null=True, blank=True)
    product = models.ForeignKey(Product, related_name='product_review', on_delete=models.CASCADE)
    rate = models.IntegerField(_('rate'), validators=[MinValueValidator(1), MaxValueValidator(5)])
    review = models.TextField(_('review'), max_length=400)
    data = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return str(self.user)


class ProductImages(models.Model):
    Product = models.ForeignKey(Product, related_name='product_images', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='productimages')

    def __str__(self):
        return str(self.Product)


class ProductSpec(models.Model):
    """One line of the specifications table. Products are compared by lines with the same name."""
    product = models.ForeignKey(Product, related_name='specs', on_delete=models.CASCADE)
    name = models.CharField(_('name'), max_length=60)
    name_ar = models.CharField(_('name (Arabic)'), max_length=60, blank=True)
    value = models.CharField(_('value'), max_length=120)
    value_ar = models.CharField(_('value (Arabic)'), max_length=120, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = _('specification')
        verbose_name_plural = _('specifications')

    def __str__(self):
        return self.name

    @property
    def display_name(self):
        return localized(self, 'name')

    @property
    def display_value(self):
        return localized(self, 'value')


class WishlistItem(models.Model):
    user = models.ForeignKey(User, related_name='wishlist', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='+', on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'product'], name='one_wish_per_product')]

    def __str__(self):
        return f'{self.user}: {self.product}'
