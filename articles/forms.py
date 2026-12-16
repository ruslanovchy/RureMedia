from django import forms
from django.core.exceptions import ValidationError

from .models import Article, Keyword


class ArticleForm(forms.ModelForm):
    keywords = forms.CharField(
        required=False,
        label='Ключевые слова',
        help_text='Введите свои или выберите существующие ключевые слова через запятую',
        widget=forms.TextInput(
            attrs={
                'placeholder': 'Например: Python, нейросети, анализ данных',
                'autocomplete': 'off',
            }
        ),
    )

    class Meta:
        model = Article
        fields = ('title', 'abstract', 'category', 'pdf_file')
        labels = {
            'title': 'Название',
            'abstract': 'Аннотация',
            'category': 'Категория',
            'pdf_file': 'PDF-файл',
        }
        widgets = {
            'abstract': forms.Textarea(attrs={'rows': 7}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            existing = self.instance.keywords.values_list('name', flat=True)
            self.fields['keywords'].initial = ', '.join(existing)

    def clean_keywords(self):
        raw_value = self.cleaned_data.get('keywords', '')
        cleaned_names = []
        seen = set()

        for chunk in raw_value.split(','):
            name = ' '.join(chunk.split())
            if not name:
                continue
            if len(name) > 100:
                raise ValidationError(
                    f'Ключевое слово «{name[:30]}...» длиннее 100 символов.'
                )
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned_names.append(name)

        return cleaned_names

    def _save_keywords(self, article):
        keyword_names = self.cleaned_data.get('keywords', [])
        keyword_objects = []

        for name in keyword_names:
            keyword = Keyword.objects.filter(name__iexact=name).first()
            if keyword is None:
                keyword = Keyword.objects.create(name=name)
            keyword_objects.append(keyword)

        article.keywords.set(keyword_objects)

    def save(self, commit=True):
        article = super().save(commit=False)
        if commit:
            article.save()
            self.save_m2m()
            self._save_keywords(article)
        else:
            original_save_m2m = self.save_m2m

            def save_m2m_with_keywords():
                original_save_m2m()
                self._save_keywords(article)

            self.save_m2m = save_m2m_with_keywords

        return article