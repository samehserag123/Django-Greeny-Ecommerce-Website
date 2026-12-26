from django.db import models
from django.utils import timezone
from product.models import Product
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _
from utils.Generate_code import generate_code
# Create your models here.



CART_STATUS = (
    ('Inprogress' , 'Inprogress'),
    ('Completed' , 'Completed'),
   
    )

class Cart(models.Model):
    user = models.ForeignKey(User, related_name='cart_user', on_delete=models.SET_NULL,null=True, blank=True)    
    status = models.CharField(max_length=12 , choices=CART_STATUS)


    def __str__(self):
        return str(self.user)

    def get_total(self):
        total = 0
        cart_detail = self.cart_detail.all()
        for product in cart_detail:
            total += product.total
            total=round(total,2)
        return total    

class CartDetail(models.Model):
    cart = models.ForeignKey(Cart, related_name='cart_detail', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='cart_product', on_delete= models.SET_NULL, null=True,blank=True)
    quantity = models.IntegerField(default=1)
    price = models.FloatField(null=True,blank=True)
    total = models.FloatField(null=True,blank=True)



    def __str__(self):
        return str(self.cart)




ORDER_STATUS = (
    ('Pending', _('Awaiting payment')),
    # "Recieved" is misspelled in the stored data, so the value has to stay.
    ('Recieved', _('Received')),
    ('Processed', _('Processed')),
    ('Shipped', _('Shipped')),
    ('Delivered', _('Delivered')),
    ('Cancelled', _('Cancelled')),
)

ORDER_STEPS = ['Recieved', 'Processed', 'Shipped', 'Delivered']

PAYMENT_METHODS = (
    ('cod', _('Cash on delivery')),
    ('card', _('Card')),
)


class Order(models.Model):
    user = models.ForeignKey(User, related_name='order_user', on_delete=models.SET_NULL, null=True, blank=True)
    # The cart this order was made from; it is closed once the order is confirmed.
    cart = models.ForeignKey(Cart, related_name='orders', on_delete=models.SET_NULL, null=True, blank=True)
    code = models.CharField(max_length=10, default=generate_code)
    status = models.CharField(_('status'), max_length=12, choices=ORDER_STATUS)
    order_time = models.DateTimeField(default=timezone.now)
    delivery_time = models.DateTimeField(null=True, blank=True)

    full_name = models.CharField(_('full name'), max_length=120, blank=True)
    phone = models.CharField(_('phone'), max_length=20, blank=True)
    city = models.CharField(_('city'), max_length=60, blank=True)
    address = models.CharField(_('address'), max_length=250, blank=True)
    notes = models.CharField(_('notes'), max_length=250, blank=True)

    payment_method = models.CharField(_('payment method'), max_length=8, choices=PAYMENT_METHODS, default='cod')
    is_paid = models.BooleanField(_('paid'), default=False)
    coupon = models.ForeignKey('Coupon', on_delete=models.SET_NULL, null=True, blank=True)
    discount = models.FloatField(_('discount'), default=0)
    delivery_fee = models.FloatField(_('delivery fee'), default=0)
    # True while this order's quantities are taken out of the products' stock.
    stock_taken = models.BooleanField(default=False, editable=False)
    language = models.CharField(_('language'), max_length=8, default='ar', editable=False)

    class Meta:
        verbose_name = _('order')
        verbose_name_plural = _('orders')

    def __str__(self):
        return self.code

    @property
    def subtotal(self):
        return round(sum(line.line_total for line in self.order_detail.all()), 2)

    @property
    def total(self):
        return round(self.subtotal - self.discount + self.delivery_fee, 2)

    @property
    def can_cancel(self):
        return self.status == 'Recieved' and not self.is_paid

    @property
    def steps(self):
        """(label, reached) for the tracking bar; empty when the order is not on its way."""
        if self.status not in ORDER_STEPS:
            return []
        labels, current = dict(ORDER_STATUS), ORDER_STEPS.index(self.status)
        return [(labels[step], index <= current) for index, step in enumerate(ORDER_STEPS)]


class OredrDetail(models.Model):
    order = models.ForeignKey(Order, related_name='order_detail', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='order_product', on_delete= models.SET_NULL, null=True,blank=True)
    quantity = models.IntegerField()
    price = models.FloatField()
    total = models.FloatField(null=True,blank=True)




    def __str__(self):
        return str(self.order)

    @property
    def line_total(self):
        # Orders from before `total` existed only have price and quantity.
        return self.total if self.total is not None else round(self.price * self.quantity, 2)


class Coupon(models.Model):
    code = models.CharField(max_length=10)
    value = models.FloatField()
    from_date = models.DateField(default=timezone.now)
    to_date = models.DateField(default=timezone.now)
    quantity = models.IntegerField()
    image = models.ImageField(upload_to='coupon/')

    def __str__(self):
        return self.code
