from django.urls import path

from . import views

app_name = 'articles'

urlpatterns = [
    path('', views.article_list, name='list'),
    path('editor/', views.editor_dashboard, name='editor_dashboard'),
    path(
        'articles/<int:pk>/assign-reviewer/',
        views.assign_reviewer,
        name='assign_reviewer',
    ),
    path('articles/create/', views.article_create, name='create'),
    path('articles/mine/', views.my_articles, name='mine'),
    path('articles/<int:pk>/', views.article_detail, name='detail'),
    path('articles/<int:pk>/edit/', views.article_edit, name='edit'),
    path('articles/<int:pk>/delete/', views.article_delete, name='delete'),
    path('articles/<int:pk>/submit/', views.article_submit, name='submit'),
    path('articles/<int:pk>/decision/', views.article_decision, name='decision'),
]