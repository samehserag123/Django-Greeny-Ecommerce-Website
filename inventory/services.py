"""The only place that changes stock, for the shop and the website alike.

StockLevel holds the balances. Product.stock is a copy of the online branch's balance, kept here so that
the website's pages stay simple; it is None for a product whose stock is not counted.
"""
from django.db import transaction
from django.db.models import OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from product.models import Product

from .models import Branch, StockLevel, StockMovement


class NotEnough(Exception):
    def __init__(self, product, available):
        super().__init__(f'{product}: {available} left')
        self.product, self.available = product, available


def online_branch():
    return Branch.objects.filter(is_online=True).first() or Branch.objects.create(
        name='Main branch', name_ar='الفرع الرئيسي')


def follow_online_branch():
    """Refresh every Product.stock after another branch became the online one."""
    level = StockLevel.objects.filter(product=OuterRef('pk'), branch__is_online=True).values('quantity')
    Product.objects.filter(stock__isnull=False).update(stock=Coalesce(Subquery(level), Value(0)))


@transaction.atomic
def move(product, branch, change, kind, start=False, at_most=False, **details):
    """Add `change` (negative to take away) to a balance and write it in the history.

    A product that is not counted stays that way unless `start` is set. Raises NotEnough rather than go
    below zero, or with `at_most` takes only what is there.
    """
    # Locking the product row makes sales, website orders and counts of it wait for each other.
    locked = Product.objects.select_for_update().get(pk=product.pk)
    if locked.stock is None and not start:
        return None
    level, _created = StockLevel.objects.get_or_create(branch=branch, product=locked)
    if level.quantity + change < 0:
        if not at_most:
            raise NotEnough(product, level.quantity)
        change = -level.quantity
    level.quantity += change
    level.save()
    if branch.is_online:
        Product.objects.filter(pk=locked.pk).update(stock=level.quantity)
    elif locked.stock is None:
        Product.objects.filter(pk=locked.pk).update(stock=0)
    if not change and kind != 'count':
        return None
    return StockMovement.objects.create(
        product=locked, branch=branch, kind=kind, change=change, balance=level.quantity, **details)


@transaction.atomic
def count(product, branch, quantity, kind='count', **details):
    """Set a balance to what was really found on the shelf."""
    Product.objects.select_for_update().get(pk=product.pk)
    level = StockLevel.objects.filter(branch=branch, product=product).first()
    return move(product, branch, quantity - (level.quantity if level else 0), kind, start=True, **details)


@transaction.atomic
def transfer(product, source, target, quantity, **details):
    move(product, source, -quantity, 'transfer', **details)
    move(product, target, quantity, 'transfer', **details)


@transaction.atomic
def undo(kind, user=None, **reference):
    """Give back whatever an order or a sale took, to the branch it came from. Returns False if it took nothing."""
    taken = (StockMovement.objects.filter(**reference).order_by('product')
             .values('product', 'branch').annotate(total=Sum('change')))
    products, branches = Product.objects.in_bulk([t['product'] for t in taken]), Branch.objects.in_bulk()
    for row in taken:
        if row['total']:
            move(products[row['product']], branches[row['branch']], -row['total'], kind, user=user, **reference)
    return bool(taken)
