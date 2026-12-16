from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from users.models import UserProfile

from .forms import ArticleForm
from .models import Article, ArticleAuthor, ArticleStatusHistory, Category, Keyword
from reviews.models import ReviewAssignment


def is_author(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    profile = getattr(user, 'profile', None)
    return bool(profile and profile.role in {
        UserProfile.Role.AUTHOR,
        UserProfile.Role.EDITOR,
    })


def is_editor(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    profile = getattr(user, 'profile', None)
    return bool(profile and profile.role == UserProfile.Role.EDITOR)


def is_article_author(user, article):
    if not user.is_authenticated:
        return False
    return ArticleAuthor.objects.filter(article=article, user=user).exists()


def article_list(request):
    articles = (
        Article.objects.filter(status=Article.Status.PUBLISHED)
        .select_related('category')
        .prefetch_related('keywords')
    )
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()

    if query:
        articles = articles.filter(
            Q(title__icontains=query)
            | Q(abstract__icontains=query)
            | Q(keywords__name__icontains=query)
        ).distinct()
    if category:
        articles = articles.filter(category_id=category)

    return render(
        request,
        'articles/list.html',
        {
            'articles': articles,
            'query': query,
            'category': category,
            'categories': Category.objects.all(),
        },
    )


@login_required
def my_articles(request):
    articles = Article.objects.filter(article_authors__user=request.user).distinct()
    return render(request, 'articles/my_articles.html', {'articles': articles})


def article_detail(request, pk):
    article = get_object_or_404(
        Article.objects.select_related('category').prefetch_related('keywords'),
        pk=pk,
    )
    can_view = (
        article.status == Article.Status.PUBLISHED
        or is_article_author(request.user, article)
        or is_editor(request.user)
    )
    if not can_view:
        raise Http404

    return render(request, 'articles/detail.html', {'article': article})


@login_required
def article_create(request):
    if not is_author(request.user):
        messages.error(request, 'Создавать статьи могут авторы.')
        return redirect('articles:list')

    if request.method == 'POST':
        form = ArticleForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                article = form.save()
                ArticleAuthor.objects.create(
                    article=article,
                    user=request.user,
                    is_main=True,
                )
                ArticleStatusHistory.objects.create(
                    article=article,
                    status=article.status,
                    changed_by=request.user,
                    comment='Статья создана',
                )
            messages.success(request, 'Статья сохранена как черновик.')
            return redirect('articles:detail', pk=article.pk)
    else:
        form = ArticleForm()

    return render(
        request,
        'articles/form.html',
        {
            'form': form,
            'is_edit': False,
            'available_keywords': Keyword.objects.all()[:30],
        },
    )


@login_required
def article_edit(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if not is_editor(request.user) and not is_article_author(request.user, article):
        raise Http404
    if not is_editor(request.user) and article.status != Article.Status.DRAFT:
        messages.error(request, 'Редактировать можно только черновик.')
        return redirect('articles:detail', pk=article.pk)

    if request.method == 'POST':
        form = ArticleForm(request.POST, request.FILES, instance=article)
        if form.is_valid():
            form.save()
            messages.success(request, 'Изменения сохранены.')
            return redirect('articles:detail', pk=article.pk)
    else:
        form = ArticleForm(instance=article)

    return render(
        request,
        'articles/form.html',
        {
            'form': form,
            'is_edit': True,
            'available_keywords': Keyword.objects.all()[:30],
        },
    )


@login_required
@require_POST
def article_delete(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if not is_editor(request.user) and not is_article_author(request.user, article):
        raise Http404
    if not is_editor(request.user) and article.status != Article.Status.DRAFT:
        messages.error(request, 'Удалить можно только черновик.')
        return redirect('articles:detail', pk=article.pk)

    article.delete()
    messages.success(request, 'Черновик удалён.')
    return redirect('articles:mine')


@login_required
@require_POST
def article_submit(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if not is_article_author(request.user, article):
        raise Http404
    if article.status != Article.Status.DRAFT:
        messages.error(request, 'Отправить можно только черновик.')
        return redirect('articles:detail', pk=article.pk)

    with transaction.atomic():
        article.status = Article.Status.SUBMITTED
        article.save(update_fields=['status', 'updated_at'])
        ArticleStatusHistory.objects.create(
            article=article,
            status=Article.Status.SUBMITTED,
            changed_by=request.user,
            comment='Статья отправлена на рассмотрение',
        )

    messages.success(request, 'Статья отправлена на рассмотрение.')
    return redirect('articles:detail', pk=article.pk)


@login_required
@require_POST
def article_decision(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if not is_editor(request.user):
        raise Http404

    status_value = request.POST.get('status')
    allowed_statuses = {
        Article.Status.ACCEPTED,
        Article.Status.REVISION_REQUIRED,
        Article.Status.REJECTED,
        Article.Status.PUBLISHED,
    }
    if status_value not in allowed_statuses:
        messages.error(request, 'Недопустимый статус статьи.')
        return redirect('articles:detail', pk=article.pk)

    with transaction.atomic():
        article.status = status_value
        article.save(update_fields=['status', 'updated_at'])
        ArticleStatusHistory.objects.create(
            article=article,
            status=status_value,
            changed_by=request.user,
            comment=request.POST.get('comment', '').strip(),
        )

    messages.success(request, f'Статус изменён: {article.get_status_display()}.')
    return redirect('articles:detail', pk=article.pk)


@login_required
def editor_dashboard(request):
    if not is_editor(request.user):
        raise Http404

    status_filter = request.GET.get('status', '').strip()
    articles = Article.objects.select_related(
        'category'
    ).prefetch_related(
        'review_assignments',
        'review_assignments__reviewer',
        'reviews',
    ).order_by('-updated_at')

    if status_filter and status_filter in dict(Article.Status.choices):
        articles = articles.filter(status=status_filter)

    reviewers = User.objects.filter(
        profile__role=UserProfile.Role.REVIEWER
    ).distinct()

    return render(
        request,
        'articles/editor_dashboard.html',
        {
            'articles': articles,
            'status_filter': status_filter,
            'statuses': Article.Status.choices,
            'reviewers': reviewers,
        },
    )


@login_required
@require_POST
def assign_reviewer(request, pk):
    if not is_editor(request.user):
        raise Http404

    article = get_object_or_404(Article, pk=pk)
    reviewer = get_object_or_404(
        User,
        pk=request.POST.get('reviewer'),
        profile__role=UserProfile.Role.REVIEWER,
    )

    _, created = ReviewAssignment.objects.get_or_create(
        article=article,
        reviewer=reviewer,
        defaults={'assigned_by': request.user},
    )
    if created:
        if article.status == Article.Status.SUBMITTED:
            article.status = Article.Status.ASSIGNED
            article.save(update_fields=['status', 'updated_at'])
            ArticleStatusHistory.objects.create(
                article=article,
                status=Article.Status.ASSIGNED,
                changed_by=request.user,
                comment=f'Назначен рецензент: {reviewer.username}',
            )
        messages.success(request, f'Рецензент {reviewer.username} назначен.')
    else:
        messages.info(request, 'Этот рецензент уже назначен статье.')

    return redirect('articles:editor_dashboard')