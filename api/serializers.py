from rest_framework import serializers
from articles.models import Article, Category, Keyword
from articles.models import Article, Keyword
from reviews.models import Review, ReviewAssignment


class KeywordListField(serializers.Field):
    def to_representation(self, value):
        return list(value.values_list('name', flat=True))

    def to_internal_value(self, data):
        if data in (None, ''):
            return []
        if isinstance(data, str):
            raw_items = data.split(',')
        elif isinstance(data, (list, tuple)):
            raw_items = []
            for item in data:
                if isinstance(item, str) and ',' in item:
                    raw_items.extend(item.split(','))
                else:
                    raw_items.append(item)
        else:
            raise serializers.ValidationError(
                'Ключевые слова должны быть переданы списком или строкой через запятую.'
            )

        cleaned = []
        seen = set()
        for item in raw_items:
            if isinstance(item, int):
                kw = Keyword.objects.filter(pk=item).first()
                if kw is None:
                    raise serializers.ValidationError(
                        f'Ключевое слово с id={item} не найдено.'
                    )
                name = kw.name
            else:
                name = ' '.join(str(item).split())

            if not name:
                continue
            if len(name) > 100:
                raise serializers.ValidationError(
                    'Длина ключевого слова не должна превышать 100 символов.'
                )
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(name)

        return cleaned


class ArticleSerializer(serializers.ModelSerializer):
    authors = serializers.SerializerMethodField()
    keywords = KeywordListField(required=False, default=list)

    class Meta:
        model = Article
        fields = (
            'id',
            'title',
            'abstract',
            'category',
            'category_name',
            'keywords',
            'pdf_file',
            'status',
            'authors',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('status', 'created_at', 'updated_at')

    def get_authors(self, obj):
        return list(
            obj.article_authors.select_related('user').values_list(
                'user__username',
                flat=True,
            )
        )

    def _apply_keywords(self, article, keyword_names):
        keyword_objects = []
        for name in keyword_names:
            keyword = Keyword.objects.filter(name__iexact=name).first()
            if keyword is None:
                keyword = Keyword.objects.create(name=name)
            keyword_objects.append(keyword)
        article.keywords.set(keyword_objects)

    def create(self, validated_data):
        keyword_names = validated_data.pop('keywords', [])
        article = super().create(validated_data)
        self._apply_keywords(article, keyword_names)
        return article

    def update(self, instance, validated_data):
        keyword_names = validated_data.pop('keywords', None)
        article = super().update(instance, validated_data)
        if keyword_names is not None:
            self._apply_keywords(article, keyword_names)
        return article

    def validate_pdf_file(self, uploaded):
        if not uploaded.name.lower().endswith('.pdf'):
            raise serializers.ValidationError('Разрешена загрузка только PDF-файлов.')
        if uploaded.size > 10 * 1024 * 1024:
            raise serializers.ValidationError('Размер PDF-файла не должен превышать 10 МБ.')
        uploaded.seek(0)
        signature = uploaded.read(5)
        uploaded.seek(0)
        if signature != b'%PDF-':
            raise serializers.ValidationError('Файл не является корректным PDF-документом.')
        return uploaded


class ReviewSerializer(serializers.ModelSerializer):
    reviewer = serializers.CharField(
        source='reviewer.username',
        read_only=True,
    )

    class Meta:
        model = Review
        fields = (
            'id',
            'article',
            'reviewer',
            'text',
            'score',
            'decision',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('article', 'reviewer', 'created_at', 'updated_at')


class ReviewAssignmentSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(
        source='reviewer.username',
        read_only=True,
    )

    class Meta:
        model = ReviewAssignment
        fields = (
            'id',
            'article',
            'reviewer',
            'reviewer_name',
            'assigned_by',
            'assigned_at',
        )
        read_only_fields = ('assigned_by', 'assigned_at')

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ('id', 'name')