from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from articles.models import (
    Article,
    ArticleAuthor,
    ArticleStatusHistory,
    Category,
)
from reviews.models import Review, ReviewAssignment
from users.models import UserProfile


class ArticleApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.author = User.objects.create_user(
            username='api_author',
            password='StrongPass123!',
        )
        self.author.profile.role = UserProfile.Role.AUTHOR
        self.author.profile.save()
        self.editor = User.objects.create_user(
            username='api_editor',
            password='StrongPass123!',
        )
        self.editor.profile.role = UserProfile.Role.EDITOR
        self.editor.profile.save()
        self.reviewer = User.objects.create_user(
            username='api_reviewer',
            password='StrongPass123!',
        )
        self.reviewer.profile.role = UserProfile.Role.REVIEWER
        self.reviewer.profile.save()
        self.category = Category.objects.create(name='API тестирование')
        self.article = Article.objects.create(
            title='API статья',
            abstract='Тестовая аннотация',
            category=self.category,
            pdf_file='articles/api-test.pdf',
        )
        ArticleAuthor.objects.create(
            article=self.article,
            user=self.author,
            is_main=True,
        )

    def test_guest_cannot_create_article(self):
        response = self.client.post(
            '/api/articles/',
            {
                'title': 'Запрещённая статья',
                'abstract': 'Аннотация',
                'category': self.category.pk,
                'keywords': [],
            },
            format='multipart',
        )

        self.assertIn(response.status_code, (401, 403))

    def test_reviewer_cannot_create_article(self):
        self.client.force_authenticate(self.reviewer)
        response = self.client.post(
            '/api/articles/',
            {
                'title': 'Запрещённая статья',
                'abstract': 'Аннотация',
                'category': self.category.pk,
                'keywords': [],
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, 403)

    def test_author_can_create_article_with_custom_keywords_via_api(self):
        self.client.force_authenticate(self.author)
        pdf = SimpleUploadedFile(
            'api_custom.pdf',
            b'%PDF-1.4\n%%EOF',
            content_type='application/pdf',
        )
        response = self.client.post(
            '/api/articles/',
            {
                'title': 'API статья со своими тегами',
                'abstract': 'Аннотация',
                'category': self.category.pk,
                'keywords': ['Нейросети', 'Собственный тег'],
                'pdf_file': pdf,
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            set(response.data['keywords']),
            {'Нейросети', 'Собственный тег'},
        )

    def test_editor_can_assign_reviewer(self):
        self.client.force_authenticate(self.editor)
        response = self.client.post(
            '/api/assignments/',
            {
                'article': self.article.pk,
                'reviewer': self.reviewer.pk,
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            ReviewAssignment.objects.filter(
                article=self.article,
                reviewer=self.reviewer,
            ).exists()
        )

    def test_assigned_reviewer_can_create_review(self):
        ReviewAssignment.objects.create(
            article=self.article,
            reviewer=self.reviewer,
            assigned_by=self.editor,
        )
        self.client.force_authenticate(self.reviewer)
        response = self.client.post(
            f'/api/articles/{self.article.pk}/reviews/',
            {
                'text': 'Проведена проверка',
                'score': 8,
                'decision': 'accept',
            },
        )

        self.assertEqual(response.status_code, 201)

    def test_unassigned_reviewer_cannot_create_review(self):
        self.client.force_authenticate(self.reviewer)
        response = self.client.post(
            f'/api/articles/{self.article.pk}/reviews/',
            {
                'text': 'Попытка без назначения',
                'score': 7,
                'decision': 'accept',
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Review.objects.filter(article=self.article).exists())

    def test_editor_can_reject_article_and_save_history(self):
        self.client.force_authenticate(self.editor)
        response = self.client.post(
            f'/api/articles/{self.article.pk}/decision/',
            {
                'status': 'rejected',
                'comment': 'Не соответствует требованиям',
            },
        )

        self.article.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.article.status, Article.Status.REJECTED)
        self.assertTrue(
            ArticleStatusHistory.objects.filter(
                article=self.article,
                status=Article.Status.REJECTED,
            ).exists()
        )

    def test_guest_sees_only_published_article(self):
        response = self.client.get('/api/articles/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

        self.article.status = Article.Status.PUBLISHED
        self.article.save(update_fields=['status'])
        response = self.client.get('/api/articles/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]['id'], self.article.pk)

    def test_review_score_must_be_from_one_to_ten(self):
        ReviewAssignment.objects.create(
            article=self.article,
            reviewer=self.reviewer,
            assigned_by=self.editor,
        )
        self.client.force_authenticate(self.reviewer)
        response = self.client.post(
            f'/api/articles/{self.article.pk}/reviews/',
            {
                'text': 'Некорректная оценка',
                'score': 11,
                'decision': 'accept',
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_reviewer_cannot_change_other_reviewer_review(self):
        ReviewAssignment.objects.create(
            article=self.article,
            reviewer=self.reviewer,
            assigned_by=self.editor,
        )
        review = Review.objects.create(
            article=self.article,
            reviewer=self.reviewer,
            text='Рецензия',
            score=7,
            decision='accept',
        )
        other_reviewer = User.objects.create_user(
            username='other_reviewer',
            password='StrongPass123!',
        )
        other_reviewer.profile.role = UserProfile.Role.REVIEWER
        other_reviewer.profile.save()
        ReviewAssignment.objects.create(
            article=self.article,
            reviewer=other_reviewer,
            assigned_by=self.editor,
        )

        self.client.force_authenticate(other_reviewer)
        response = self.client.patch(
            f'/api/articles/{self.article.pk}/reviews/{review.pk}/',
            {'text': 'Чужое изменение'},
        )

        self.assertEqual(response.status_code, 403)

    def test_editor_can_update_another_authors_article(self):
        self.client.force_authenticate(self.editor)
        response = self.client.patch(
            f'/api/articles/{self.article.pk}/',
            {
                'title': 'Изменено редактором через API',
            },
        )

        self.article.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.article.title, 'Изменено редактором через API')

    def test_superuser_can_delete_article(self):
        superuser = User.objects.create_superuser(
            username='test_superadmin',
            email='test_superadmin@example.com',
            password='StrongPass123!',
        )
        self.client.force_authenticate(superuser)
        response = self.client.delete(f'/api/articles/{self.article.pk}/')

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Article.objects.filter(pk=self.article.pk).exists())