from django.contrib import admin

from .models import Brand, Category, Product, ProductImages, ProductReview, ProductSpec


class ProductImagesInline(admin.TabularInline):
    model = ProductImages
    extra = 1


class ProductSpecInline(admin.TabularInline):
    model = ProductSpec
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    inlines = [ProductSpecInline, ProductImagesInline]
    list_display = ['name', 'name_ar', 'category', 'brand', 'price', 'old_price', 'stock', 'flag', 'is_active']
    list_editable = ['price', 'old_price', 'flag', 'is_active']
    list_filter = ['is_active', 'category', 'flag']
    search_fields = ['name', 'name_ar', 'sku', 'barcode']
    readonly_fields = ['stock']
    list_select_related = ['category', 'brand']
    autocomplete_fields = ['brand']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'name_ar', 'order']


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ['name', 'name_ar', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'name_ar']


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'rate', 'data']
    raw_id_fields = ['product', 'user']


@admin.register(ProductImages)
class ProductImagesAdmin(admin.ModelAdmin):
    raw_id_fields = ['Product']
