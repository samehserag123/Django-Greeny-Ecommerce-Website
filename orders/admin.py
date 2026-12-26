from django.contrib import admin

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


@admin.register(CartDetail)
class CartDetailAdmin(admin.ModelAdmin):
    raw_id_fields = ['cart', 'product']


@admin.register(OredrDetail)
class OrderDetailAdmin(admin.ModelAdmin):
    raw_id_fields = ['order', 'product']


admin.site.register(Cart)
admin.site.register(Coupon)
