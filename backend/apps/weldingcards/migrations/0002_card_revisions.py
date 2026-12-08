import django.db.models.deletion
from django.db import migrations, models


def archive_used_drafts(apps, schema_editor):
    Card = apps.get_model("weldingcards", "WeldingCard")
    ids = list(Card.objects.filter(is_released=False).filter(
        models.Q(runs__isnull=False) | models.Q(passes__runs__isnull=False)
    ).values_list("pk", flat=True).distinct())
    Card.objects.filter(pk__in=ids).update(is_archived=True)


class Migration(migrations.Migration):
    dependencies = [
        ("weldingcards", "0001_initial"),
        ("welding", "0009_session_mode_unspecified"),
    ]
    operations = [
        migrations.AlterField(
            model_name="weldingcard", name="operation",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="cards", to="technology.operation", verbose_name="Операция"),
        ),
        migrations.AddField(
            model_name="weldingcard", name="is_archived",
            field=models.BooleanField(default=False, verbose_name="В архиве"),
        ),
        migrations.RunPython(archive_used_drafts, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="weldingcard",
            constraint=models.UniqueConstraint(fields=["operation", "revision"], name="wc_operation_revision_uniq"),
        ),
        migrations.AddConstraint(
            model_name="weldingcard",
            constraint=models.UniqueConstraint(fields=["operation"], condition=models.Q(is_released=True, is_archived=False), name="wc_one_active_per_operation"),
        ),
        migrations.AddConstraint(
            model_name="weldingcard",
            constraint=models.UniqueConstraint(fields=["operation"], condition=models.Q(is_released=False, is_archived=False), name="wc_one_draft_per_operation"),
        ),
    ]
