from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ArticleViewSet,
    CategoryViewSet,
    ReviewAssignmentViewSet,
    ReviewViewSet,
)

router = DefaultRouter()
router.register('articles', ArticleViewSet, basename='article')
router.register('categories', CategoryViewSet, basename='category')
router.register('assignments', ReviewAssignmentViewSet, basename='assignment')

urlpatterns = [
    path('', include(router.urls)),
    path(
        'articles/<int:article_pk>/reviews/',
        ReviewViewSet.as_view({'get': 'list', 'post': 'create'}),
        name='article-review-list',
    ),
    path(
        'articles/<int:article_pk>/reviews/<int:pk>/',
        ReviewViewSet.as_view({
            'get': 'retrieve',
            'put': 'update',
            'patch': 'partial_update',
            'delete': 'destroy',
        }),
        name='article-review-detail',
    ),
]