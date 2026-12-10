from django.db import migrations, models


def mark_old_sessions(apps, schema_editor):
    session = apps.get_model("welding", "WeldingSession")
    session.objects.using(schema_editor.connection.alias).filter(
        finished_at__isnull=False, end_reason="",
    ).update(end_reason="unknown")


class Migration(migrations.Migration):
    dependencies = [("welding", "0012_source_power_period")]
    operations = [
        migrations.AddField(
            model_name="weldingsession", name="end_reason",
            field=models.CharField(blank=True, default="", max_length=24,
                                   verbose_name="Причина завершения", choices=[
                                       ("logout", "Снятие допуска картой"),
                                       ("source_off", "Выключение источника"),
                                       ("welder_changed", "Смена сварщика"),
                                       ("inactivity_timeout", "Тайм-аут неактивности"),
                                       ("unknown", "Причина не установлена"),
                                   ]),
        ),
        migrations.AddField(
            model_name="weldingsession", name="authorization_uid",
            field=models.CharField(blank=True, null=True, editable=False, max_length=64,
                                   verbose_name="UID допуска при открытии"),
        ),
        migrations.RunPython(mark_old_sessions, migrations.RunPython.noop),
    ]
