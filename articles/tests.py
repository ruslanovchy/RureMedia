import tempfile

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from users.models import UserProfile
from reviews.models import ReviewAssignment

from .models import Article, ArticleAuthor, ArticleStatusHistory, Category, Keyword


class ArticleCrudTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(
            username='article_author',
            password='StrongPass123!',
        )
        self.author.profile.role = UserProfile.Role.AUTHOR
        self.author.profile.save()
        self.category = Category.objects.create(name='Компьютерные науки')

    def pdf(self, name='article.pdf'):
        return SimpleUploadedFile(
            name,
            b'%PDF-1.4\n%%EOF',
            content_type='application/pdf',
        )

    def create_article(self):
        article = Article.objects.create(
            title='Тестовая статья',
            abstract='Аннотация тестовой статьи',
            category=self.category,
            pdf_file='articles/test.pdf',
        )
        ArticleAuthor.objects.create(
            article=article,
            user=self.author,
            is_main=True,
        )
        return article

    def test_author_can_create_article_with_custom_keywords(self):
        Keyword.objects.create(name='Python')
        self.client.login(username='article_author', password='StrongPass123!')
        response = self.client.post(
            reverse('articles:create'),
            {
                'title': 'Новая статья',
                'abstract': 'Новая аннотация',
                'category': self.category.pk,
                'keywords': 'python, Квантовые вычисления,  свой   тег , Python',
                'pdf_file': self.pdf(),
            },
        )

        self.assertEqual(response.status_code, 302)
        article = Article.objects.get(title='Новая статья')
        self.assertTrue(
            ArticleAuthor.objects.filter(article=article, user=self.author).exists()
        )
        self.assertEqual(
            ArticleStatusHistory.objects.filter(article=article).count(),
            1,
        )
        kw_names = set(article.keywords.values_list('name', flat=True))
        self.assertEqual(kw_names, {'Python', 'Квантовые вычисления', 'свой тег'})
        self.assertEqual(Keyword.objects.filter(name__iexact='python').count(), 1)

    def test_author_cannot_edit_article_of_another_user(self):
        article = self.create_article()
        other = User.objects.create_user(
            username='other_author',
            password='StrongPass123!',
        )
        other.profile.role = UserProfile.Role.AUTHOR
        other.profile.save()
        self.client.login(username='other_author', password='StrongPass123!')

        response = self.client.get(reverse('articles:edit', args=[article.pk]))

        self.assertEqual(response.status_code, 404)

    def test_rejects_non_pdf_file(self):
        self.client.login(username='article_author', password='StrongPass123!')
        response = self.client.post(
            reverse('articles:create'),
            {
                'title': 'Статья с неверным файлом',
                'abstract': 'Аннотация',
                'category': self.category.pk,
                'keywords': '',
                'pdf_file': SimpleUploadedFile(
                    'malware.exe',
                    b'MZ',
                    content_type='application/octet-stream',
                ),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Article.objects.filter(title='Статья с неверным файлом').exists()
        )

    def test_submit_changes_status_and_history(self):
        article = self.create_article()
        self.client.login(username='article_author', password='StrongPass123!')

        response = self.client.post(
            reverse('articles:submit', args=[article.pk])
        )

        article.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(article.status, Article.Status.SUBMITTED)
        self.assertTrue(
            ArticleStatusHistory.objects.filter(
                article=article,
                status=Article.Status.SUBMITTED,
            ).exists()
        )

    def test_editor_can_edit_article_of_another_user(self):
        article = self.create_article()
        article.status = Article.Status.SUBMITTED
        article.save(update_fields=['status'])
        editor = User.objects.create_user(
            username='editor_action',
            password='StrongPass123!',
        )
        editor.profile.role = UserProfile.Role.EDITOR
        editor.profile.save()
        self.client.login(username='editor_action', password='StrongPass123!')

        response = self.client.post(
            reverse('articles:edit', args=[article.pk]),
            {
                'title': 'Изменено редактором',
                'abstract': 'Новая аннотация',
                'category': self.category.pk,
                'keywords': 'Редакционный тег',
                'pdf_file': self.pdf(),
            },
        )

        article.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(article.title, 'Изменено редактором')
        self.assertEqual(
            list(article.keywords.values_list('name', flat=True)),
            ['Редакционный тег'],
        )

    def test_editor_can_change_article_status(self):
        article = self.create_article()
        editor = User.objects.create_user(
            username='editor_decision',
            password='StrongPass123!',
        )
        editor.profile.role = UserProfile.Role.EDITOR
        editor.profile.save()
        self.client.login(username='editor_decision', password='StrongPass123!')

        response = self.client.post(
            reverse('articles:decision', args=[article.pk]),
            {
                'status': Article.Status.PUBLISHED,
                'comment': 'Одобрено',
            },
        )

        article.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(article.status, Article.Status.PUBLISHED)
        self.assertTrue(
            ArticleStatusHistory.objects.filter(
                article=article,
                status=Article.Status.PUBLISHED,
            ).exists()
        )


class EditorDashboardTests(TestCase):
    def setUp(self):
        self.editor = User.objects.create_user(
            username='dashboard_editor',
            password='StrongPass123!',
        )
        self.editor.profile.role = UserProfile.Role.EDITOR
        self.editor.profile.save()
        self.reviewer = User.objects.create_user(
            username='dashboard_reviewer',
            password='StrongPass123!',
        )
        self.reviewer.profile.role = UserProfile.Role.REVIEWER
        self.reviewer.profile.save()
        self.category = Category.objects.create(name='Панель редактора')
        self.article = Article.objects.create(
            title='Статья панели редактора',
            abstract='Аннотация',
            category=self.category,
            pdf_file='articles/dashboard.pdf',
            status=Article.Status.SUBMITTED,
        )
        self.client.login(
            username='dashboard_editor',
            password='StrongPass123!',
        )

    def test_editor_can_open_dashboard(self):
        response = self.client.get(reverse('articles:editor_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Статья панели редактора')

    def test_editor_can_assign_reviewer_from_dashboard(self):
        response = self.client.post(
            reverse('articles:assign_reviewer', args=[self.article.pk]),
            {'reviewer': self.reviewer.pk},
        )

        self.article.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            ReviewAssignment.objects.filter(
                article=self.article,
                reviewer=self.reviewer,
            ).exists()
        )
        self.assertEqual(self.article.status, Article.Status.ASSIGNED)


class DemoDataCommandTests(TestCase):
    def test_public_page_uses_ruremedia_brand(self):
        response = self.client.get(reverse('articles:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'RureMedia')

    def test_seed_demo_creates_pdf_articles_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                call_command('seed_demo', verbosity=0)
                call_command('seed_demo', verbosity=0)

                demo_articles = Article.objects.filter(title__startswith='Демо:')
                self.assertEqual(demo_articles.count(), 3)
                for article in demo_articles:
                    self.assertTrue(article.pdf_file)
                    with open(article.pdf_file.path, 'rb') as pdf:
                        contents = pdf.read()
                    self.assertTrue(contents.startswith(b'%PDF-'))
                    self.assertIn(b'Lorem ipsum dolor sit amet', contents)
                    self.assertIn(
                        b'Excepteur sint occaecat cupidatat non proident',
                        contents,
                    )
                    self.assertIn(
                        b'in culpa qui officia deserunt mollit anim id est laborum.',
                        contents,
                    )

                self.assertEqual(
                    ArticleAuthor.objects.filter(
                        article__in=demo_articles
                    ).count(),
                    3,
                )

    def test_admin_has_navigation_back_to_site_and_editor_panel(self):
        admin = User.objects.create_superuser(
            username='navigation_admin',
            email='navigation@example.com',
            password='StrongPass123!',
        )
        self.client.force_login(admin)

        response = self.client.get('/admin/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'На сайт RureMedia')
        self.assertContains(response, 'Панель редактора')
        self.assertContains(response, 'Главная админки')
        self.assertContains(response, 'logout-form')
        self.assertContains(response, 'RureMedia')
        self.assertContains(response, 'Управление платформой')
        self.assertContains(response, 'Рецензирование')
        self.assertContains(response, 'Публикации')
        self.assertNotContains(response, 'Последние действия')