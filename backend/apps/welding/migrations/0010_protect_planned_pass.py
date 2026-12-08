import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("welding", "0009_session_mode_unspecified"), ("weldingcards", "0002_card_revisions")]
    operations = [
        migrations.AlterField(
            model_name="weldpassrun", name="planned_pass",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="runs", to="weldingcards.weldpass", verbose_name="Проход по карте"),
        ),
    ]
