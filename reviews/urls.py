from django.urls import path

from . import views

app_name = 'reviews'

urlpatterns = [
    path('assigned/', views.assigned_articles, name='assigned'),
    path('articles/<int:article_pk>/review/', views.submit_review, name='submit'),
]
