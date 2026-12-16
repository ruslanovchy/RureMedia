from django.db import models
from django.contrib.auth.models import User


class Category(models.Model):
    name = models.CharField(max_length=150, unique=True, verbose_name='Название')

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['name']

    def __str__(self):
        return self.name


class Keyword(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='Ключевое слово')

    class Meta:
        verbose_name = 'Ключевое слово'
        verbose_name_plural = 'Ключевые слова'
        ordering = ['name']

    def __str__(self):
        return self.name


class Article(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Черновик'
        SUBMITTED = 'submitted', 'Отправлена'
        ASSIGNED = 'assigned', 'Рецензент назначен'
        UNDER_REVIEW = 'under_review', 'На рецензировании'
        REVISION_REQUIRED = 'revision_required', 'Требуется доработка'
        ACCEPTED = 'accepted', 'Принята'
        PUBLISHED = 'published', 'Опубликована'
        REJECTED = 'rejected', 'Отклонена'

    title = models.CharField(max_length=255, verbose_name='Название')
    abstract = models.TextField(verbose_name='Аннотация')
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='articles',
        verbose_name='Категория',
    )
    keywords = models.ManyToManyField(
        Keyword,
        blank=True,
        related_name='articles',
        verbose_name='Ключевые слова',
    )
    pdf_file = models.FileField(
        upload_to='articles/%Y/%m/',
        verbose_name='PDF-файл',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name='Статус',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлена')

    class Meta:
        verbose_name = 'Статья'
        verbose_name_plural = 'Статьи'
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class ArticleAuthor(models.Model):
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='article_authors',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='authored_articles',
    )
    is_main = models.BooleanField(default=False, verbose_name='Главный автор')

    class Meta:
        verbose_name = 'Автор статьи'
        verbose_name_plural = 'Авторы статей'
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'user'],
                name='unique_article_author',
            )
        ]

    def __str__(self):
        return f'{self.user.get_full_name() or self.user.username}: {self.article.title}'


class ArticleStatusHistory(models.Model):
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='status_history',
    )
    status = models.CharField(
        max_length=20,
        choices=Article.Status.choices,
        verbose_name='Статус',
    )
    changed_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='article_status_changes',
    )
    comment = models.TextField(blank=True, verbose_name='Комментарий')
    changed_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата изменения')

    class Meta:
        verbose_name = 'История статуса статьи'
        verbose_name_plural = 'История статусов статей'
        ordering = ['-changed_at']
