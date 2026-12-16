from django.core.files.base import ContentFile
from django.contrib.auth.models import User
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand
import textwrap

from articles.models import (
    Article,
    ArticleAuthor,
    ArticleStatusHistory,
    Category,
    Keyword,
)
from reviews.models import ReviewAssignment
from users.models import UserProfile


LOREM_IPSUM = (
    'Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor '
    'incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis '
    'nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. '
    'Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore '
    'eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt '
    'in culpa qui officia deserunt mollit anim id est laborum.'
)


def create_sample_pdf():
    lines = textwrap.wrap(
        LOREM_IPSUM,
        width=78,
        break_long_words=False,
        break_on_hyphens=False,
    )
    text_commands = ''.join(
        f'({escape_pdf_text(line)}) Tj\nT*\n' for line in lines
    )
    stream = (
        'BT\n/F1 11 Tf\n50 750 Td\n14 TL\n'
        f'{text_commands}'
        'ET\n'
    ).encode('ascii')
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
        b'/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length ' + str(len(stream)).encode('ascii') + b' >>\nstream\n'
        + stream + b'endstream',
    ]

    pdf = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f'{index} 0 obj\n'.encode('ascii'))
        pdf.extend(obj)
        pdf.extend(b'\nendobj\n')

    xref_offset = len(pdf)
    pdf.extend(f'xref\n0 {len(offsets)}\n'.encode('ascii'))
    pdf.extend(b'0000000000 65535 f \n')
    for offset in offsets[1:]:
        pdf.extend(f'{offset:010d} 00000 n \n'.encode('ascii'))
    pdf.extend(
        f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n'
        f'startxref\n{xref_offset}\n%%EOF\n'.encode('ascii')
    )
    return bytes(pdf)


def escape_pdf_text(text):
    return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


class Command(BaseCommand):
    help = 'Создаёт базовые категории и демонстрационные аккаунты'

    def handle(self, *args, **options):
        categories = [
            'Информационные технологии',
            'Компьютерные науки',
            'Инженерия',
            'Математика',
            'Физика',
            'Экономика',
            'Педагогика',
            'Обществознание',
            'Биология',
            'Медицина',
        ]
        for name in categories:
            Category.objects.get_or_create(name=name)

        keywords = [
            'Django',
            'Flask',
            'Python',
            'REST API',
            'База данных',
            'Искусственный интеллект',
            'Информационная безопасность',
            'Машинное обучение',
        ]
        for name in keywords:
            Keyword.objects.get_or_create(name=name)

        accounts = [
            {
                'username': 'admin',
                'role': None,
                'first_name': 'Администратор',
                'last_name': 'Системы',
                'email': 'admin@example.com',
                'staff': True,
                'superuser': True,
            },
            {
                'username': 'admin1',
                'role': UserProfile.Role.AUTHOR,
                'first_name': 'Ислам',
                'last_name': 'Автор',
                'email': 'admin1@example.com',
                'staff': False,
                'superuser': False,
            },
            {
                'username': 'admin2',
                'role': UserProfile.Role.REVIEWER,
                'first_name': 'Алина',
                'last_name': 'Рецензент',
                'email': 'admin2@example.com',
                'staff': False,
                'superuser': False,
            },
            {
                'username': 'admin3',
                'role': UserProfile.Role.EDITOR,
                'first_name': 'Диана',
                'last_name': 'Редактор',
                'email': 'admin3@example.com',
                'staff': True,
                'superuser': False,
            },
            {
                'username': 'admin4',
                'role': UserProfile.Role.AUTHOR,
                'first_name': 'Марат',
                'last_name': 'Автор',
                'email': 'admin4@example.com',
                'staff': False,
                'superuser': False,
            },
        ]

        for account in accounts:
            username = account['username']
            user = User.objects.filter(username=username).first()
            if user is None:
                if account['superuser']:
                    user = User.objects.create_superuser(
                        username=username,
                        email=account['email'],
                        password='123',
                    )
                else:
                    user = User.objects.create_user(
                        username=username,
                        email=account['email'],
                        password='123',
                    )

            user.first_name = account['first_name']
            user.last_name = account['last_name']
            user.email = account['email']
            user.is_staff = account['staff']
            user.is_superuser = account['superuser']
            user.set_password('123')
            user.save()

            if account['role'] is not None:
                user.profile.role = account['role']
                user.profile.save()

            if username == 'admin3':
                permissions = Permission.objects.filter(
                    content_type__app_label__in=['articles', 'reviews', 'users']
                )
                user.user_permissions.set(permissions)

        author = User.objects.get(username='admin1')
        second_author = User.objects.get(username='admin4')
        reviewer = User.objects.get(username='admin2')
        editor = User.objects.get(username='admin3')

        demo_articles = [
            {
                'title': 'Демо: Разработка веб-приложений на Django',
                'abstract': (
                    'Учебная статья о структуре Django-проекта, моделях данных '
                    'и создании серверных веб-приложений.'
                ),
                'category': 'Информационные технологии',
                'keywords': ['Django', 'Python', 'База данных'],
                'status': Article.Status.PUBLISHED,
                'author': author,
                'reviewer': None,
            },
            {
                'title': 'Демо: Проектирование REST API для публикаций',
                'abstract': (
                    'Пример проектирования REST API с проверкой прав доступа, '
                    'валидацией запросов и документированием эндпоинтов.'
                ),
                'category': 'Компьютерные науки',
                'keywords': ['REST API', 'Python'],
                'status': Article.Status.UNDER_REVIEW,
                'author': author,
                'reviewer': reviewer,
            },
            {
                'title': 'Демо: Контроль качества импортируемых данных',
                'abstract': (
                    'Пример обработки наборов данных, проверки значений и '
                    'подготовки результата к сохранению в базе данных.'
                ),
                'category': 'Математика',
                'keywords': ['База данных', 'Машинное обучение'],
                'status': Article.Status.SUBMITTED,
                'author': second_author,
                'reviewer': None,
            },
        ]

        for sample in demo_articles:
            category = Category.objects.get(name=sample['category'])
            article, _ = Article.objects.get_or_create(
                title=sample['title'],
                defaults={
                    'abstract': sample['abstract'],
                    'category': category,
                    'status': sample['status'],
                    'pdf_file': '',
                },
            )
            if article.pdf_file and article.pdf_file.storage.exists(article.pdf_file.name):
                article.pdf_file.storage.delete(article.pdf_file.name)
            article.pdf_file.save(
                f'demo-article-{article.pk}.pdf',
                ContentFile(create_sample_pdf()),
                save=True,
            )

            ArticleAuthor.objects.get_or_create(
                article=article,
                user=sample['author'],
                defaults={'is_main': True},
            )
            article.keywords.add(
                *(Keyword.objects.get(name=name) for name in sample['keywords'])
            )

            if sample['reviewer']:
                ReviewAssignment.objects.get_or_create(
                    article=article,
                    reviewer=sample['reviewer'],
                    defaults={'assigned_by': editor},
                )

            history_comment = 'Демонстрационная запись начального статуса'
            if not article.status_history.filter(
                status=sample['status'],
                comment=history_comment,
            ).exists():
                ArticleStatusHistory.objects.create(
                    article=article,
                    status=sample['status'],
                    changed_by=editor,
                    comment=history_comment,
                )

        self.stdout.write(self.style.SUCCESS(
            'Демо-данные готовы: 10 категорий, 8 ключевых слов, '
            '5 аккаунтов и 3 образца статей.'
        ))
