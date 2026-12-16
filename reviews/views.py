from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from articles.models import Article
from users.models import UserProfile

from .forms import ReviewForm
from .models import Review, ReviewAssignment


def is_reviewer(user):
    if not user.is_authenticated:
        return False
    return bool(
        user.is_superuser
        or getattr(getattr(user, 'profile', None), 'role', None)
        == UserProfile.Role.REVIEWER
    )


@login_required
def assigned_articles(request):
    if not is_reviewer(request.user):
        raise Http404

    assignments = ReviewAssignment.objects.filter(
        reviewer=request.user
    ).select_related('article', 'article__category').order_by('-assigned_at')

    article_ids = assignments.values_list('article_id', flat=True)
    completed_ids = set(
        Review.objects.filter(
            article_id__in=article_ids,
            reviewer=request.user,
        ).values_list('article_id', flat=True)
    )

    return render(
        request,
        'reviews/assigned.html',
        {
            'assignments': assignments,
            'completed_ids': completed_ids,
        },
    )


@login_required
def submit_review(request, article_pk):
    if not is_reviewer(request.user):
        raise Http404

    article = get_object_or_404(Article, pk=article_pk)
    assignment = get_object_or_404(
        ReviewAssignment,
        article=article,
        reviewer=request.user,
    )
    existing_review = Review.objects.filter(
        article=article,
        reviewer=request.user,
    ).first()

    if request.method == 'POST':
        form = ReviewForm(
            request.POST,
            instance=existing_review,
        )
        if form.is_valid():
            review = form.save(commit=False)
            review.article = article
            review.reviewer = request.user
            review.save()
            if existing_review:
                messages.success(request, 'Рецензия обновлена.')
            else:
                messages.success(request, 'Рецензия сохранена.')
            return redirect('reviews:assigned')
    else:
        form = ReviewForm(instance=existing_review)

    return render(
        request,
        'reviews/submit.html',
        {
            'article': article,
            'assignment': assignment,
            'form': form,
            'existing_review': existing_review,
        },
    )
