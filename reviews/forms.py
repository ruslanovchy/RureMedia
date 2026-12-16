from django import forms

from .models import Review


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ('text', 'score', 'decision')
        labels = {
            'text': 'Текст рецензии',
            'score': 'Оценка от 1 до 10',
            'decision': 'Рекомендованное решение',
        }
        widgets = {
            'text': forms.Textarea(attrs={'rows': 8}),
        }
