from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response

from articles.models import Article, ArticleAuthor, ArticleStatusHistory, Category
from reviews.models import Review, ReviewAssignment
from users.models import UserProfile

from .serializers import (
    ArticleSerializer,
    ReviewAssignmentSerializer,
    ReviewSerializer,
    CategorySerializer
)


def has_role(user, *roles):
    if user.is_authenticated and user.is_superuser:
        return True
    profile = getattr(user, 'profile', None)
    return bool(profile and profile.role in roles)


def is_article_author(user, article):
    return ArticleAuthor.objects.filter(article=article, user=user).exists()


class ArticleViewSet(viewsets.ModelViewSet):
    serializer_class = ArticleSerializer

    def get_queryset(self):
        queryset = Article.objects.select_related('category').prefetch_related(
            'keywords',
            'article_authors',
        )
        if not self.request.user.is_authenticated:
            return queryset.filter(status=Article.Status.PUBLISHED)
        if has_role(self.request.user, UserProfile.Role.EDITOR):
            return queryset
        if has_role(self.request.user, UserProfile.Role.REVIEWER):
            assigned_ids = ReviewAssignment.objects.filter(
                reviewer=self.request.user
            ).values('article_id')
            return queryset.filter(
                status=Article.Status.PUBLISHED
            ) | queryset.filter(article_authors__user=self.request.user) | queryset.filter(
                id__in=assigned_ids
            )
        category = self.request.query_params.get('category', '').strip()
        query = self.request.query_params.get('q', '').strip()
        if category:
            queryset = queryset.filter(category_id=category)
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(abstract__icontains=query)
                | Q(keywords__name__icontains=query)
            ).distinct()
        return queryset.filter(
            status=Article.Status.PUBLISHED
        ) | queryset.filter(article_authors__user=self.request.user)

    def perform_create(self, serializer):
        if not has_role(
            self.request.user,
            UserProfile.Role.AUTHOR,
            UserProfile.Role.EDITOR,
        ):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Только автор или редактор может создавать статьи.')

        with transaction.atomic():
            article = serializer.save()
            ArticleAuthor.objects.create(
                article=article,
                user=self.request.user,
                is_main=True,
            )
            ArticleStatusHistory.objects.create(
                article=article,
                status=article.status,
                changed_by=self.request.user,
                comment='Статья создана через API',
            )

    def create(self, request, *args, **kwargs):
        if not has_role(
            request.user,
            UserProfile.Role.AUTHOR,
            UserProfile.Role.EDITOR,
        ):
            return Response(
                {'detail': 'Только автор или редактор может создавать статьи.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        article = self.get_object()
        if not has_role(request.user, UserProfile.Role.EDITOR) and not is_article_author(request.user, article):
            return Response(
                {'detail': 'Редактировать чужую статью нельзя.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not has_role(request.user, UserProfile.Role.EDITOR) and article.status != Article.Status.DRAFT:
            return Response(
                {'detail': 'Редактировать можно только черновик.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        article = self.get_object()
        if not has_role(request.user, UserProfile.Role.EDITOR) and not is_article_author(request.user, article):
            return Response(
                {'detail': 'Удалять чужую статью нельзя.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not has_role(request.user, UserProfile.Role.EDITOR) and article.status != Article.Status.DRAFT:
            return Response(
                {'detail': 'Удалять можно только черновик.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        article = self.get_object()
        if not is_article_author(request.user, article):
            return Response(
                {'detail': 'Отправить можно только свою статью.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if article.status != Article.Status.DRAFT:
            return Response(
                {'detail': 'Отправить можно только черновик.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        article.status = Article.Status.SUBMITTED
        article.save(update_fields=['status', 'updated_at'])
        ArticleStatusHistory.objects.create(
            article=article,
            status=article.status,
            changed_by=request.user,
            comment='Статья отправлена через API',
        )
        return Response(ArticleSerializer(article).data)

    @action(detail=True, methods=['post'])
    def decision(self, request, pk=None):
        if not has_role(request.user, UserProfile.Role.EDITOR):
            return Response(
                {'detail': 'Решение может принимать только редактор.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        article = self.get_object()
        requested_status = request.data.get('status')
        allowed = {
            Article.Status.ACCEPTED,
            Article.Status.REVISION_REQUIRED,
            Article.Status.REJECTED,
            Article.Status.PUBLISHED,
        }
        if requested_status not in allowed:
            return Response(
                {'detail': 'Допустимые статусы: accepted, revision_required, rejected, published.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            article.status = requested_status
            article.save(update_fields=['status', 'updated_at'])
            ArticleStatusHistory.objects.create(
                article=article,
                status=requested_status,
                changed_by=request.user,
                comment=request.data.get('comment', ''),
            )

        return Response(ArticleSerializer(article).data)


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        article_id = self.kwargs.get('article_pk')
        reviews = Review.objects.select_related(
            'article',
            'reviewer',
        ).filter(article_id=article_id)
        user = self.request.user
        if not user.is_authenticated:
            return reviews.none()
        if has_role(user, UserProfile.Role.EDITOR):
            return reviews
        if has_role(user, UserProfile.Role.REVIEWER):
            is_assigned = ReviewAssignment.objects.filter(
                article_id=article_id,
                reviewer=user,
            ).exists()
            return reviews if is_assigned else reviews.none()
        if is_article_author(user, Article.objects.filter(pk=article_id).first()):
            return reviews
        return reviews.none()

    def update(self, request, *args, **kwargs):
        review = self.get_object()
        if review.reviewer != request.user:
            return Response(
                {'detail': 'Изменять можно только свою рецензию.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        review = self.get_object()
        if review.reviewer != request.user:
            return Response(
                {'detail': 'Удалять можно только свою рецензию.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)

    def perform_create(self, serializer):
        article = get_object_or_404(Article, pk=self.kwargs['article_pk'])
        if not ReviewAssignment.objects.filter(
            article=article,
            reviewer=self.request.user,
        ).exists():
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Рецензенту не назначена эта статья.')
        serializer.save(article=article, reviewer=self.request.user)


class ReviewAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewAssignmentSerializer
    def get_queryset(self):
        assignments = ReviewAssignment.objects.select_related(
            'article',
            'reviewer',
            'assigned_by',
        )
        user = self.request.user
        if not user.is_authenticated:
            return assignments.none()
        if has_role(user, UserProfile.Role.EDITOR):
            return assignments
        if has_role(user, UserProfile.Role.REVIEWER):
            return assignments.filter(reviewer=user)
        return assignments.none()

    def update(self, request, *args, **kwargs):
        if not has_role(request.user, UserProfile.Role.EDITOR):
            return Response(
                {'detail': 'Изменять назначения может только редактор.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if not has_role(request.user, UserProfile.Role.EDITOR):
            return Response(
                {'detail': 'Удалять назначения может только редактор.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)

    def perform_create(self, serializer):
        if not has_role(self.request.user, UserProfile.Role.EDITOR):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Назначать рецензентов может только редактор.')
        reviewer = serializer.validated_data['reviewer']
        if not has_role(reviewer, UserProfile.Role.REVIEWER):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Назначенный пользователь должен иметь роль рецензента.')
        serializer.save(assigned_by=self.request.user)

class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.order_by('name')
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]