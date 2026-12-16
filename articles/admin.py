from django.contrib import admin

from .models import (
    Article,
    ArticleAuthor,
    ArticleStatusHistory,
    Category,
    Keyword,
)


class ArticleAuthorInline(admin.TabularInline):
    model = ArticleAuthor
    extra = 1


class ArticleStatusHistoryInline(admin.TabularInline):
    model = ArticleStatusHistory
    extra = 0
    readonly_fields = ('changed_at',)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'status', 'created_at')
    list_filter = ('status', 'category')
    search_fields = ('title', 'abstract', 'keywords__name')
    filter_horizontal = ('keywords',)
    inlines = (ArticleAuthorInline, ArticleStatusHistoryInline)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ('name',)


@admin.register(Keyword)
class KeywordAdmin(admin.ModelAdmin):
    search_fields = ('name',)