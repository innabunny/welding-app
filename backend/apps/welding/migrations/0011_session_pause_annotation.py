import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("welding", "0010_protect_planned_pass"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="SessionPauseAnnotation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.CharField(max_length=64)),
                ("started_at", models.DateTimeField()),
                ("finished_at", models.DateTimeField()),
                ("reason", models.CharField(max_length=20, choices=[
                    ("preparation", "Подготовка"), ("cleaning", "Зачистка"),
                    ("positioning", "Переустановка детали"), ("cooling", "Охлаждение"),
                    ("setup", "Настройка оборудования"), ("finish", "Завершение работы"), ("other", "Другое"),
                ])),
                ("comment", models.CharField(max_length=500, blank=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("session", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="pause_annotations", to="welding.weldingsession")),
                ("updated_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Разметка паузы сеанса",
                "verbose_name_plural": "Разметки пауз сеансов",
                "constraints": [models.UniqueConstraint(fields=("session", "key"), name="unique_session_pause_annotation")],
            },
        ),
    ]
