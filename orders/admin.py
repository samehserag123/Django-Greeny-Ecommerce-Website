from django.contrib import admin

from . import emails, services
from .models import Cart, CartDetail, Coupon, Order, OredrDetail


class OrderLines(admin.TabularInline):
    model = OredrDetail
    raw_id_fields = ['product']
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = [OrderLines]
    list_display = ['code', 'full_name', 'phone', 'city', 'status', 'payment_method', 'is_paid', 'order_time']
    list_editable = ['status']
    list_filter = ['status', 'payment_method', 'is_paid']
    search_fields = ['code', 'full_name', 'phone']
    raw_id_fields = ['user', 'cart']
    ordering = ['-order_time']

    def save_model(self, request, obj, form, change):
        before = Order.objects.filter(pk=obj.pk).values_list('status', flat=True).first()
        super().save_model(request, obj, form, change)
        if not change or before == obj.status:
            return
        if obj.status == 'Cancelled':
            services.release_stock(obj)
        elif before == 'Cancelled':
            services.retake_stock(obj)
        emails.status_changed(request, obj)


@admin.register(CartDetail)
class CartDetailAdmin(admin.ModelAdmin):
    raw_id_fields = ['cart', 'product']


@admin.register(OredrDetail)
class OrderDetailAdmin(admin.ModelAdmin):
    raw_id_fields = ['order', 'product']


admin.site.register(Cart)
admin.site.register(Coupon)
