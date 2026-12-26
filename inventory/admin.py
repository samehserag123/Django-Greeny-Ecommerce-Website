from django.contrib import admin

from .models import Branch, StockMovement


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ['name', 'name_ar', 'phone', 'is_online', 'max_discount', 'is_active']


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    """Read only: a mistake is corrected with a new movement, so the history always adds up."""
    list_display = ['created_at', 'product', 'branch', 'kind', 'change', 'balance', 'user', 'note']
    list_filter = ['kind', 'branch']
    search_fields = ['product__name', 'product__name_ar', 'note']
    list_select_related = ['product', 'branch', 'user']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
