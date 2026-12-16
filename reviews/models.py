from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator

from articles.models import Article


class ReviewAssignment(models.Model):
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='review_assignments',
    )
    reviewer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='review_assignments',
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='created_review_assignments',
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Назначение рецензента'
        verbose_name_plural = 'Назначения рецензентов'
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'reviewer'],
                name='unique_article_review_assignment',
            )
        ]

    def __str__(self):
        return f'{self.reviewer.username}: {self.article.title}'


class Review(models.Model):
    class Decision(models.TextChoices):
        ACCEPT = 'accept', 'Рекомендовать принятие'
        REVISION = 'revision', 'Требуются доработки'
        REJECT = 'reject', 'Рекомендовать отклонение'

    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    reviewer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='article_reviews',
    )
    text = models.TextField(verbose_name='Текст рецензии')
    score = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        verbose_name='Оценка',
    )
    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        verbose_name='Решение',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлена')

    class Meta:
        verbose_name = 'Рецензия'
        verbose_name_plural = 'Рецензии'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'reviewer'],
                name='unique_article_reviewer',
            )
        ]

    def __str__(self):
        return f'Рецензия на «{self.article.title}» от {self.reviewer.username}'
