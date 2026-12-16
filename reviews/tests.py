from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from articles.models import Article, Category
from users.models import UserProfile

from .models import Review, ReviewAssignment


class ReviewerPagesTests(TestCase):
    def setUp(self):
        self.reviewer = User.objects.create_user(
            username='reviewer_page',
            password='StrongPass123!',
        )
        self.reviewer.profile.role = UserProfile.Role.REVIEWER
        self.reviewer.profile.save()
        self.editor = User.objects.create_user(
            username='editor_page',
            password='StrongPass123!',
        )
        self.editor.profile.role = UserProfile.Role.EDITOR
        self.editor.profile.save()
        self.category = Category.objects.create(name='Рецензирование')
        self.article = Article.objects.create(
            title='Статья для рецензии',
            abstract='Аннотация назначенной статьи',
            category=self.category,
            pdf_file='articles/review.pdf',
        )

    def test_reviewer_can_open_assigned_articles(self):
        ReviewAssignment.objects.create(
            article=self.article,
            reviewer=self.reviewer,
            assigned_by=self.editor,
        )
        self.client.login(
            username='reviewer_page',
            password='StrongPass123!',
        )

        response = self.client.get(reverse('reviews:assigned'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Статья для рецензии')

    def test_unassigned_reviewer_cannot_open_review_page(self):
        self.client.login(
            username='reviewer_page',
            password='StrongPass123!',
        )

        response = self.client.get(
            reverse('reviews:submit', args=[self.article.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_reviewer_can_submit_and_update_review(self):
        ReviewAssignment.objects.create(
            article=self.article,
            reviewer=self.reviewer,
            assigned_by=self.editor,
        )
        self.client.login(
            username='reviewer_page',
            password='StrongPass123!',
        )
        url = reverse('reviews:submit', args=[self.article.pk])

        created = self.client.post(
            url,
            {
                'text': 'Текст первой рецензии',
                'score': 8,
                'decision': 'accept',
            },
        )
        updated = self.client.post(
            url,
            {
                'text': 'Обновленный текст рецензии',
                'score': 9,
                'decision': 'revision',
            },
        )

        review = Review.objects.get(
            article=self.article,
            reviewer=self.reviewer,
        )
        self.assertEqual(created.status_code, 302)
        self.assertEqual(updated.status_code, 302)
        self.assertEqual(review.text, 'Обновленный текст рецензии')
        self.assertEqual(review.score, 9)
