from django.contrib import admin

from .models import Review, ReviewAssignment


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('article', 'reviewer', 'score', 'decision', 'created_at')
    list_filter = ('decision',)
    search_fields = ('article__title', 'reviewer__username', 'text')


@admin.register(ReviewAssignment)
class ReviewAssignmentAdmin(admin.ModelAdmin):
    list_display = ('article', 'reviewer', 'assigned_by', 'assigned_at')
    search_fields = ('article__title', 'reviewer__username')
