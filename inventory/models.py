from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from product.models import Product
from utils.i18n import localized


class Branch(models.Model):
    """A shop or a store room. The website sells from exactly one of them."""
    name = models.CharField(_('name'), max_length=80)
    name_ar = models.CharField(_('name (Arabic)'), max_length=80, blank=True)
    address = models.CharField(_('address'), max_length=200, blank=True)
    phone = models.CharField(_('phone'), max_length=20, blank=True)
    is_online = models.BooleanField(_('website orders come from here'), default=False)
    is_active = models.BooleanField(_('active'), default=True)
    max_discount = models.PositiveSmallIntegerField(
        _('largest cashier discount (%)'), default=10, validators=[MaxValueValidator(100)],
        help_text=_('Managers are not limited.'))

    class Meta:
        ordering = ['id']
        verbose_name = _('branch')
        verbose_name_plural = _('branches')
        constraints = [models.UniqueConstraint(fields=['is_online'], condition=Q(is_online=True), name='one_online_branch')]

    def __str__(self):
        return self.display_name

    def save(self, *args, **kwargs):
        from .services import follow_online_branch
        others = Branch.objects.exclude(pk=self.pk).filter(is_online=True)
        if self.is_online:
            others.update(is_online=False)
        elif not others.exists():
            self.is_online = True
        super().save(*args, **kwargs)
        follow_online_branch()

    @property
    def display_name(self):
        return localized(self, 'name')


class StockLevel(models.Model):
    """How many of a product a branch has now. Only changed by services.move()."""
    branch = models.ForeignKey(Branch, related_name='levels', on_delete=models.PROTECT)
    product = models.ForeignKey(Product, related_name='levels', on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['branch', 'product'], name='one_level_per_branch')]


class StockMovement(models.Model):
    """The history behind every StockLevel. Rows are added and never edited."""
    KINDS = (
        ('opening', _('Opening stock')),
        ('received', _('Received')),
        ('count', _('Stock count')),
        ('damaged', _('Damaged or lost')),
        ('transfer', _('Transfer between branches')),
        ('order', _('Website order')),
        ('order_undone', _('Website order cancelled')),
        ('sale', _('Shop sale')),
        ('sale_undone', _('Shop sale cancelled')),
    )
    branch = models.ForeignKey(Branch, related_name='movements', on_delete=models.PROTECT)
    product = models.ForeignKey(Product, related_name='movements', on_delete=models.CASCADE)
    kind = models.CharField(_('type'), max_length=12, choices=KINDS)
    change = models.IntegerField(_('change'))
    balance = models.PositiveIntegerField(_('balance after'))
    user = models.ForeignKey(User, related_name='+', on_delete=models.SET_NULL, null=True, blank=True)
    order = models.ForeignKey('orders.Order', related_name='stock_movements', on_delete=models.SET_NULL, null=True, blank=True)
    sale = models.ForeignKey('sales.Sale', related_name='stock_movements', on_delete=models.PROTECT, null=True, blank=True)
    note = models.CharField(_('note'), max_length=200, blank=True)
    created_at = models.DateTimeField(_('date'), auto_now_add=True)

    class Meta:
        ordering = ['-id']
        verbose_name = _('stock movement')
        verbose_name_plural = _('stock movements')
        permissions = [('manage_stock', 'Can receive, count and transfer stock')]
