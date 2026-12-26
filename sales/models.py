import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from inventory.models import Branch
from product.models import Product
from utils.i18n import localized


def money_field(label, **kwargs):
    return models.DecimalField(label, max_digits=12, decimal_places=2, **kwargs)


class Shift(models.Model):
    """One cashier's time at the till, from counting the opening cash to counting the drawer at the end."""
    branch = models.ForeignKey(Branch, verbose_name=_('branch'), related_name='shifts', on_delete=models.PROTECT)
    cashier = models.ForeignKey(User, verbose_name=_('cashier'), related_name='shifts', on_delete=models.PROTECT)
    opened_at = models.DateTimeField(_('opened'), default=timezone.now)
    opening_cash = money_field(_('cash at the start'), default=0, validators=[MinValueValidator(0)])
    closed_at = models.DateTimeField(_('closed'), null=True, blank=True)
    expected_cash = money_field(_('expected cash'), null=True, blank=True)
    counted_cash = money_field(_('counted cash'), null=True, blank=True, validators=[MinValueValidator(0)])
    note = models.CharField(_('note'), max_length=200, blank=True)

    class Meta:
        ordering = ['-id']
        verbose_name = _('shift')
        verbose_name_plural = _('shifts')
        constraints = [models.UniqueConstraint(fields=['cashier'], condition=Q(closed_at__isnull=True), name='one_open_shift')]

    def __str__(self):
        return f'{self.cashier} {self.opened_at:%Y-%m-%d %H:%M}'

    def totals(self):
        return sale_totals(self.sales)

    @property
    def difference(self):
        return None if self.closed_at is None else self.counted_cash - self.expected_cash


class Sale(models.Model):
    METHODS = (('cash', _('Cash')), ('card', _('Card')))
    # Made by the till page, so sending the same sale twice cannot record it twice.
    key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    shift = models.ForeignKey(Shift, related_name='sales', on_delete=models.PROTECT)
    created_at = models.DateTimeField(_('date'), default=timezone.now, db_index=True)
    customer_name = models.CharField(_('customer'), max_length=120, blank=True)
    customer_phone = models.CharField(_('phone'), max_length=20, blank=True)
    subtotal = money_field(_('subtotal'))
    discount = money_field(_('discount'), default=0)
    total = money_field(_('total'))
    method = models.CharField(_('payment method'), max_length=8, choices=METHODS, default='cash')
    received = money_field(_('received'), default=0)
    voided_at = models.DateTimeField(_('cancelled'), null=True, blank=True)
    voided_by = models.ForeignKey(User, related_name='+', on_delete=models.PROTECT, null=True, blank=True)
    void_reason = models.CharField(_('reason'), max_length=200, blank=True)

    class Meta:
        ordering = ['-id']
        verbose_name = _('shop sale')
        verbose_name_plural = _('shop sales')
        permissions = [('use_till', 'Can sell at the till'),
                       ('manage_sales', 'Can see all sales, cancel a sale and give any discount')]

    def __str__(self):
        return self.number

    @property
    def number(self):
        return f'S{self.pk:06d}'

    @property
    def change(self):
        return max(self.received - self.total, Decimal(0))


class SaleLine(models.Model):
    sale = models.ForeignKey(Sale, related_name='lines', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='sale_lines', on_delete=models.SET_NULL, null=True)
    # Copied from the product, so an old invoice never changes.
    name = models.CharField(max_length=120)
    name_ar = models.CharField(max_length=120, blank=True)
    price = money_field(_('price'))
    quantity = models.PositiveIntegerField(_('quantity'))
    total = money_field(_('total'))
    serial = models.CharField(_('serial number or IMEI'), max_length=200, blank=True)

    @property
    def display_name(self):
        return localized(self, 'name')


def sale_totals(sales):
    """Totals of a set of sales, without the cancelled ones."""
    kept = sales.filter(voided_at__isnull=True)
    found = kept.aggregate(total=Sum('total'), discount=Sum('discount'),
                           cash=Sum('total', filter=Q(method='cash')), card=Sum('total', filter=Q(method='card')))
    return {'count': kept.count(), **{key: value or Decimal(0) for key, value in found.items()}}
