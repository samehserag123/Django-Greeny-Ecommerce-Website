from django.contrib import admin

from .models import Article, Page


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ['title', 'title_ar', 'published_at', 'is_published']
    list_editable = ['is_published']
    search_fields = ['title', 'title_ar']
    raw_id_fields = ['products']


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ['title', 'title_ar', 'slug', 'is_published']
    list_editable = ['is_published']
